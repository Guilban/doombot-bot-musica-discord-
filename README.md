# DoomBot

Bot de música para Discord con cola por servidor y precarga de la siguiente canción.
Usa yt-dlp para reproducir contenido público sin cookies. Los enlaces de Spotify
se convierten en búsquedas por título y artista en YouTube.

## Inicio en Linux

Instala Python 3.12 con venv, FFmpeg y libopus. Desde la carpeta del proyecto ejecuta

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p ~/.config/doombot
test -e ~/.config/doombot/.env || install -m 600 .env.example ~/.config/doombot/.env
```

Edita `~/.config/doombot/.env` antes de ejecutar `python doombot.py`.
Define `DISCORD_TOKEN` y, para usar Spotify, `SPOTIFY_CLIENT_ID` y
`SPOTIFY_CLIENT_SECRET`. También puedes definir las variables en el entorno
o indicar la ruta del archivo con `DOOMBOT_ENV_FILE`.

En Discord habilita los intents privilegiados que solicita el bot y dale permisos
para leer y enviar mensajes, conectarse y hablar en el canal de voz.

Para usar `doombot.service`, ajusta el usuario, el entorno virtual y las rutas a tu
servidor. La unidad presupone una cuenta `doombot`, el proyecto en `/opt/doombot`,
un directorio de datos en `/var/lib/doombot` y las variables en `/etc/doombot/bot.env`.
Detén cualquier instancia anterior antes de iniciar otra con el mismo token.

## Pruebas y comandos

Ejecuta `python -m unittest -q` para las pruebas locales. En Discord usa `.prueba`
para comprobar el sonido, `.p nombre o enlace` para reproducir, `.cola` para
ver la lista y `.skip` para avanzar. `.help` muestra todos los comandos.
