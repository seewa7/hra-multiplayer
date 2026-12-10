#!/usr/bin/env python3
"""
Nástroj pro generování spritů a atlasu pro třídu Mág (Mage).
Vytváří:
  - public/assets/mage/walk.png (chůze ve 4 směrech, 4 snímky)
  - public/assets/mage/fire_pulse.png (základní útok 360° dokola, 3 snímky)
  - public/assets/mage/fireball.png (vržení ohnivé koule na dálku, 3 snímky)
  - public/assets/mage/atlas.json (definice buněk a kotev chodidel)
  - kopie do assets-src/mage/

Postava má ve hře výšku cca 22 px, kotvy chodidel jsou sjednocené,
takže postava při přepínání animací neposkakuje.
"""

import json
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets-src", "mage")
OUT = os.path.join(ROOT, "public", "assets", "mage")

os.makedirs(SRC, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

# Paleta barev
P_HAT_DARK = (43, 20, 66, 255)
P_HAT_MAIN = (74, 35, 115, 255)
P_HAT_LIGHT = (107, 59, 167, 255)
P_GOLD = (246, 224, 94, 255)
P_GOLD_DARK = (183, 121, 31, 255)
P_SKIN = (251, 211, 141, 255)
P_SKIN_SHADOW = (226, 167, 122, 255)
P_BEARD = (247, 250, 252, 255)
P_BEARD_SHADOW = (203, 213, 224, 255)
P_EYE = (99, 179, 237, 255)
P_STAFF = (116, 66, 16, 255)
P_STAFF_LIGHT = (160, 100, 30, 255)
P_BOOT = (26, 32, 44, 255)

# Oheň a kouzla
F_CORE = (255, 255, 240, 255)
F_YELLOW = (255, 235, 59, 255)
F_ORANGE = (255, 120, 20, 255)
F_DARK = (215, 38, 10, 240)
F_SMOKE = (100, 100, 120, 180)

DIRS = ["down", "left", "right", "up"]

def write_png(path, w, h, rgba_bytes):
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    sig = b'\x89PNG\r\n\x1a\n'
    ihdr = chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(rgba_bytes[y*w*4:(y+1)*w*4])
    idat = chunk(b'IDAT', zlib.compress(bytes(raw)))
    iend = chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(sig + ihdr + idat + iend)

class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.data = bytearray(w * h * 4)

    def set(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            idx = (y * self.w + x) * 4
            self.data[idx:idx+4] = bytes(col)

    def fill_rect(self, x0, y0, w, h, col):
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                self.set(x, y, col)

    def circle(self, cx, cy, r, col):
        r2 = r * r
        for y in range(int(cy - r), int(cy + r + 1)):
            for x in range(int(cx - r), int(cx + r + 1)):
                if (x - cx)**2 + (y - cy)**2 <= r2:
                    self.set(x, y, col)

    def ring(self, cx, cy, r_in, r_out, col):
        r_in2 = r_in * r_in
        r_out2 = r_out * r_out
        for y in range(int(cy - r_out), int(cy + r_out + 1)):
            for x in range(int(cx - r_out), int(cx + r_out + 1)):
                d2 = (x - cx)**2 + (y - cy)**2
                if r_in2 <= d2 <= r_out2:
                    self.set(x, y, col)

    def blit(self, src, dst_x, dst_y):
        for sy in range(src.h):
            dy = dst_y + sy
            if 0 <= dy < self.h:
                for sx in range(src.w):
                    dx = dst_x + sx
                    if 0 <= dx < self.w:
                        s_idx = (sy * src.w + sx) * 4
                        sa = src.data[s_idx + 3]
                        if sa > 0:
                            d_idx = (dy * self.w + dx) * 4
                            self.data[d_idx:d_idx+4] = src.data[s_idx:s_idx+4]

def draw_fire_orb(c, ox, oy, radius=2, intensity=1.0):
    """Kreslí plamennou kouli na špičce hole nebo ve vzduchu."""
    c.set(ox, oy, F_CORE)
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        c.set(ox + dx, oy + dy, F_YELLOW)
    if radius >= 2:
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
            c.set(ox + dx, oy + dy, F_ORANGE)
    if radius >= 3:
        for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -1), (2, -1), (-2, 1), (2, 1)]:
            c.set(ox + dx, oy + dy, F_DARK)

