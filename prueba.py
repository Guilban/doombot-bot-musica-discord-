import sys

from yt_dlp import YoutubeDL

from musica import opciones_youtube


def download_info(url):
    with YoutubeDL(opciones_youtube()) as ydl:
        return ydl.extract_info(url, download=False)


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "https://www.youtube.com/watch?v=Qp3b-RXtz4w"
    print("Título:", download_info(url)["title"])
