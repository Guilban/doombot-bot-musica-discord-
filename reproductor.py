"""Una cola por servidor, administrada desde el bucle de eventos de Discord."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress

import discord

from musica import Cancion, extraer_audio
from voz import fuente_opus

# Una sola extracción simultánea para limitar el consumo de RAM.
_extracciones = ThreadPoolExecutor(max_workers=1, thread_name_prefix="youtube")


def _extraer(cancion):
    return asyncio.get_running_loop().run_in_executor(_extracciones, extraer_audio, cancion)


class Reproductor:
    def __init__(self):
        self.cola: list[Cancion] = []
        self.lock = asyncio.Lock()
        self.tarea = None
        self._sonando = False
        self._siguiente = None
        self._precarga = None

    def actualizar_precarga(self):
        siguiente = self.cola[1] if self._sonando and len(self.cola) > 1 else None
        if siguiente is self._siguiente:
            return
        if self._precarga is not None:
            # Si yt-dlp ya empezó, se descarta el resultado al terminar.
            if not self._precarga.cancel() and not self._precarga.cancelled():
                self._precarga.exception()
        self._siguiente = siguiente
        self._precarga = _extraer(siguiente) if siguiente else None

    async def _resolver(self, actual):
        if actual is self._siguiente:
            pendiente = self._precarga
            self._precarga = self._siguiente = None
            try:
                return await pendiente
            except Exception as error:
                logging.warning("Falló la precarga (%s), reintentando", type(error).__name__)
        return await _extraer(actual)

    def agregar(self, canciones, voz, canal):
        iniciar = not self.cola
        self.cola.extend(canciones)
        if iniciar and self.cola:
            self.tarea = asyncio.create_task(self._reproducir(voz, canal))
        self.actualizar_precarga()
        return iniciar

    def detener(self, voz):
        self.cola.clear()
        self._sonando = False
        self.actualizar_precarga()
        if self.tarea:
            self.tarea.cancel()
            self.tarea = None
        if voz:
            voz.stop()

    async def _reproducir(self, voz, canal):
        while self.cola:
            actual = self.cola[0]
            try:
                actual.titulo, url = await self._resolver(actual)
                if not voz.is_connected():
                    self.cola.clear()
                    break
                terminado = self._iniciar(voz, url)
                self._sonando = True
                self.actualizar_precarga()
                with suppress(discord.HTTPException):
                    await canal.send(f"Reproduciendo: {actual.titulo}")
                error = await terminado
                if error:
                    raise error
            except Exception as error:
                logging.warning("Error de reproducción (%s)", type(error).__name__)
                with suppress(discord.HTTPException):
                    await canal.send(f"No pude reproducir {actual.titulo}.")
            self._sonando = False
            self.cola.pop(0)
        self.tarea = None

    @staticmethod
    def _iniciar(voz, url):
        loop = asyncio.get_running_loop()
        terminado = loop.create_future()

        def finalizar(error):
            if not terminado.done():
                terminado.set_result(error)

        fuente = fuente_opus(url)
        try:
            voz.play(fuente, after=lambda error: loop.call_soon_threadsafe(finalizar, error))
        except Exception:
            fuente.cleanup()
            raise
        return terminado
