import asyncio
import os
import random

import discord
from discord.ext import commands
from dotenv import load_dotenv

from musica import preparar
from reproductor import Reproductor
from voz import VozDiscord, fuente_opus


env_file = os.getenv("DOOMBOT_ENV_FILE")
if not env_file and os.name == "nt":
    env_file = os.path.join(os.environ["LOCALAPPDATA"], "DoomBot", ".env")
elif not env_file:
    env_file = os.path.expanduser("~/.config/doombot/.env")
if env_file:
    load_dotenv(env_file, override=False, interpolate=False)


intents = discord.Intents.all()
bot = commands.Bot(command_prefix=".", intents=intents)


reproductores: dict[int, Reproductor] = {}


def reproductor(ctx):
    return reproductores.setdefault(ctx.guild.id, Reproductor())


@bot.event
async def on_ready():
    print(f"Conectado como {bot.user}")


@bot.event
async def on_voice_state_update(member, before, after):
    if member == bot.user and after.channel is None:
        player = reproductores.pop(member.guild.id, None)
        if player:
            player.detener(member.guild.voice_client)


async def conectar_voz(ctx):
    canal = ctx.author.voice.channel
    voz = ctx.voice_client
    if not voz:
        return await canal.connect(cls=VozDiscord, self_deaf=True)
    if voz.channel != canal:
        await voz.move_to(canal)
    return voz


@bot.command()
async def conectar(ctx):
    if not ctx.author.voice:
        return await ctx.send("Entra a un canal de voz.")
    async with reproductor(ctx).lock:
        voz = await conectar_voz(ctx)
    await ctx.send(f"Conectado a {voz.channel}.")


@bot.command()
async def desconectar(ctx):
    if not ctx.voice_client:
        return await ctx.send("No estoy en un canal de voz.")
    reproductor(ctx).detener(ctx.voice_client)
    await ctx.voice_client.disconnect()
    await ctx.send("Desconectado del canal de voz.")


@bot.command(aliases=["p", "playing"])
async def play(ctx, *, consulta: str = ""):
    if not consulta.strip():
        return await ctx.send("Usa .play seguido de un nombre o enlace.")
    if not ctx.author.voice:
        return await ctx.send("Entra a un canal de voz.")

    player = reproductor(ctx)
    async with player.lock:
        try:
            canciones = await asyncio.to_thread(preparar, consulta)
        except Exception as error:
            print("Error de búsqueda:", type(error).__name__)
            return await ctx.send("No pude leer la canción o playlist.")
        if not canciones:
            return await ctx.send("No encontré canciones.")
        if not ctx.author.voice or reproductores.get(ctx.guild.id) is not player:
            return
        voz = await conectar_voz(ctx)
        if not player.cola and voz.is_playing():
            return await ctx.send("Espera a que termine la prueba de audio.")
        iniciar = player.agregar(canciones, voz, ctx.channel)

    if len(canciones) > 1:
        await ctx.send(f"Agregué {len(canciones)} canciones.")
    elif not iniciar:
        await ctx.send(f"En cola: {canciones[0].titulo}")


@bot.command(name="discord")
async def lista_discord(ctx):
    await play(ctx, consulta="https://open.spotify.com/playlist/4ikCL8ztmEMH4jr2Akj78y")


@bot.command()
async def pausa(ctx):
    voz = ctx.voice_client
    if not voz or not voz.is_playing():
        return await ctx.send("No hay música en reproducción.")
    voz.pause()
    await ctx.send("Música pausada.")


@bot.command()
async def resume(ctx):
    voz = ctx.voice_client
    if not voz or not voz.is_paused():
        return await ctx.send("No hay música en pausa.")
    voz.resume()
    await ctx.send("Reproducción reanudada.")


@bot.command()
async def stop(ctx):
    reproductor(ctx).detener(ctx.voice_client)
    await ctx.send("Música detenida.")


@bot.command()
async def skip(ctx):
    voz = ctx.voice_client
    if not voz or len(reproductor(ctx).cola) < 2:
        return await ctx.send("No hay más canciones en la cola.")
    if voz.is_playing() or voz.is_paused():
        voz.stop()
    else:
        await ctx.send("La canción aún se está cargando.")


