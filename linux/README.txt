ICE on linux, any proton

1. install ICE normally, disable the HD texture pack and delete chunkHiPC
2. bash install.sh
3. add the launch option it prints

rerun install.sh after verifying game files or updating ICE.
uninstall.sh puts steam_api64.dll back.

the old version.dll patch only loaded early enough on proton 8 because
wine's user32 used to import version.dll. wine dropped that import in late
2023. this loads it from a steam_api64.dll proxy instead, which the game
loads before it reads its chunks on any proton.

ice_linux.dll is the version.dll from the old linux patch, renamed. the
file is byte for byte the same, sha256
f7ae4d1600f2d5a09bcf6aa9d815e42fd38b740e26a5d613b8207f4037b784a4
it's closed source, so what it does was
worked out by reverse engineering it. on load it checks the ICE install,
then patches the game in memory so it reads ICE/chunk/cG and ICE/ntPC
instead of chunk/chunkG and nativePC. its version.dll exports just pass
through to the real one. nothing in it depends on its file name, so the
rename is safe and it no longer needs a version override.

the scripts are copyright 2026 old_fatalis, GPL-3.0-or-later, see LICENSE.
ice_linux.dll is not mine and is not covered by it.
