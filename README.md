# Undress Tournament en Nintendo Switch: port nativo no oficial

<p align="center"><img src="images/banner.jpg" alt="Logo de Undress Tournament, aventura con combates de piedra, papel o tijera hecha con Unity" width="640"></p>

Port de [Undress Tournament](https://store.steampowered.com/app/966460/), una aventura con combates de piedra, papel o tijera, para jugarla **de forma nativa en una Nintendo Switch con Atmosphère**, a partir de **tu propia copia de Steam**.
Sin streaming, sin Linux y sin emulador: corre como un programa homebrew (`.nro`), con pantalla táctil o con un cursor que se mueve con el stick. Los videos se ven desde la SD, sin internet.

*[English summary below](#english)*

> **Juego para adultos (+18).** Este repositorio no muestra contenido explícito.
>
> **Acá no están el juego, sus videos ni el motor.** Es gratis en Steam: bajalo de ahí con tu cuenta.
> Es un proyecto de fans, sin relación con HawkX Games, Double Mirage Studio, Unity ni Nintendo. El juego, su logo y sus videos pertenecen a sus autores y no están bajo la licencia MIT.

<p align="center"><img src="images/icon.jpg" alt="Ícono de Undress Tournament para el menú de homebrew de Nintendo Switch" width="200"></p>

## Estado

| | |
|---|---|
| En una consola real | funciona, según quien lo jugó; unos 31 FPS en modo portátil |
| Videos en la consola | funcionan, según quien lo jugó. En el que quedó medido, ninguna imagen se salteó: 5,4 ms para decodificar cada una, con el chip de video |
| Los 13 videos | probados uno por uno en emulador |
| Sonido de los videos | la última mejora, que lo lee por adelantado, se probó solo en emulador |
| Juego completo | **sin comprobar** |

Los logros, la compra de oro y demás funciones de Steam no están.

## Cómo se juega

Abrí el menú de homebrew **manteniendo R al iniciar un juego**, así el programa tiene toda la memoria, y elegí Undress Tournament.

| | |
|---|---|
| Pantalla | tocá para elegir |
| Stick izquierdo | mueve el cursor |
| A | clic; mantenelo apretado para arrastrar |
| X | clic derecho |
| B o + | escape |
| + y − juntos | cerrar |

Si algo falla, el detalle queda en `/undress/log.txt` de la SD. Si se cuelga al abrir un video, creá un archivo vacío `/undress/novideohw.txt`: apaga el chip de video y usa el procesador.

## Qué necesitás

- Una Switch con Atmosphère y el menú de homebrew, y 1 GB libre en la SD.
- El juego instalado desde Steam (es gratis; solo hay versión de Windows).
- Una PC con Windows, Git Bash, Python 3 y [devkitPro](https://devkitpro.org/) en `C:\devkitPro` (devkitA64, libnx, switch-mesa, switch-zlib y switch-ffmpeg).
- Unity **2022.3.56f1** con soporte de Android (SDK, NDK y JDK), instalado desde Unity.
- El archivo `2022.3.56f1.dump` del proyecto [TypeTreeDumps](https://github.com/AssetRipper/TypeTreeDumps).

## Cómo se arma

`JUEGO` es la carpeta `Undress Tournament_Data` de tu copia.

1. Opcional, el ícono. Usa el logo que Steam ya guardó en tu PC:

       powershell -ExecutionPolicy Bypass -File icon.ps1 "C:\Program Files (x86)\Steam\appcache\librarycache\966460\logo.png" "C:\ruta\icon.jpg"

2. **Armá todo.** `EDITOR` es la carpeta de Unity que contiene `Data`, y `TRABAJO` una carpeta nueva, de ruta corta y sin espacios. Baja las dos herramientas, les aplica los cambios de `patches` y deja el resultado en `TRABAJO/sd`. Tarda unos minutos:

       bash build.sh EDITOR "JUEGO" 2022.3.56f1.dump TRABAJO icon.jpg

3. **Bajá los videos**, unos 240 MB. El juego los transmite desde el sitio de su autor; el script lee esas direcciones de tu copia. La dirección original de la introducción ya no existe, así que usa la del otro sitio, que tiene un archivo con el mismo nombre. Sin videos el juego anda igual y los saltea:

       bash videos.sh "JUEGO" TRABAJO/sd/undress/videos

4. Copiá el contenido de `TRABAJO/sd` a la raíz de la SD.

No compartas la carpeta armada: contiene el juego y partes de Unity.

## Cómo funciona

Los scripts del juego se compilan para ARM64 con las herramientas de Unity, y la biblioteca de Unity para Android corre sobre una capa que contesta lo que le pediría a Android. Eso lo hacen [unity-gles-convert](https://github.com/dxmxlxtxxn/unity-gles-convert) y [nx-unity](https://github.com/dxmxlxtxxn/nx-unity), hechas para el port de [Nunholy](https://github.com/dxmxlxtxxn/nunholy-switch).

Lo que este juego necesitó de más, útil si estás portando otro de Unity:

| | |
|---|---|
| Shaders de Direct3D 11 | la versión de Windows no trae shaders de OpenGL. `shaders/` los desarma con el `d3dcompiler` de Windows y los traduce a GLSL ES 3.1 |
| VideoPlayer | `video.c` responde las funciones de `UnityEngine.Video.VideoPlayer` con FFmpeg: chip de video primero, procesador si falla. Busca el archivo por su nombre en `/undress/videos` |
| FFmpeg recortado | `video_formats.c` deja solo H.264, AAC y MP4. Con todos los formatos, el programa pesaba 20 MB y hacía caer al emulador |
| Versión del motor | el juego usa 2022.3.32 y se arma con 2022.3.56. Dos bloques de ajustes ganaron un campo y hay que agregarlo |
| Steam | `nosteam.ps1` saca de Steamworks.NET la verificación que corta el juego cuando Steam no está |

| Archivo | Para qué |
|---|---|
| `build.sh` | arma todo, de la copia de Steam a la carpeta para la SD |
| `videos.sh` | baja los videos |
| `shaders/` | el traductor de shaders |
| `patches/` | los cambios a las dos herramientas, incluido el reproductor de video |
| `nosteam.ps1` | el cambio a Steamworks.NET |
| `app-undress.mk`, `icon.ps1` | nombre, carpeta e ícono del programa |

## English

Unofficial native port of **Undress Tournament** (Unity 2022 rock-paper-scissors adventure, free on Steam, **adults only**) to a **Nintendo Switch** running Atmosphère. It is homebrew: no streaming, no Linux, no emulation on the console.
**No game files, videos or engine files are included**; you need your own Steam copy (Windows), Unity 2022.3.56f1 with Android support, devkitPro with switch-ffmpeg, Python 3 and Git Bash on Windows.

    bash build.sh UNITY_EDITOR GAME_DATA 2022.3.56f1.dump WORK [icon.jpg]
    bash videos.sh GAME_DATA WORK/sd/undress/videos

Then copy the contents of `WORK/sd` to the root of the SD card and open it from the homebrew menu, holding R while starting a game. `videos.sh` downloads the videos the game would stream from its author's site, using the addresses in your own copy; without them the game skips them.

Play by touch, or move a cursor with the left stick and click with A (hold it to drag). On a real console it works according to the person who played it, videos included, at about 31 FPS handheld. All 13 videos were tested in an emulator. The latest sound change for videos was only tested in an emulator, and **the whole game has not been checked.** Steam achievements and gold purchases are not available.

Useful for other **Unity** ports: a Direct3D 11 bytecode to GLSL ES 3.1 shader translator, and a `VideoPlayer` replacement built on FFmpeg with the Switch's video unit.

## Licencia

MIT para los textos, scripts y parches de este repositorio. El logo del juego queda fuera: es de sus autores.

El programa armado incluye FFmpeg de devkitPro (switch-ffmpeg), compilado bajo la **GPL**: si repartís un `.nro` con video, se aplican las condiciones de la GPL.