@bot.command()
async def remove(ctx, num: int = None):
    canciones = reproductor(ctx).cola
    if len(canciones) < 2:
        return await ctx.send("No hay canciones pendientes.")
    if num is None:
        num = len(canciones)
    if not 2 <= num <= len(canciones):
        return await ctx.send("Elige una canción pendiente según la numeración de .cola.")
    eliminada = canciones.pop(num - 1)
    reproductor(ctx).actualizar_precarga()
    await ctx.send(f"Eliminada: {eliminada.titulo}")


@bot.command()
async def clear(ctx):
    del reproductor(ctx).cola[1:]
    reproductor(ctx).actualizar_precarga()
    await ctx.send("Cola limpia.")


@bot.command(name="shuffle", aliases=["revolver", "mezclar"])
async def revolver(ctx):
    canciones = reproductor(ctx).cola
    pendientes = canciones[1:]
    random.shuffle(pendientes)
    canciones[1:] = pendientes
    reproductor(ctx).actualizar_precarga()
    await ctx.send("Cola mezclada.")


@bot.command()
async def cola(ctx, pagina: int = 1):
    titulos = [c.titulo for c in reproductor(ctx).cola]
    paginas = (len(titulos) + 4) // 5
    if not paginas:
        return await ctx.send("Cola vacía.")
    if not 1 <= pagina <= paginas:
        return await ctx.send("Página inválida.")

    def contenido():
        inicio = (pagina - 1) * 5
        filas = [f"{i}. {t}" for i, t in enumerate(titulos[inicio:inicio + 5], inicio + 1)]
        return discord.Embed(title=f"Página {pagina}/{paginas}", description="\n".join(filas))

    mensaje = await ctx.send(embed=contenido())
    if paginas == 1:
        return
    pasos = {"◀️": -1, "▶️": 1}
    for emoji in pasos:
        await mensaje.add_reaction(emoji)

    def validar(reaccion, usuario):
        return (usuario == ctx.author and reaccion.message.id == mensaje.id
                and str(reaccion.emoji) in pasos)

    while True:
        try:
            reaccion, usuario = await bot.wait_for("reaction_add", timeout=60, check=validar)
        except asyncio.TimeoutError:
            return
        pagina = max(1, min(paginas, pagina + pasos[str(reaccion.emoji)]))
        await mensaje.edit(embed=contenido())
        await mensaje.remove_reaction(reaccion, usuario)



@bot.command(name="prueba")
async def prueba_audio(ctx):
    estado = ctx.author.voice
    if not estado:
        return await ctx.send("Entra a un canal de voz para probar el audio.")
    canal = estado.channel
    voz = ctx.voice_client
    if voz and voz.channel != canal:
        return await ctx.send("Entra al mismo canal que el bot.")
    if estado.deaf or estado.self_deaf:
        return await ctx.send("Tienes el audio desactivado. Revisa el icono de auriculares.")
    if not canal.permissions_for(ctx.guild.me).speak:
        return await ctx.send("Me falta el permiso Hablar en este canal.")
    if not voz:
        async with reproductor(ctx).lock:
            voz = await conectar_voz(ctx)
    bot_estado = ctx.guild.me.voice
    if bot_estado and (bot_estado.mute or bot_estado.self_mute or bot_estado.suppress):
        return await ctx.send("Estoy silenciado o sin permiso para intervenir en el canal.")
    if voz.is_playing() or voz.is_paused() or reproductor(ctx).cola:
        return await ctx.send("Usa .stop antes de la prueba.")
    errores = []
    conexion = voz._connection
    inicio = conexion.enviados
    fallidos = conexion.fallidos
    voz.play(fuente_opus('sine=frequency=440:duration=3', tono=True),
             after=lambda e: errores.append(e) if e else None)
    await ctx.send("Emitiré un tono suave durante tres segundos.")
    await asyncio.sleep(3.5)
    paquetes = conexion.enviados - inicio
    perdidos = conexion.fallidos - fallidos
    dave = "listo" if conexion.can_encrypt else "pendiente" if conexion.dave_protocol_version else "sin negociar"
    codigo = f" (error {conexion.ultimo_error})" if perdidos else ""
    if errores:
        print("Error de prueba:", errores[0])
    await ctx.send(f"UDP aceptados por el sistema: {paquetes}. Fallos UDP: {perdidos}{codigo}. DAVE: {dave}. Errores de audio: {len(errores)}.")


def main():
    bot.run(os.environ["DISCORD_TOKEN"])


if __name__ == "__main__":
    main()