def draw_mage_base(c, ax, ay, d, step=0, staff_mode="normal"):
    """
    Kreslí tělo mága tak, aby chodidla byla přesně na (ax, ay).
    d: 'down', 'left', 'right', 'up'
    step: 0=stojí, 1=krok A, 2=stojí, 3=krok B
    staff_mode: 'normal', 'raised', 'thrust', 'down_smash'
    """
    bob = 1 if (step in (1, 3)) else 0

    # 1) Boty / nohy
    if d == "down":
        if step == 1:
            c.fill_rect(ax - 4, ay - 1, 3, 2, P_BOOT)
            c.fill_rect(ax + 1, ay, 3, 1, P_BOOT)
        elif step == 3:
            c.fill_rect(ax - 4, ay, 3, 1, P_BOOT)
            c.fill_rect(ax + 1, ay - 1, 3, 2, P_BOOT)
        else:
            c.fill_rect(ax - 4, ay, 3, 1, P_BOOT)
            c.fill_rect(ax + 1, ay, 3, 1, P_BOOT)
    elif d == "up":
        c.fill_rect(ax - 3, ay, 2, 1, P_BOOT)
        c.fill_rect(ax + 1, ay, 2, 1, P_BOOT)
    elif d == "left":
        c.fill_rect(ax - 3 if step == 1 else ax - 1, ay, 3, 1, P_BOOT)
    elif d == "right":
        c.fill_rect(ax + (1 if step == 1 else -1), ay, 3, 1, P_BOOT)

    # 2) Roucho (tělo)
    robe_top = ay - 13 + bob
    robe_bot = ay - 1
    # Zvonové roucho
    for y in range(robe_top, robe_bot + 1):
        progress = (y - robe_top) / (robe_bot - robe_top)
        w = int(6 + progress * 5)
        c.fill_rect(ax - w // 2, y, w, 1, P_HAT_MAIN)
        c.set(ax - w // 2, y, P_HAT_DARK)
        c.set(ax + w // 2 - (1 if w % 2 == 0 else 0), y, P_HAT_DARK)

    # Zlatý lem roucha dole
    c.fill_rect(ax - 5, robe_bot, 10, 1, P_GOLD_DARK)
    c.fill_rect(ax - 4, robe_bot, 8, 1, P_GOLD)

    # Pásek
    belt_y = ay - 8 + bob
    c.fill_rect(ax - 3, belt_y, 6, 1, P_GOLD_DARK)
    c.set(ax, belt_y, P_GOLD)

    # 3) Hlava / obličej / vousy podle směru
    head_y = ay - 15 + bob
    if d == "down":
        # Obličej
        c.fill_rect(ax - 3, head_y, 6, 3, P_SKIN)
        # Oči
        c.set(ax - 2, head_y + 1, P_EYE)
        c.set(ax + 1, head_y + 1, P_EYE)
        # Bílé vousy
        c.fill_rect(ax - 3, head_y + 3, 6, 2, P_BEARD)
        c.fill_rect(ax - 2, head_y + 5, 4, 2, P_BEARD)
        c.set(ax - 1, head_y + 7, P_BEARD)
        c.set(ax, head_y + 7, P_BEARD)
        c.set(ax - 3, head_y + 4, P_BEARD_SHADOW)
        c.set(ax + 2, head_y + 4, P_BEARD_SHADOW)
    elif d == "up":
        # Zadní část vlasů/kápie
        c.fill_rect(ax - 3, head_y, 6, 5, P_HAT_DARK)
        c.fill_rect(ax - 2, head_y + 1, 4, 3, P_HAT_MAIN)
    elif d == "left":
        c.fill_rect(ax - 3, head_y, 5, 3, P_SKIN)
        c.set(ax - 2, head_y + 1, P_EYE)
        # Vousy dopředu
        c.fill_rect(ax - 4, head_y + 3, 5, 3, P_BEARD)
        c.fill_rect(ax - 3, head_y + 6, 3, 1, P_BEARD)
    elif d == "right":
        c.fill_rect(ax - 2, head_y, 5, 3, P_SKIN)
        c.set(ax + 1, head_y + 1, P_EYE)
        # Vousy dopředu
        c.fill_rect(ax - 1, head_y + 3, 5, 3, P_BEARD)
        c.fill_rect(ax, head_y + 6, 3, 1, P_BEARD)

    # 4) Čarodějnický klobouk (špičatý s krempou)
    brim_y = ay - 16 + bob
    c.fill_rect(ax - 6, brim_y, 12, 2, P_HAT_DARK)
    c.fill_rect(ax - 5, brim_y, 10, 1, P_HAT_MAIN)
    # Zlatá stuha na klobouku
    c.fill_rect(ax - 4, brim_y - 1, 8, 1, P_GOLD)
    # Kužel klobouku
    c.fill_rect(ax - 3, brim_y - 3, 6, 2, P_HAT_MAIN)
    c.fill_rect(ax - 2, brim_y - 5, 4, 2, P_HAT_MAIN)
    c.fill_rect(ax - 1, brim_y - 7, 3, 2, P_HAT_MAIN)
    # Ohnutá špička klobouku
    tip_dx = -1 if d == "left" else (1 if d == "right" else 1)
    c.fill_rect(ax + tip_dx, brim_y - 9, 2, 2, P_HAT_LIGHT)
    c.set(ax + tip_dx * 2, brim_y - 9, P_GOLD) # zlatá hvězdička/bambulka na špičce

    # 5) Magická hůl s plamennou koulí
    staff_y = ay + bob
    if staff_mode == "normal":
        if d == "down":
            sx = ax + 5
            c.fill_rect(sx, staff_y - 14, 1, 14, P_STAFF)
            c.set(sx, staff_y - 15, P_GOLD)
            draw_fire_orb(c, sx, staff_y - 16, radius=2)
        elif d == "up":
            sx = ax - 5
            c.fill_rect(sx, staff_y - 14, 1, 14, P_STAFF)
            c.set(sx, staff_y - 15, P_GOLD)
            draw_fire_orb(c, sx, staff_y - 16, radius=2)
        elif d == "left":
            sx = ax - 5
            c.fill_rect(sx, staff_y - 14, 1, 14, P_STAFF)
            c.set(sx, staff_y - 15, P_GOLD)
            draw_fire_orb(c, sx, staff_y - 16, radius=2)
        elif d == "right":
            sx = ax + 5
            c.fill_rect(sx, staff_y - 14, 1, 14, P_STAFF)
            c.set(sx, staff_y - 15, P_GOLD)
            draw_fire_orb(c, sx, staff_y - 16, radius=2)

    elif staff_mode == "raised":
        # Hůl zvednutá vysoko vzhůru (příprava kouzla)
        sx = ax + (2 if d in ("down", "right") else -2)
        c.fill_rect(sx, staff_y - 20, 1, 18, P_STAFF)
        c.set(sx, staff_y - 21, P_GOLD)
        draw_fire_orb(c, sx, staff_y - 23, radius=3)

    elif staff_mode == "thrust":
        # Hůl napřažená dopředu ve směru pohledu
        if d == "down":
            c.fill_rect(ax + 2, staff_y - 8, 1, 14, P_STAFF)
            draw_fire_orb(c, ax + 2, staff_y + 7, radius=3)
        elif d == "up":
            c.fill_rect(ax - 2, staff_y - 22, 1, 14, P_STAFF)
            draw_fire_orb(c, ax - 2, staff_y - 24, radius=3)
        elif d == "left":
            c.fill_rect(ax - 14, staff_y - 11, 12, 1, P_STAFF)
            draw_fire_orb(c, ax - 16, staff_y - 11, radius=3)
        elif d == "right":
            c.fill_rect(ax + 3, staff_y - 11, 12, 1, P_STAFF)
            draw_fire_orb(c, ax + 16, staff_y - 11, radius=3)

    elif staff_mode == "down_smash":
        # Hůl v zemi při 360° pulzu
        sx = ax + (3 if d in ("down", "right") else -3)
        c.fill_rect(sx, staff_y - 12, 1, 13, P_STAFF)
        c.set(sx, staff_y - 13, P_GOLD)
        draw_fire_orb(c, sx, staff_y - 14, radius=2)

# =========================================================================
# 1) WALK SHEET (4 směry, 4 snímky na směr: idle, krok A, idle, krok B)
# Cell: 32 × 32, Anchor: (16, 28)
# =========================================================================
def build_walk_sheet():
    cols = 4
    rows = 4
    cell_w, cell_h = 32, 32
    sheet = Canvas(cols * cell_w, rows * cell_h)

    for row_idx, d in enumerate(DIRS):
        for col_idx in range(cols):
            cell = Canvas(cell_w, cell_h)
            ax, ay = 16, 28
            draw_mage_base(cell, ax, ay, d, step=col_idx, staff_mode="normal")
            sheet.blit(cell, col_idx * cell_w, row_idx * cell_h)

    return sheet, cell_w, cell_h, 16, 28, cols, rows

# =========================================================================
# 2) FIRE PULSE SHEET (Plamenný pulz 360°)
# 3 snímky: 0=nápřah (raised), 1=výboj 360° rázové vlny (down_smash + fire ring), 2=doznění
# Cell: 48 × 48, Anchor: (24, 36)
# =========================================================================
def build_fire_pulse_sheet():
    cols = 3
    rows = 4
    cell_w, cell_h = 48, 48
    sheet = Canvas(cols * cell_w, rows * cell_h)

    for row_idx, d in enumerate(DIRS):
        ax, ay = 24, 36
        # Snímek 0: nápřah hůlkou nahoru
        c0 = Canvas(cell_w, cell_h)
        draw_mage_base(c0, ax, ay, d, step=0, staff_mode="raised")
        # Drobné jiskry kolem
        c0.set(ax - 6, ay - 20, F_YELLOW)
        c0.set(ax + 7, ay - 18, F_ORANGE)
        sheet.blit(c0, 0 * cell_w, row_idx * cell_h)

        # Snímek 1: Zásahový snímek – plamenný kruh 360° a rázová vlna
        c1 = Canvas(cell_w, cell_h)
        draw_mage_base(c1, ax, ay, d, step=0, staff_mode="down_smash")
        # Ohnivý kruh kolem chodidel
        c1.ring(ax, ay - 4, 12, 14, F_DARK)
        c1.ring(ax, ay - 4, 10, 11, F_ORANGE)
        c1.ring(ax, ay - 4, 8, 9, F_YELLOW)
        # Plamenné šlehy do 8 směrů
        for r in range(14, 21):
            c1.set(ax + r, ay - 4, F_ORANGE)
            c1.set(ax - r, ay - 4, F_ORANGE)
            c1.set(ax, ay - 4 + r // 2, F_ORANGE)
            c1.set(ax, ay - 4 - r // 2, F_ORANGE)
            c1.set(ax + int(r * 0.7), ay - 4 + int(r * 0.4), F_YELLOW)
            c1.set(ax - int(r * 0.7), ay - 4 + int(r * 0.4), F_YELLOW)
            c1.set(ax + int(r * 0.7), ay - 4 - int(r * 0.4), F_YELLOW)
            c1.set(ax - int(r * 0.7), ay - 4 - int(r * 0.4), F_YELLOW)
        sheet.blit(c1, 1 * cell_w, row_idx * cell_h)

        # Snímek 2: Doznění a stoupající jiskry
        c2 = Canvas(cell_w, cell_h)
        draw_mage_base(c2, ax, ay, d, step=0, staff_mode="normal")
        c2.ring(ax, ay - 4, 14, 15, (215, 38, 10, 140))
        # Jiskry
        c2.set(ax - 8, ay - 12, F_YELLOW)
        c2.set(ax + 9, ay - 10, F_ORANGE)
        c2.set(ax - 4, ay - 22, F_YELLOW)
        c2.set(ax + 5, ay - 24, F_ORANGE)
        sheet.blit(c2, 2 * cell_w, row_idx * cell_h)

    return sheet, cell_w, cell_h, 24, 36, cols, rows

# =========================================================================
# 3) FIREBALL SHEET (Vržení ohnivé koule Q)
# 3 snímky: 0=soustředění koule, 1=vrhnutí a výtrysk koule, 2=doznění výstřelu
# Cell: 48 × 48, Anchor: (24, 36)
# =========================================================================
def build_fireball_sheet():
    cols = 3
    rows = 4
    cell_w, cell_h = 48, 48
    sheet = Canvas(cols * cell_w, rows * cell_h)

    for row_idx, d in enumerate(DIRS):
        ax, ay = 24, 36
        # Snímek 0: Soustředění koule
        c0 = Canvas(cell_w, cell_h)
        draw_mage_base(c0, ax, ay, d, step=0, staff_mode="raised")
        # Velká rotující ohnivá koule u hůlky
        sx = ax + (2 if d in ("down", "right") else -2)
        draw_fire_orb(c0, sx, ay - 24, radius=4)
        sheet.blit(c0, 0 * cell_w, row_idx * cell_h)

        # Snímek 1: Vrhnutí (thrust) a vypuštění ohnivé koule
        c1 = Canvas(cell_w, cell_h)
        draw_mage_base(c1, ax, ay, d, step=0, staff_mode="thrust")
        # Výstřel a záblesk před mágem
        if d == "down":
            fx, fy = ax + 2, ay + 8 # níž by koule přetekla přes okraj buňky
        elif d == "up":
            fx, fy = ax - 2, ay - 26
        elif d == "left":
            fx, fy = ax - 18, ay - 11
        else: # right
            fx, fy = ax + 18, ay - 11
        draw_fire_orb(c1, fx, fy, radius=4)
        sheet.blit(c1, 1 * cell_w, row_idx * cell_h)

        # Snímek 2: Návrat a dým / jiskry po výstřelu
        c2 = Canvas(cell_w, cell_h)
        draw_mage_base(c2, ax, ay, d, step=0, staff_mode="normal")
        if d == "down":
            c2.set(ax + 2, ay + 6, F_ORANGE)
            c2.set(ax + 3, ay + 10, F_SMOKE)
        elif d == "up":
            c2.set(ax - 2, ay - 20, F_ORANGE)
            c2.set(ax - 1, ay - 23, F_SMOKE)
        elif d == "left":
            c2.set(ax - 10, ay - 11, F_ORANGE)
            c2.set(ax - 14, ay - 10, F_SMOKE)
        else:
            c2.set(ax + 10, ay - 11, F_ORANGE)
            c2.set(ax + 14, ay - 10, F_SMOKE)
        sheet.blit(c2, 2 * cell_w, row_idx * cell_h)

    return sheet, cell_w, cell_h, 24, 36, cols, rows

def main():
    print("Generuji spritové listy pro třídu Mage...")

    walk_sheet, w_cw, w_ch, w_ax, w_ay, w_cols, w_rows = build_walk_sheet()
    fp_sheet, fp_cw, fp_ch, fp_ax, fp_ay, fp_cols, fp_rows = build_fire_pulse_sheet()
    fb_sheet, fb_cw, fb_ch, fb_ax, fb_ay, fb_cols, fb_rows = build_fireball_sheet()

    # Ulož do public/assets/mage/
    write_png(os.path.join(OUT, "walk.png"), walk_sheet.w, walk_sheet.h, walk_sheet.data)
    write_png(os.path.join(OUT, "fire_pulse.png"), fp_sheet.w, fp_sheet.h, fp_sheet.data)
    write_png(os.path.join(OUT, "fireball.png"), fb_sheet.w, fb_sheet.h, fb_sheet.data)

    # Ulož i kopie do assets-src/mage/ pro zachování zdrojů
    write_png(os.path.join(SRC, "walk.png"), walk_sheet.w, walk_sheet.h, walk_sheet.data)
    write_png(os.path.join(SRC, "fire_pulse.png"), fp_sheet.w, fp_sheet.h, fp_sheet.data)
    write_png(os.path.join(SRC, "fireball.png"), fb_sheet.w, fb_sheet.h, fb_sheet.data)

    # Vytvoř atlas.json
    atlas = {
        "sheets": {
            "walk": {
                "file": "walk.png",
                "cols": w_cols,
                "rows": w_rows,
                "cellW": w_cw,
                "cellH": w_ch,
                "anchorX": w_ax,
                "anchorY": w_ay,
                "scale": 1.0,
            },
            "fire_pulse": {
                "file": "fire_pulse.png",
                "cols": fp_cols,
                "rows": fp_rows,
                "cellW": fp_cw,
                "cellH": fp_ch,
                "anchorX": fp_ax,
                "anchorY": fp_ay,
                "scale": 1.0,
            },
            "fireball": {
                "file": "fireball.png",
                "cols": fb_cols,
                "rows": fb_rows,
                "cellW": fb_cw,
                "cellH": fb_ch,
                "anchorX": fb_ax,
                "anchorY": fb_ay,
                "scale": 1.0,
            }
        }
    }

    atlas_path = os.path.join(OUT, "atlas.json")
    with open(atlas_path, "w", encoding="utf-8") as f:
        json.dump(atlas, f, indent=2)

    print(f"Hotovo! Atlas a PNG vygenerovány do:\n  {OUT}\na zazálohovány do:\n  {SRC}")

if __name__ == "__main__":
    main()
