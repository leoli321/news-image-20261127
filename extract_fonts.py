#!/usr/bin/env python3
"""Build-time font extractor for the news-image entry.

Rasterises the glyphs main.py needs from the DejaVu fonts installed on
this machine and packs them into fonts.bin, a small binary bitmap-font
file that main.py (pure standard library) reads at run time.

Run once at build time:  python3 extract_fonts.py
Requires Pillow locally; the generated fonts.bin needs nothing.
"""
import struct
from PIL import Image, ImageDraw, ImageFont

SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SERIF_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

# (set name, ttf path, pixel size)
SETS = [
    ("masthead", SERIF_BOLD, 50),
    ("date", SANS_BOLD, 33),
    ("leadhead", SERIF_BOLD, 39),
    ("head", SERIF_BOLD, 25),
    ("leadbody", SANS, 20),
    ("body", SANS, 18),
    ("kicker", SANS_BOLD, 15),
    ("small", SANS, 15),
]

# Printable ASCII plus the few extras the page text uses.
CODEPOINTS = list(range(32, 127)) + [0x00B7, 0x2013, 0x2014, 0x2019]


def extract(ttf, size):
    font = ImageFont.truetype(ttf, size)
    ascent, descent = font.getmetrics()
    glyphs = []
    for cp in CODEPOINTS:
        ch = chr(cp)
        advance = round(ImageDraw.Draw(Image.new("L", (8, 8))).textlength(ch, font=font))
        if ch == " ":
            glyphs.append((cp, advance, 0, 0, 0, 0, b""))
            continue
        pad = size
        canvas = Image.new("L", (advance + 2 * pad, ascent + descent + 2 * pad), 0)
        d = ImageDraw.Draw(canvas)
        d.text((pad, pad), ch, font=font, fill=255, anchor="la")
        bbox = canvas.getbbox()
        if bbox is None:
            glyphs.append((cp, advance, 0, 0, 0, 0, b""))
            continue
        ink = canvas.crop(bbox)
        w, h = ink.size
        dx = bbox[0] - pad          # ink left relative to pen x
        dy = bbox[1] - pad          # ink top relative to ascender line
        glyphs.append((cp, advance, dx, dy, w, h, ink.tobytes()))
    return ascent, descent, glyphs


def main():
    out = bytearray()
    out += b"MFNT1"
    out += struct.pack("<B", len(SETS))
    for name, ttf, size in SETS:
        ascent, descent, glyphs = extract(ttf, size)
        nb = name.encode("ascii")
        out += struct.pack("<B", len(nb)) + nb
        out += struct.pack("<HHH", ascent, descent, len(glyphs))
        for cp, advance, dx, dy, w, h, data in glyphs:
            out += struct.pack("<I H h h H H", cp, advance, dx, dy, w, h)
            out += data
        print(f"set {name}: size={size} ascent={ascent} descent={descent} glyphs={len(glyphs)}")
    with open("fonts.bin", "wb") as f:
        f.write(out)
    print("fonts.bin:", len(out), "bytes")


if __name__ == "__main__":
    main()
