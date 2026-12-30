#!/bin/bash
# build.sh UNITY_EDITOR GAME_DATA STRUCTS_DUMP WORK [icon.jpg]      (Git Bash on Windows)
#   UNITY_EDITOR  folder of Unity 2022.3.56f1 that contains Data, with Android support
#   GAME_DATA     "Undress Tournament_Data" of your Steam copy (Windows)
#   STRUCTS_DUMP  2022.3.56f1.dump from the TypeTreeDumps project
#   WORK          a new folder with a short path and no spaces; WORK/sd is what goes on the card
# The result contains the game: private use only.
set -e
[ $# -ge 4 ] || { sed -n '2,7p' "$0"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"; E="$1"; G="$2"; W="$4"; ICON="$5"; [ -n "$ICON" ] && ICON="$(realpath "$ICON")"
NX=4f43e17; GLES=1bb9126; ENGINE=2022.3.56f1               # the versions the patches were made for
mkdir -p "$W/shaders" "$W/data" "$W/data_es" "$W/game/Managed"; W="$(cygpath -m "$(realpath "$W")")"; cp "$3" "$W/shaders/structs.dump"

echo "== tools"
get() { [ -d "$W/$1" ] && return; git -c core.autocrlf=false clone -q "https://github.com/dxmxlxtxxn/$1" "$W/$1"; (cd "$W/$1"; git config core.autocrlf false; git checkout -q "$2"; git apply "$HERE/patches/$1.patch"); }
get nx-unity $NX; get unity-gles-convert $GLES; T="$W/unity-gles-convert"; export GLES_TOOLS="$T"

echo "== shaders: Direct3D 11 to OpenGL ES"
for f in "$G"/globalgamemanagers "$G"/level* "$G"/*.assets "$G"/Resources/unity_builtin_extra; do case "$f" in *.resS) ;; *) cp "$f" "$W/data/";; esac; done
python "$HERE/shaders/extract.py" "$W/shaders/structs.dump" "$W/data" "$W/shaders/programs.pickle" | head -1
python "$HERE/shaders/dx_convert.py" "$W/shaders/structs.dump" "$W/data" "$W/data_es" $ENGINE "$W/shaders/programs.pickle" | tail -1

echo "== scripts (several minutes)"
cp "$G"/Managed/*.dll "$W/game/Managed/"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w "$HERE/nosteam.ps1")" "$(cygpath -w "$E/Data/il2cpp/build/deploy/Mono.Cecil.dll")" "$(cygpath -w "$G/Managed/Assembly-CSharp-firstpass.dll")" "$(cygpath -w "$W/game/Managed/Assembly-CSharp-firstpass.dll")"
cmp -s "$G/Managed/Assembly-CSharp-firstpass.dll" "$W/game/Managed/Assembly-CSharp-firstpass.dll" && { echo "the Steam patch was not applied"; exit 1; }
sh "$T/il2cpp.sh" "$E" "$W/game" "$W"

echo "== data"
S="$W/sd/undress"; mkdir -p "$S/lib" "$S/root/data/files" "$S/root/data/cache" "$S/root/data/obb" "$S/videos" "$W/sd/switch"
cp -r "$W/nx-unity/sd-template/nunholy/root" "$S/"
python "$T/make_data.py" "$E" "$G" "$W" "$W/base.apk"; mv "$W/base.apk" "$S/root/app/base.apk"
cp -r "$W/il2data/." "$S/il2cpp_data"
cp "$W/lib/libil2cpp.stripped.so" "$S/lib/libil2cpp.so"; cp "$E/Data/PlaybackEngines/AndroidPlayer/Variations/il2cpp/Release/Libs/arm64-v8a/libunity.so" "$S/lib/"

echo "== program"
cp "$HERE/app-undress.mk" "$W/nx-unity/"; if [ -n "$ICON" ]; then cp "$ICON" "$W/nx-unity/undress.jpg"; else echo "NO_ICON := 1" >> "$W/nx-unity/app-undress.mk"; fi
APP=undress LINES_MAX=5 sh "$W/nx-unity/build.sh" "$W/imports.txt"; cp "$W/nx-unity/undress.nro" "$W/sd/switch/"
echo "done: copy the contents of $W/sd to the root of the card. Videos: sh videos.sh GAME_DATA $S/videos"
