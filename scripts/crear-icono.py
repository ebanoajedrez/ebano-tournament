#!/usr/bin/env python3
"""Genera el icono de ÉbanoTournament (PNG e ICO) con Pillow."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
DEST = RAIZ / "etournament" / "static"


def fuente(tam):
    for ruta in (
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/seguisym.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, tam)
    return ImageFont.load_default()


def crear(tam=512):
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(tam * 0.22)
    # fondo verde ébano con banda dorada inferior
    d.rounded_rectangle([0, 0, tam - 1, tam - 1], radius=r, fill=(47, 93, 58, 255))
    d.rounded_rectangle([0, int(tam * 0.86), tam - 1, tam - 1], radius=r, fill=(185, 138, 46, 255))
    d.rectangle([0, int(tam * 0.86), tam - 1, int(tam * 0.93)], fill=(185, 138, 46, 255))
    # caballo blanco
    f = fuente(int(tam * 0.66))
    texto = "\u265e"
    caja = d.textbbox((0, 0), texto, font=f)
    w, h = caja[2] - caja[0], caja[3] - caja[1]
    d.text(((tam - w) / 2 - caja[0], (tam - h) / 2 - caja[1] - tam * 0.03), texto, font=f, fill=(243, 233, 207, 255))
    return img


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    base = crear(512)
    base.save(DEST / "icono.png")
    base.resize((256, 256), Image.LANCZOS).save(DEST / "icono-256.png")
    base.save(DEST / "icono.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("Iconos creados en", DEST)


if __name__ == "__main__":
    main()
