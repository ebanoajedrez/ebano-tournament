# ÉbanoTournament para Android

La app de Android es un envoltorio nativo (Kotlin + WebView) que lleva dentro el mismo
ÉbanoTournament de escritorio: un Python 3.12 embebido con **Chaquopy** que levanta el servidor
(FastAPI + uvicorn) en `127.0.0.1:8080` y una WebView que abre la administración. Funciona sin Internet.

- Motor de emparejamientos: **bbpPairings v6.0.0** compilado con el NDK para ARM64 y x86_64
  (se empaqueta como `libbbpPairings.so` y se ejecuta desde `nativeLibraryDir`).
- Datos: SQLite en el directorio privado de la app (`files/datos/ebano.db`).
- Sin dependencias de AndroidX: una sola Activity hecha en código.

## Construir

1. Requisitos: JDK 17, Android SDK (plataformas 34, build-tools 34), Gradle 8.9, NDK 27 y un
   Python 3.12 en el host para que Chaquopy construya los requisitos (`uv python install 3.12`;
   o exporta `CHAQUOPY_PYTHON=/ruta/python3.12`).
2. Prepara fuentes y motor: `bash scripts/android-prep.sh` (descarga bbpPairings y compila los .so).
3. Compila:

   ```bash
   cd android
   export JAVA_HOME=$HOME/.local/opt/jdk-17.0.21.1+2
   ~/.local/opt/gradle-8.9/bin/gradle :app:assembleDebug
   ```

   El APK queda en `android/app/build/outputs/apk/debug/app-debug.apk` (firma de depuración,
   instalable en cualquier móvil con «orígenes desconocidos»).
4. Probar en el emulador x86_64: `adb install -r app-debug.apk`, abrir «ÉbanoTournament».
   Para probar desde el host: `adb forward tcp:18080 tcp:8080` y `curl http://127.0.0.1:18080/health`.
