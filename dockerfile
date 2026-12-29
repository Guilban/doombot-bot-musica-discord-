# Imagen base de Python
FROM python:3.11-slim

# Instalar ffmpeg (lo necesita para audio)
RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

# Crear directorio de trabajo
WORKDIR /app

# Copiar dependencias
COPY requirements.txt ./

# Instalar dependencias
RUN pip install --no-cache-dir -r requirements.txt

# Incluir únicamente los módulos necesarios para ejecutar el bot.
COPY doombot.py musica.py reproductor.py voz.py ./

# Comando para ejecutar el bot
CMD ["python", "doombot.py"]
