# DoomBot

Bot de música para Discord con cola por servidor y precarga de la siguiente canción.
Usa yt-dlp; la configuración predeterminada no usa cookies. Los enlaces de Spotify
se convierten en búsquedas por título y artista en YouTube.

## Docker / Proxmox

En un contenedor Linux con Docker Engine y Docker Compose instalados, desde la
raíz del repositorio:

```bash
test -f .env || (umask 077; cp .env.example .env)
chmod 600 .env
nano .env
```

Configura `DISCORD_TOKEN` y las credenciales opcionales de Spotify. No subas
el archivo `.env` a GitHub. Detén cualquier instancia anterior de DoomBot
antes de iniciar esta instalación con el mismo token.

```bash
docker compose config --quiet
docker compose build
docker compose up -d
docker compose logs -f --tail=100
```

La imagen utiliza Python 3.12, FFmpeg, libopus y Deno (declarado en
`requirements.txt`). La construcción ejecuta las pruebas unitarias y una
prueba local de codificación de audio sin iniciar sesión en Discord.
El bot se ejecuta sin privilegios de root, se reinicia automáticamente
y no necesita publicar puertos.

Para repetir solo las pruebas unitarias sin iniciar el bot:

```bash
docker compose run --rm --no-deps doombot python -m unittest -q test_doombot
```

Para actualizar una instalación existente, conserva tu `.env` local:

```bash
git pull --ff-only
docker compose build
docker compose up -d
```

Si la construcción falla, revisa el error antes de reiniciar el servicio.
Utiliza el bot únicamente con contenido propio, de dominio público o para
el que cuentes con autorización de reproducción.

### Sesión opcional (contenido autorizado)

Para contenido propio o autorizado que requiera una sesión, puedes proporcionar
un archivo local `cookies.txt` en formato Netscape. No lo compartas ni lo subas
a GitHub: contiene credenciales de sesión. El archivo está excluido de Git y
del contexto de construcción Docker.

Si ya tienes el archivo, guárdalo en la raíz del repositorio en el servidor.
La imagen ejecuta el bot como UID/GID 10001. Desde una consola de administración:

```bash
chown 10001:10001 cookies.txt
chmod 600 cookies.txt
docker compose -f compose.yaml -f compose.cookies.yaml config --quiet
docker compose -f compose.yaml -f compose.cookies.yaml up -d --build
docker compose exec doombot test -r /run/doombot/cookies.txt
```

La configuración adicional monta el archivo en solo lectura. El bot usa una
copia temporal privada por extracción, que se elimina al terminar.
`AUDIO_SESION` registra si se configuraron cookies, no su validez ni su contenido.
El selector de formatos y la codificación de audio permanecen sin cambios.
No se garantiza que una sesión ofrezca otros formatos ni una mejor calidad.
Para volver al modo sin cookies: `docker compose up -d --force-recreate`.
Fuera de Docker, puedes indicar la ruta mediante `DOOMBOT_COOKIE_FILE`.

### Diagnóstico de calidad de audio

```bash
docker compose logs -f --tail=100 doombot
```

Las líneas `AUDIO_ORIGEN` muestran metadatos disponibles del formato seleccionado
y `AUDIO_SALIDA` muestra los parámetros de codificación configurados (el
bitrate objetivo no es una medición del bitrate real). Si algún dato de origen
no está disponible, aparece como `null`; el bitrate total no equivale
necesariamente al bitrate de audio. La precarga puede producir registros de
origen antes de que comience la reproducción. Los nuevos registros no incluyen
URLs, títulos, cabeceras ni credenciales.

El comando `.prueba` genera un tono local y permite comprobar la cadena de voz
sin acceder a contenido externo.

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
