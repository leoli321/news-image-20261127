#!/usr/bin/env python3
"""Sum up 27 November 2026's world news in one image.

Renders a one-page newspaper front page (1024x1024 PNG) from the day's
wire reports: a lead story, five further stories and a numbers box.
Pure Python standard library: fonts.bin (built by extract_fonts.py from
DejaVu fonts) supplies the glyphs, and the PNG encoder below is zlib +
struct only. No network, no third-party packages, deterministic.
"""
import os
import struct
import zlib

W = H = 1024
PAPER = (247, 242, 230)
INK = (22, 18, 14)
RED = (148, 32, 22)
FAINT = (120, 108, 88)
RULE = (60, 52, 40)

DATE_LINE = "FRIDAY 27 NOVEMBER 2026"

LEAD_KICKER = "LEAD STORY - MIDDLE EAST"
LEAD_HEAD = "MISSILES DOWNED OVER RIYADH"
LEAD_BODY = (
    "Saudi air defences intercepted two Houthi ballistic missiles aimed at "
    "Riyadh, and downed a cruise missile and a drone in the west. The Jazan "
    "refinery was hit; coalition jets struck the launch sites at Hodeidah."
)

STORIES = [
    ("TRUMP, RUTTE: DON'T WIDEN WAR",
     "Trump and NATO chief Rutte warned Russia not to widen the Ukraine "
     "war; Trump then amended the statement to warn Ukraine too."),
    ("ZELENSKYY: BIG STRIKE COMING",
     "Zelenskyy warned of a new mass strike on the power grid, as six "
     "regions fixed damage from 113 drones and missiles overnight."),
    ("MYANMAR DEFIES WORLD COURT",
     "Leader Min Aung Hlaing said Myanmar will not comply with the parts of "
     "the World Court genocide ruling he called inappropriate."),
    ("THANKSGIVING STORMS LASH US",
     "Heavy rain, strong winds and flooding swept across much of the United "
     "States on Thanksgiving Day."),
    ("13 DEAD IN INDONESIA MINE FLOOD",
     "Floodwater drowned an illegal gold mine near Bogor: 13 miners dead, "
     "13 still trapped in a shaft 100 metres down."),
]

NUMBERS_TITLE = "THE DAY IN NUMBERS"
NUMBERS = [
    "113 - drones in one night over Ukraine",
    "2 - missiles intercepted over Riyadh",
    "13 - miners dead in Bogor, 13 trapped",
    "6 - regions repairing the power grid",
]

FOOTER_1 = "SOURCES: AFP - AP - REUTERS - XINHUA - AS REPORTED ON 27 NOVEMBER 2026"
FOOTER_2 = "One image, one day: the world as the wires reported it."


# ---------------------------------------------------------------- fonts
def load_fonts(path):
    data = open(path, "rb").read()
    assert data[:5] == b"MFNT1", "bad fonts.bin"
    pos = 5
    (nsets,) = struct.unpack_from("<B", data, pos)
    pos += 1
    sets = {}
    for _ in range(nsets):
        (nlen,) = struct.unpack_from("<B", data, pos)
        pos += 1
        name = data[pos:pos + nlen].decode("ascii")
        pos += nlen
        ascent, descent, nglyphs = struct.unpack_from("<HHH", data, pos)
        pos += 6
        glyphs = {}
        for _ in range(nglyphs):
            cp, adv, dx, dy, w, h = struct.unpack_from("<IHhhHH", data, pos)
            pos += 14
            glyphs[cp] = (adv, dx, dy, w, h, data[pos:pos + w * h])
            pos += w * h
        sets[name] = (ascent, descent, glyphs)
    return sets


