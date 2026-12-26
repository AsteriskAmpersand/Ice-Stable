#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 old_fatalis
# ICE linux patch. install ICE first, then run: bash install.sh
# rerun after verifying game files or updating ICE, undo with uninstall.sh
set -euo pipefail

APPID=582010
HERE="$(cd "$(dirname "$0")" && pwd)"

command -v python3 >/dev/null 2>&1 || { echo "need python3"; exit 1; }

STEAM=""
for s in "$HOME/.local/share/Steam" "$HOME/.steam/steam" "$HOME/.var/app/com.valvesoftware.Steam/.local/share/Steam"; do
    if [ -f "$s/steamapps/libraryfolders.vdf" ]; then STEAM="$s"; break; fi
done
[ -n "$STEAM" ] || { echo "can't find steam"; exit 1; }
echo "steam: $STEAM"

GAME=""
LIBS=$(grep -o '"path"[[:space:]]*"[^"]*"' "$STEAM/steamapps/libraryfolders.vdf" | sed 's/.*"path"[[:space:]]*"\(.*\)"/\1/' | sed 's/\\\\/\\/g')
while IFS= read -r lib; do
    acf="$lib/steamapps/appmanifest_$APPID.acf"
    if [ -f "$acf" ]; then
        dir=$(grep -o '"installdir"[[:space:]]*"[^"]*"' "$acf" | sed 's/.*"installdir"[[:space:]]*"\(.*\)"/\1/')
        GAME="$lib/steamapps/common/$dir"
        break
    fi
done <<< "$LIBS"
if [ -z "$GAME" ] || [ ! -f "$GAME/MonsterHunterWorld.exe" ]; then
    echo "can't find MHW in any steam library"
    exit 1
fi
echo "game: $GAME"

for f in ICE/chunk/cG63.bin ICE/icecode loader.dll dinput8.dll; do
    [ -e "$GAME/$f" ] || { echo "$f missing, install ICE first then rerun"; exit 1; }
done
echo "ICE $(tr -d '\r\n\000' < "$GAME/ICE/ver" 2>/dev/null || echo unknown)"

if [ -d "$GAME/chunkHiPC" ]; then
    echo "HD texture pack found, ICE won't run with it."
    echo "disable the DLC in steam, delete this folder and rerun:"
    echo "  $GAME/chunkHiPC"
    exit 1
fi

BK="$GAME/ice-linux-backup-$(date +%Y%m%d-%H%M%S)-$$"
backup() {
    if [ -e "$GAME/$1" ]; then
        mkdir -p "$BK"
        mv "$GAME/$1" "$BK/"
        echo "moved $1 to $(basename "$BK")"
    fi
}

# leftovers from older linux patches, hid/dtdata break ICE's loader
for f in version.dll winmm.dll hid.dll dtdata.dll; do backup "$f"; done
if [ -f "$GAME/ice_dinput8.dll" ]; then
    backup dinput8.dll
    mv "$GAME/ice_dinput8.dll" "$GAME/dinput8.dll"
    echo "put ICE's dinput8.dll back"
fi

cp "$HERE/ice_linux.dll" "$GAME/ice_linux.dll"
chmod 644 "$GAME/ice_linux.dll"

# steam_api64 proxy that loads ice_linux.dll before the game reads its chunks
is_proxy() { grep -q -a 'ice_linux.dll' "$1" 2>/dev/null; }
[ -f "$GAME/steam_api64.dll" ] || { echo "steam_api64.dll missing, verify game files and rerun"; exit 1; }
if is_proxy "$GAME/steam_api64.dll"; then
    [ -f "$GAME/steam_api64_o.dll" ] || { echo "steam_api64_o.dll missing, verify game files and rerun"; exit 1; }
    echo "proxy already there, rebuilding"
else
    backup steam_api64_o.dll
    mv "$GAME/steam_api64.dll" "$GAME/steam_api64_o.dll"
    echo "steam_api64.dll renamed to steam_api64_o.dll"
fi
python3 -I "$HERE/make_steam_api_proxy.py" "$GAME/steam_api64_o.dll" steam_api64_o ice_linux.dll "$GAME/steam_api64.dll"

# same as symlink.sh
cd "$GAME"
n=0
for f in ./chunk/*.bin; do
    [ -e "$f" ] || continue
    name=$(basename "$f")
    target="./ICE/chunk/${name/chunkG/cG}"
    [ "$target" = "./ICE/chunk/cG63.bin" ] && continue
    ln -f "$f" "$target"
    n=$((n + 1))
done
[ "$n" -gt 0 ] || { echo "no chunk files found"; exit 1; }
echo "linked $n chunks"

echo
echo "done. add this to MHW's launch options in steam:"
echo
echo "  WINEDLLOVERRIDES=\"dinput8=n,b\" %command%"
echo
echo "if you already have launch options keep them, just put it in front:"
echo
echo "  WINEDLLOVERRIDES=\"dinput8=n,b\" mangohud gamemoderun %command%"
echo
echo "if you already have a WINEDLLOVERRIDES, add dinput8 to it with a ;"
echo
echo "  WINEDLLOVERRIDES=\"dinput8=n,b;dxgi=n,b\" %command%"
echo
echo "any proton works."
