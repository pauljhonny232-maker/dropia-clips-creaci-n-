@echo off
rem Punto de entrada en Windows: crea .venv si falta, instala dependencias y ejecuta split_clips\clips.py con los mismos argumentos.
rem   clips.bat hacer --vod 2944331680 --start 8170 --end 8245 --name vegetta_27
rem   clips.bat segment 2944331680 8170 8245 vegetta_27_src.mp4
rem   clips.bat transcribe src.mp4 words.json --shift 8168.4
rem   clips.bat render src.mp4 out.mp4 --start 1.6 --dur 75 --layout split --cam 0,0,480,480 --game 0,0,1104,1080 --words words.json --words-shift -8168.4
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo Creando entorno virtual .venv ...
  py -3 -m venv .venv || python -m venv .venv
  if errorlevel 1 goto :error
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install yt-dlp imageio-ffmpeg faster-whisper numpy
  if errorlevel 1 goto :error
)
".venv\Scripts\python.exe" "split_clips\clips.py" %*
exit /b %errorlevel%
:error
echo No se pudo preparar el entorno. Instala Python 3 desde https://www.python.org y vuelve a intentarlo.
exit /b 1
