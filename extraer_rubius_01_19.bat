@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

title Extraer segmentos de Rubius 01-19
set "VOD_URL=https://www.twitch.tv/videos/2946312362"
set "OUT=trabajo\2946312362_fuentes"

echo.
echo  Extraer 19 segmentos del VOD de Rubius
echo  URL: %VOD_URL%
echo  Duracion: 75 s por segmento; selección por picos de chat.
echo  Los archivos se guardaran en: %OUT%
echo  No se descarga ni se guarda el VOD completo.
echo.

if not exist "scouting\2946312362\picos_gql.json" (
    echo No encuentro scouting\2946312362\picos_gql.json.
    goto :error
)
where python >nul 2>nul
if errorlevel 1 (
    echo No encuentro Python. Ejecuta instalar.bat primero.
    goto :error
)
where yt-dlp >nul 2>nul
if errorlevel 1 (
    echo No encuentro yt-dlp. Ejecuta instalar.bat primero.
    goto :error
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo No encuentro ffmpeg. Ejecuta instalar.bat y reinicia la terminal.
    goto :error
)

python scripts\descargar_candidatos_twitch.py "%VOD_URL%" --top 19 --dur 75 --antes 45 --separacion 120 --saltar 300 --salida "%OUT%"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" goto :failed

echo.
echo Extraccion completa. Revisa %OUT%\plan_segmentos.json y fuente_01.mp4 ... fuente_19.mp4.
echo Son segmentos fuente, no los videos finales con subtitulos.
pause
exit /b 0

:failed
echo.
echo La descarga fallo con codigo %RC%. Revisa el mensaje y %OUT%\plan_segmentos.json.
pause
exit /b %RC%

:error
pause
exit /b 1
