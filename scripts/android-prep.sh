#!/usr/bin/env bash
# Prepara el proyecto Android de ÉbanoTournament:
#  1) copia el paquete Python (etournament) y las plantillas/estáticos a android/app/src/main
#  2) compila el motor bbpPairings v6.0.0 (Apache-2.0) para Android con el NDK
#     (ARM64 para móviles, x86_64 para el emulador) como libbbpPairings.so
# Uso: bash scripts/android-prep.sh   (NDK en $ANDROID_NDK o ~/Android/Sdk/ndk/<versión>)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
AND="$ROOT/android"
NDK="${ANDROID_NDK:-$(ls -d "$HOME"/Android/Sdk/ndk/* | sort -V | tail -1)}"
CLANG="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
if [ ! -x "$CLANG/clang++" ]; then
  echo "No encuentro el NDK en $NDK (exporta ANDROID_NDK)"; exit 1
fi

rm -rf "$AND/app/src/main/python/etournament" "$AND/app/src/main/assets/etournament" "$AND/app/src/main/jniLibs"
mkdir -p "$AND/app/src/main/python/etournament" "$AND/app/src/main/assets/etournament"          "$AND/app/src/main/jniLibs/arm64-v8a" "$AND/app/src/main/jniLibs/x86_64"
cp "$ROOT"/etournament/*.py "$AND/app/src/main/python/etournament/"
cp -r "$ROOT/etournament/templates" "$ROOT/etournament/static" "$AND/app/src/main/assets/etournament/"

TMP=$(mktemp -d)
curl -sL -o "$TMP/src.zip" https://github.com/BieremaBoyzProgramming/bbpPairings/archive/refs/tags/v6.0.0.zip
python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$TMP/src.zip" "$TMP"
cd "$TMP/bbpPairings-6.0.0"
SRCS=$(find src -name '*.cpp')
compila() {  # $1=prefijo del compilador  $2=carpeta ABI
  "$CLANG/$1-linux-android24-clang++" -std=c++20 -O2 -DNDEBUG -Isrc -Wno-everything \
      -static-libstdc++ $SRCS -o "$AND/app/src/main/jniLibs/$2/libbbpPairings.so"
}
compila aarch64 arm64-v8a
compila x86_64 x86_64
ls -la "$AND/app/src/main/jniLibs/"*/libbbpPairings.so
echo "Listo. Ahora: cd android && ./gradlew :app:assembleDebug (o gradle :app:assembleDebug)"
