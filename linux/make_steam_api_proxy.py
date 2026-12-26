#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 old_fatalis
"""usage: make_steam_api_proxy.py steam_api64_o.dll steam_api64_o ice_linux.dll steam_api64.dll

writes a steam_api64.dll that forwards every export of the original to
steam_api64_o and imports ice_linux.dll so it loads first. no compiler needed.
"""
import struct
import sys

PRELOAD_IMPORT = b"GetFileVersionInfoSizeW"


def read_exports(path):
    d = open(path, "rb").read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    if d[pe:pe + 4] != b"PE\0\0":
        sys.exit("not a PE file: " + path)
    machine = struct.unpack_from("<H", d, pe + 4)[0]
    if machine != 0x8664:
        sys.exit("not an x86-64 DLL: " + path)
    nsec = struct.unpack_from("<H", d, pe + 6)[0]
    optsz = struct.unpack_from("<H", d, pe + 20)[0]
    opt = pe + 24
    secs = []
    for i in range(nsec):
        o = opt + optsz + 40 * i
        vsz, va, rsz, rptr = struct.unpack_from("<IIII", d, o + 8)
        secs.append((va, max(vsz, rsz), rptr))

    def off(rva):
        for va, sz, rp in secs:
            if va <= rva < va + sz:
                return rva - va + rp
        raise ValueError("rva %x not mapped" % rva)

    def cstr(rva):
        o = off(rva)
        return d[o:d.index(b"\0", o)]

    exp_rva = struct.unpack_from("<I", d, opt + 112)[0]
    e = off(exp_rva)
    base, nfuncs, nnames, funcs, names, ords = struct.unpack_from("<IIIIII", d, e + 16)
    func_rvas = [struct.unpack_from("<I", d, off(funcs) + 4 * i)[0] for i in range(nfuncs)]
    named = {}
    for i in range(nnames):
        nm = cstr(struct.unpack_from("<I", d, off(names) + 4 * i)[0])
        idx = struct.unpack_from("<H", d, off(ords) + 2 * i)[0]
        named[idx] = nm
    return base, func_rvas, named


def align(x, a):
    return (x + a - 1) // a * a


def build(orig, fwd_name, preload, out):
    base, func_rvas, named = read_exports(orig)
    fwd = fwd_name.encode()
    nfuncs = len(func_rvas)

    SECT_RVA = 0x1000
    blob = bytearray()

    def here():
        return SECT_RVA + len(blob)

    # mov eax, 1 ; ret
    entry_rva = here()
    blob += b"\xB8\x01\x00\x00\x00\xC3"
    blob += b"\0" * (align(len(blob), 16) - len(blob))

    # exports + forwarder strings, must be one range
    exp_rva = here()
    blob += b"\0" * 40  # IMAGE_EXPORT_DIRECTORY, filled later
    eat_rva = here()
    blob += b"\0" * (4 * nfuncs)
    sorted_names = sorted((nm, idx) for idx, nm in named.items())
    npt_rva = here()
    blob += b"\0" * (4 * len(sorted_names))
    not_rva = here()
    blob += b"\0" * (2 * len(sorted_names))
    dllname_rva = here()
    blob += b"steam_api64.dll\0"
    eat = []
    for idx, rva in enumerate(func_rvas):
        if rva == 0:
            eat.append(0)
            continue
        target = fwd + b"." + (named[idx] if idx in named else b"#" + str(base + idx).encode())
        eat.append(here())
        blob += target + b"\0"
    name_rvas = []
    for nm, idx in sorted_names:
        name_rvas.append(here())
        blob += nm + b"\0"
    exp_size = here() - exp_rva
    struct.pack_into("<IIHHIIIIIII", blob, exp_rva - SECT_RVA,
                     0, 0, 0, 0, dllname_rva, base, nfuncs, len(sorted_names),
                     eat_rva, npt_rva, not_rva)
    for i, r in enumerate(eat):
        struct.pack_into("<I", blob, eat_rva - SECT_RVA + 4 * i, r)
    for i, ((nm, idx), r) in enumerate(zip(sorted_names, name_rvas)):
        struct.pack_into("<I", blob, npt_rva - SECT_RVA + 4 * i, r)
        struct.pack_into("<H", blob, not_rva - SECT_RVA + 2 * i, idx)
    blob += b"\0" * (align(len(blob), 16) - len(blob))

    # import from the preload dll
    imp_rva = here()
    blob += b"\0" * 40  # one descriptor + null terminator
    ilt_rva = here()
    blob += b"\0" * 16
    iat_rva = here()
    blob += b"\0" * 16
    hint_rva = here()
    blob += b"\0\0" + PRELOAD_IMPORT + b"\0"
    blob += b"\0" * (len(blob) % 2)
    pname_rva = here()
    blob += preload.encode() + b"\0"
    struct.pack_into("<IIIII", blob, imp_rva - SECT_RVA, ilt_rva, 0, 0, pname_rva, iat_rva)
    struct.pack_into("<Q", blob, ilt_rva - SECT_RVA, hint_rva)
    struct.pack_into("<Q", blob, iat_rva - SECT_RVA, hint_rva)
    blob += b"\0" * (align(len(blob), 16) - len(blob))

    # empty reloc block so it can be rebased
    reloc_rva = here()
    blob += struct.pack("<IIHH", SECT_RVA, 12, 0, 0)
    reloc_size = 12

    raw_size = align(len(blob), 0x200)
    blob += b"\0" * (raw_size - len(blob))
    vsize = len(blob)
    image_size = align(SECT_RVA + vsize, 0x1000)

    # headers
    hdr = bytearray(0x400)
    hdr[0:2] = b"MZ"
    struct.pack_into("<I", hdr, 0x3C, 0x80)
    pe = 0x80
    hdr[pe:pe + 4] = b"PE\0\0"
    # amd64, 1 section, dll
    struct.pack_into("<HHIIIHH", hdr, pe + 4, 0x8664, 1, 0, 0, 0, 240, 0x2022)
    o = pe + 24
    struct.pack_into("<HBBIIIII", hdr, o, 0x20B, 14, 0, raw_size, 0, 0, entry_rva, SECT_RVA)
    struct.pack_into("<QII", hdr, o + 24, 0x180000000, 0x1000, 0x200)
    struct.pack_into("<HHHHHHI", hdr, o + 40, 6, 0, 0, 0, 6, 0, 0)
    struct.pack_into("<IIIHH", hdr, o + 56, image_size, 0x400, 0, 3, 0x0160)  # GUI, HIGH_ENTROPY|DYNAMIC_BASE|NX
    struct.pack_into("<QQQQII", hdr, o + 72, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    dd = o + 112
    struct.pack_into("<II", hdr, dd + 0 * 8, exp_rva, exp_size)
    struct.pack_into("<II", hdr, dd + 1 * 8, imp_rva, 40)
    struct.pack_into("<II", hdr, dd + 5 * 8, reloc_rva, reloc_size)
    struct.pack_into("<II", hdr, dd + 12 * 8, iat_rva, 16)
    s = o + 240
    hdr[s:s + 8] = b".text\0\0\0"
    # rwx
    struct.pack_into("<IIIIIIHHI", hdr, s + 8, vsize, SECT_RVA, raw_size, 0x400, 0, 0, 0, 0, 0xE0000060)

    open(out, "wb").write(bytes(hdr) + bytes(blob))
    print("wrote %s: %d exports forwarded to %s.dll, preloads %s" % (out, len(sorted_names), fwd_name, preload))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    build(*sys.argv[1:])
