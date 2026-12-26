#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 old_fatalis
# puts the original steam_api64.dll back and removes ice_linux.dll
# ICE itself stays, use ICE's own guide to go back to vanilla
set -euo pipefail

APPID=582010
STEAM=""
for s in "$HOME/.local/share/Steam" "$HOME/.steam/steam" "$HOME/.var/app/com.valvesoftware.Steam/.local/share/Steam"; do
    if [ -f "$s/steamapps/libraryfolders.vdf" ]; then STEAM="$s"; break; fi
done
[ -n "$STEAM" ] || { echo "can't find steam"; exit 1; }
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
[ -n "$GAME" ] && [ -d "$GAME" ] || { echo "can't find MHW"; exit 1; }
echo "game: $GAME"

if [ -f "$GAME/steam_api64_o.dll" ]; then
    mv -f "$GAME/steam_api64_o.dll" "$GAME/steam_api64.dll"
    echo "restored steam_api64.dll"
else
    echo "no steam_api64_o.dll, nothing to restore"
fi
if [ -f "$GAME/ice_linux.dll" ]; then
    rm -f "$GAME/ice_linux.dll"
    echo "removed ice_linux.dll"
fi
echo "done"