FONTS = load_fonts(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts.bin"))


def text_width(font, text, tracking=0):
    _, _, glyphs = FONTS[font]
    total = 0
    for ch in text:
        g = glyphs.get(ord(ch))
        if g is None:
            g = glyphs[ord("?")]
        total += g[0] + tracking
    return total - (tracking if text else 0)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.px = bytearray(PAPER) * (W * H)

    def fill_rect(self, x, y, w, h, color):
        r, g, b = color
        row = bytes((r, g, b)) * w
        for yy in range(max(0, y), min(H, y + h)):
            off = (yy * W + x) * 3
            self.px[off:off + w * 3] = row

    def draw_text(self, font, x, y_asc, text, color, tracking=0):
        """Draw text with pen at (x, y_asc): y_asc is the ascender line."""
        _, _, glyphs = FONTS[font]
        cr, cg, cb = color
        pen = x
        for ch in text:
            g = glyphs.get(ord(ch)) or glyphs[ord("?")]
            adv, dx, dy, w, h, bits = g
            gx, gy = pen + dx, y_asc + dy
            for row in range(h):
                yy = gy + row
                if yy < 0 or yy >= H:
                    continue
                base = row * w
                off = (yy * W + gx) * 3
                for col in range(w):
                    a = bits[base + col]
                    if a == 0:
                        continue
                    xx = gx + col
                    if xx < 0 or xx >= W:
                        continue
                    o = off + col * 3
                    if a == 255:
                        self.px[o] = cr
                        self.px[o + 1] = cg
                        self.px[o + 2] = cb
                    else:
                        ia = 255 - a
                        self.px[o] = (cr * a + self.px[o] * ia) // 255
                        self.px[o + 1] = (cg * a + self.px[o + 1] * ia) // 255
                        self.px[o + 2] = (cb * a + self.px[o + 2] * ia) // 255
            pen += adv + tracking
        return pen - (tracking if text else 0)

    def text_centered(self, font, cx, y_asc, text, color, tracking=0):
        w = text_width(font, text, tracking)
        return self.draw_text(font, cx - w // 2, y_asc, text, color, tracking)

    def save_png(self, path):
        raw = bytearray()
        stride = W * 3
        for yy in range(H):
            raw.append(0)
            raw += self.px[yy * stride:(yy + 1) * stride]

        def chunk(tag, payload):
            c = struct.pack(">I", len(payload)) + tag + payload
            return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        png += chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)
        return len(png)


def wrap(font, text, max_width):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(font, trial) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- page
def draw_story(c, x, y, head, body, col_w):
    """One grid story: headline wrapped to the column, then the summary.
    Returns the y just below the summary."""
    lines = wrap("head", head, col_w)
    for i, line in enumerate(lines):
        c.draw_text("head", x, y + i * 30, line, INK)
    yy = y + 34 + (len(lines) - 1) * 30
    for line in wrap("body", body, col_w):
        c.draw_text("body", x, yy, line, INK)
        yy += 24
    return yy


def render():
    c = Canvas()
    # double frame
    c.fill_rect(18, 18, W - 36, 2, INK)
    c.fill_rect(18, H - 20, W - 36, 2, INK)
    c.fill_rect(18, 18, 2, H - 36, INK)
    c.fill_rect(W - 20, 18, 2, H - 36, INK)
    c.fill_rect(26, 26, W - 52, 1, INK)
    c.fill_rect(26, H - 27, W - 52, 1, INK)
    c.fill_rect(26, 26, 1, H - 52, INK)
    c.fill_rect(W - 27, 26, 1, H - 52, INK)

    # masthead
    c.text_centered("kicker", W // 2, 58, "FROM THE WIRES - ONE DAY - ONE IMAGE", RED, tracking=3)
    c.text_centered("masthead", W // 2, 90, "THE WORLD IN ONE PICTURE", INK)
    c.fill_rect(64, 162, W - 128, 4, INK)
    c.fill_rect(64, 170, W - 128, 1, INK)
    c.text_centered("date", W // 2, 188, DATE_LINE, INK, tracking=4)
    c.fill_rect(64, 240, W - 128, 1, RULE)

    # lead story
    x0, wfull = 64, W - 128
    c.draw_text("kicker", x0, 264, LEAD_KICKER, RED, tracking=2)
    c.draw_text("leadhead", x0, 292, LEAD_HEAD, INK)
    y = 348
    for line in wrap("leadbody", LEAD_BODY, wfull):
        c.draw_text("leadbody", x0, y, line, INK)
        y += 29
    c.fill_rect(64, 448, W - 128, 2, INK)
    c.fill_rect(64, 453, W - 128, 1, RULE)

    # two-column story grid; headlines wrap inside their column
    col_x = (64, 536)
    col_w = 424
    rows_y = (480, 622, 764)
    cells = [(0, 0, STORIES[0]), (1, 0, STORIES[1]),
             (0, 1, STORIES[2]), (1, 1, STORIES[3]),
             (0, 2, STORIES[4])]
    for col, row, (head, body) in cells:
        draw_story(c, col_x[col], rows_y[row], head, body, col_w)
    # numbers box in the empty cell (right, row 3)
    x, y = col_x[1], rows_y[2]
    c.draw_text("kicker", x, y + 2, NUMBERS_TITLE, RED, tracking=2)
    yy = y + 36
    for line in NUMBERS:
        c.draw_text("body", x, yy, line, INK)
        yy += 24
    # column divider
    c.fill_rect(512, 476, 1, 396, FAINT)

    # footer
    c.fill_rect(64, 906, W - 128, 1, RULE)
    c.text_centered("kicker", W // 2, 928, FOOTER_1, INK, tracking=1)
    c.text_centered("small", W // 2, 956, FOOTER_2, FAINT)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = render().save_png(os.path.join(out_dir, "entry.png"))
    print("entry.png written:", size, "bytes")


if __name__ == "__main__":
    main()
