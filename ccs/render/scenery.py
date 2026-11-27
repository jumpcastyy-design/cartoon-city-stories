"""Cenários de Valmira: kit de elementos vetoriais desenhados a partir de layouts (dados).

Mundo: largura útil 1080 (x de -320 a 1400 para permitir panorâmicas), altura 1920.
Chão (pés dos personagens) em FLOOR_Y.
"""
import math

import cairo

from .gfx import (TAU, ellipse, fill_stroke, hexrgb, mix, outline_of, plain_text, radial_glow, rgba, rng, rrect,
                  shade, smooth_poly, soft_shadow, toon, vgrad)

FLOOR_Y = 1640
X0, X1 = -320, 1400
LW = 6

SKIES = {
    "day":    [(0, "#4fa3e8"), (0.55, "#8fd0f7"), (1, "#e2f6ff")],
    "dawn":   [(0, "#5b6fb5"), (0.45, "#c99bc0"), (0.8, "#f7b78a"), (1, "#ffe2b8")],
    "sunset": [(0, "#2f3a86"), (0.45, "#b8588a"), (0.78, "#ff8c5a"), (1, "#ffc477")],
    "night":  [(0, "#070d26"), (0.6, "#16224d"), (1, "#2c3d70")],
}
# luz ambiente aplicada a tudo (cor, intensidade do multiply)
AMBIENT = {"day": ("#ffffff", 0.0), "dawn": ("#ffc9a8", 0.18), "sunset": ("#ff9a6b", 0.22),
           "night": ("#3a4f9a", 0.48)}


def lit(time):
    return time in ("night", "dawn")


class Painter:
    def __init__(self, ctx, layout, time="day", seed=7):
        self.ctx = ctx
        self.L = layout or {}
        self.time = time or self.L.get("time", "day")
        self.seed = seed

    # ---------------------------------------------------------------- API
    def paint(self, layer="all"):
        els = self.L.get("elements", [])
        if layer in ("all", "far"):
            self.sky()
            for e in els:
                if e["type"] in FAR_TYPES:
                    self.dispatch(e)
        if layer in ("all", "mid"):
            if self.L.get("ground") != "interior":
                self.ground()
            for e in els:
                if e["type"] not in FAR_TYPES:
                    self.dispatch(e)
            if self.L.get("ground") == "interior":
                self.interior_floor()

    def dispatch(self, e):
        fn = getattr(self, "el_" + e["type"], None)
        if fn:
            self.ctx.save()
            fn(e)
            self.ctx.restore()

    # ---------------------------------------------------------------- céu
    def sky(self):
        ctx = self.ctx
        if self.L.get("ground") == "interior":
            vgrad(ctx, X0, 0, X1 - X0, 1920, [(0, "#2b2b2b"), (1, "#2b2b2b")])
            return
        vgrad(ctx, X0, 0, X1 - X0, FLOOR_Y, SKIES.get(self.time, SKIES["day"]))
        r = rng(self.seed)
        if self.time == "night":
            for _ in range(140):
                x, y = r.uniform(X0, X1), r.uniform(0, 1000)
                a = r.uniform(0.3, 1)
                rgba(ctx, "#ffffff", a)
                ctx.arc(x, y, r.uniform(1.2, 3.2), 0, TAU)
                ctx.fill()
            radial_glow(ctx, 820, 300, 260, "#c8d8ff", 0.35)
            rgba(ctx, "#f4f1de")
            ctx.arc(820, 300, 70, 0, TAU)
            ctx.fill()
            rgba(ctx, "#d9d4bd")
            for cx, cy, cr in ((800, 285, 14), (845, 320, 10), (835, 270, 7)):
                ctx.arc(cx, cy, cr, 0, TAU)
                ctx.fill()
        elif self.time in ("sunset", "dawn"):
            sy = 980 if self.time == "sunset" else 1020
            radial_glow(ctx, 300, sy, 700, "#ffd27a", 0.7)
            rgba(ctx, "#fff0c2")
            ctx.arc(300, sy, 110, 0, TAU)
            ctx.fill()
        else:
            radial_glow(ctx, 900, 180, 420, "#fffbe0", 0.55)
            rgba(ctx, "#fff7d1")
            ctx.arc(900, 180, 80, 0, TAU)
            ctx.fill()

    def el_skyline(self, e):
        ctx = self.ctx
        r = rng(e.get("seed", 3))
        base = e.get("y", 1250)
        far = mix(SKIES[self.time][-1][1], "#5a6a9a" if self.time != "night" else "#0b1230", 0.45)
        x = X0
        while x < X1:
            w = r.uniform(70, 160)
            h = r.uniform(150, 420)
            rgba(ctx, far)
            ctx.rectangle(x, base - h, w - 6, h + 400)
            ctx.fill()
            if r.random() < 0.3:
                ctx.rectangle(x + w * 0.4, base - h - 50, 8, 50)
                ctx.fill()
            if lit(self.time):
                for wy in range(int(base - h + 20), int(base), 34):
                    for wx in range(int(x + 12), int(x + w - 18), 26):
                        if r.random() < 0.28:
                            rgba(ctx, "#ffd98a", 0.75)
                            ctx.rectangle(wx, wy, 10, 14)
                            ctx.fill()
            x += w
        rgba(ctx, far, 0.0)

    def el_hills(self, e):
        ctx = self.ctx
        col = e.get("color", "#7dbb6a")
        if self.time == "night":
            col = mix(col, "#14203f", 0.65)
        base = e.get("y", 1300)
        for k, (amp, off, c) in enumerate(((90, 0, shade(col, -0.15)), (60, 1.7, col))):
            ctx.move_to(X0, base + 600)
            for x in range(X0, X1 + 40, 40):
                ctx.line_to(x, base - k * 40 + math.sin(x / 230 + off) * amp + math.sin(x / 97 + off) * 20)
            ctx.line_to(X1, base + 600)
            ctx.close_path()
            rgba(ctx, c)
            ctx.fill()

    def el_clouds_static(self, e):
        r = rng(e.get("seed", 5))
        for _ in range(e.get("n", 4)):
            draw_cloud(self.ctx, r.uniform(X0, X1), r.uniform(150, 700), r.uniform(0.7, 1.4), self.time)

    # ---------------------------------------------------------------- chão
    def ground(self):
        ctx = self.ctx
        g = self.L.get("ground", "street")
        night = self.time == "night"
        dk = (lambda c: mix(c, "#1a2346", 0.45)) if night else (lambda c: hexrgb(c))
        if g == "street":
            vgrad(ctx, X0, FLOOR_Y - 90, X1 - X0, 260, [(0, dk("#d8cfc4")), (1, dk("#c4b8aa"))])
            rgba(ctx, dk("#b3a597"))
            ctx.set_line_width(3)
            for x in range(X0, X1, 120):
                ctx.move_to(x, FLOOR_Y - 90)
                ctx.line_to(x - 40, FLOOR_Y + 170)
                ctx.stroke()
            ctx.move_to(X0, FLOOR_Y + 40)
            ctx.line_to(X1, FLOOR_Y + 40)
            ctx.stroke()
            vgrad(ctx, X0, FLOOR_Y + 170, X1 - X0, 26, [(0, dk("#9a8f86")), (1, dk("#7d736b"))])
            vgrad(ctx, X0, FLOOR_Y + 196, X1 - X0, 400, [(0, dk("#4b4f5c")), (1, dk("#3a3d48"))])
            rgba(ctx, dk("#f2f2f2"), 0.9)
            for x in range(X0, X1, 200):
                ctx.rectangle(x, FLOOR_Y + 255, 110, 12)
                ctx.fill()
        elif g == "plaza":
            vgrad(ctx, X0, FLOOR_Y - 100, X1 - X0, 500, [(0, dk("#d9c7a7")), (1, dk("#bfa983"))])
            rgba(ctx, dk("#a8916b"), 0.7)
            ctx.set_line_width(3)
            for row, y in enumerate(range(FLOOR_Y - 100, 1920, 46)):
                ctx.move_to(X0, y)
                ctx.line_to(X1, y)
                ctx.stroke()
                for x in range(X0 + (row % 2) * 40, X1, 80):
                    ctx.move_to(x, y)
                    ctx.line_to(x, y + 46)
                    ctx.stroke()
        elif g == "park":
            vgrad(ctx, X0, FLOOR_Y - 130, X1 - X0, 500, [(0, dk("#86c66b")), (1, dk("#5ea24c"))])
            def path():
                ctx.move_to(X0, FLOOR_Y + 10)
                ctx.curve_to(300, FLOOR_Y - 40, 700, FLOOR_Y - 20, X1, FLOOR_Y + 20)
                ctx.line_to(X1, FLOOR_Y + 190)
                ctx.curve_to(700, FLOOR_Y + 160, 300, FLOOR_Y + 170, X0, FLOOR_Y + 200)
                ctx.close_path()
            path()
            rgba(ctx, dk("#e3cfa4"))
            ctx.fill()
            r = rng(11)
            rgba(ctx, dk("#4e8f3e"))
            for _ in range(160):
                x, y = r.uniform(X0, X1), r.uniform(FLOOR_Y - 120, 1920)
                if FLOOR_Y - 20 < y < FLOOR_Y + 200:
                    continue
                ctx.move_to(x, y)
                ctx.line_to(x - 4, y - 16)
                ctx.move_to(x + 5, y)
                ctx.line_to(x + 8, y - 13)
                ctx.set_line_width(3)
                ctx.stroke()
        elif g == "road":
            vgrad(ctx, X0, FLOOR_Y - 120, X1 - X0, 120, [(0, dk("#a7c77f")), (1, dk("#8db16a"))])
            vgrad(ctx, X0, FLOOR_Y, X1 - X0, 400, [(0, dk("#56596a")), (1, dk("#3c3f4b"))])
            rgba(ctx, dk("#f7d774"))
            for x in range(X0, X1, 180):
                ctx.rectangle(x, FLOOR_Y + 120, 100, 14)
                ctx.fill()
        elif g == "dirt":
            vgrad(ctx, X0, FLOOR_Y - 120, X1 - X0, 500, [(0, dk("#8a6e52")), (1, dk("#6b523c"))])

    def interior_floor(self):
        pass

    # ---------------------------------------------------------------- interiores
    def el_wall(self, e):
        ctx = self.ctx
        col = e.get("color", "#e9d8b8")
        if self.time == "night":
            col = mix(col, "#2a3050", 0.35)
        top = e.get("top", 0)
        vgrad(ctx, X0, top, X1 - X0, FLOOR_Y - 120 - top, [(0, shade(col, -0.08)), (1, col)])
        pat = e.get("pattern")
        if pat == "stripes":
            rgba(ctx, shade(col, -0.06))
            for x in range(X0, X1, 70):
                ctx.rectangle(x, top, 30, FLOOR_Y - 120 - top)
                ctx.fill()
        elif pat == "dots":
            rgba(ctx, shade(col, -0.08))
            for y in range(top + 30, FLOOR_Y - 140, 70):
                for x in range(X0 + (y // 70 % 2) * 35, X1, 70):
                    ctx.arc(x, y, 7, 0, TAU)
                    ctx.fill()
        elif pat == "bricks":
            rgba(ctx, shade(col, -0.12))
            ctx.set_line_width(3)
            for row, y in enumerate(range(top, FLOOR_Y - 120, 50)):
                ctx.move_to(X0, y)
                ctx.line_to(X1, y)
                ctx.stroke()
                for x in range(X0 + (row % 2) * 60, X1, 120):
                    ctx.move_to(x, y)
                    ctx.line_to(x, y + 50)
                    ctx.stroke()
        if e.get("stains"):
            r = rng(4)
            for _ in range(6):
                rgba(ctx, shade(col, -0.25), 0.18)
                ellipse(ctx, r.uniform(X0, X1), r.uniform(200, 1300), r.uniform(40, 120), r.uniform(30, 90))
                ctx.fill()
        # rodapé
        rgba(ctx, shade(col, -0.35))
        ctx.rectangle(X0, FLOOR_Y - 150, X1 - X0, 30)
        ctx.fill()
        fcol = e.get("floor", "#b07d4f")
        if self.time == "night":
            fcol = mix(fcol, "#1d2340", 0.4)
        vgrad(ctx, X0, FLOOR_Y - 120, X1 - X0, 1920 - FLOOR_Y + 120, [(0, shade(fcol, -0.1)), (1, shade(fcol, 0.08))])
        kind = e.get("floor_kind", "wood")
        rgba(ctx, shade(fcol, -0.22))
        ctx.set_line_width(3)
        if kind == "wood":
            for y in range(FLOOR_Y - 120, 1920, 60):
                ctx.move_to(X0, y)
                ctx.line_to(X1, y)
                ctx.stroke()
            for row, y in enumerate(range(FLOOR_Y - 120, 1920, 60)):
                for x in range(X0 + (row * 97) % 240, X1, 240):
                    ctx.move_to(x, y)
                    ctx.line_to(x, y + 60)
                    ctx.stroke()
        else:
            for y in range(FLOOR_Y - 120, 1920, 90):
                ctx.move_to(X0, y)
                ctx.line_to(X1, y)
                ctx.stroke()
            for x in range(X0, X1, 90):
                ctx.move_to(x, FLOOR_Y - 120)
                ctx.line_to(x + (x - 540) * 0.3, 1920)
                ctx.stroke()

    def el_window_int(self, e):
        ctx = self.ctx
        x, y, w, h = e["x"], e.get("y", 500), e.get("w", 300), e.get("h", 380)
        vgrad(ctx, x, y, w, h, SKIES.get(self.time, SKIES["day"]))
        if self.time == "night":
            rgba(ctx, "#f4f1de")
            ctx.arc(x + w * 0.7, y + h * 0.3, 26, 0, TAU)
            ctx.fill()
        rgba(ctx, "#ffffff", 0.18)
        poly(ctx, [(x + 20, y + h), (x + w * 0.45, y), (x + w * 0.6, y), (x + 60, y + h)])
        ctx.fill()
        fc = e.get("frame", "#f4efe6")
        toon(ctx, lambda: (ctx.rectangle(x - 18, y - 18, w + 36, h + 36), ctx.rectangle(x, y, w, h)), fc, LW,
             shadow=0)
        ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
        rgba(ctx, fc)
        ctx.rectangle(x + w / 2 - 8, y, 16, h)
        ctx.rectangle(x, y + h / 2 - 8, w, 16)
        ctx.fill()
        toon(ctx, lambda: rrect(ctx, x - 34, y + h + 10, w + 68, 26, 8), shade(fc, -0.1), LW, shadow=0)
        if e.get("curtains"):
            cc = e["curtains"]
            for sx in (x - 60, x + w - 10):
                toon(ctx, lambda sx=sx: smooth_poly(ctx, [(sx, y - 40), (sx + 70, y - 40), (sx + 60, y + h * 0.5),
                                                          (sx + 80, y + h + 40), (sx - 5, y + h + 40)]), cc, LW)
        if self.time == "day":
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            rgba(ctx, "#fff3c4", 0.10)
            poly(ctx, [(x, y), (x + w, y), (x + w + 260, FLOOR_Y + 200), (x + 140, FLOOR_Y + 200)])
            ctx.fill()
            ctx.restore()

    def el_door_int(self, e):
        ctx = self.ctx
        x, w, h = e["x"], e.get("w", 230), e.get("h", 520)
        y = FLOOR_Y - 120 - h
        fc = e.get("frame", "#6d4c3d")
        toon(ctx, lambda: rrect(ctx, x - 20, y - 20, w + 40, h + 20, 8), fc, LW, shadow=0)
        dc = e.get("color", "#8d5b3e")
        toon(ctx, lambda: rrect(ctx, x, y, w, h, 6), dc, LW)
        for py in (y + 40, y + h * 0.55):
            rgba(ctx, shade(dc, -0.18))
            rrect(ctx, x + 28, py, w - 56, h * 0.35, 6)
            ctx.set_line_width(5)
            ctx.stroke()
        toon(ctx, lambda: ctx.arc(x + w - 36, y + h * 0.52, 14, 0, TAU), "#e9c46a", 4, shadow=0)
        if e.get("light_under") and self.time == "night":
            rgba(ctx, "#ffe08a", 0.9)
            ctx.rectangle(x, FLOOR_Y - 128, w, 8)
            ctx.fill()

    def el_frame(self, e):
        ctx = self.ctx
        x, y, w, h = e["x"], e.get("y", 600), e.get("w", 160), e.get("h", 200)
        toon(ctx, lambda: rrect(ctx, x, y, w, h, 4), e.get("color", "#8b5e3c"), LW, shadow=0.1)
        art = e.get("art", "landscape")
        rgba(ctx, "#f3ead6")
        ctx.rectangle(x + 16, y + 16, w - 32, h - 32)
        ctx.fill()
        if art == "landscape":
            vgrad(ctx, x + 16, y + 16, w - 32, (h - 32) * 0.6, [(0, "#8ecae6"), (1, "#d7f0ff")])
            rgba(ctx, "#76b852")
            ctx.move_to(x + 16, y + h - 16)
            ctx.curve_to(x + w * 0.3, y + h * 0.45, x + w * 0.6, y + h * 0.7, x + w - 16, y + h * 0.5)
            ctx.line_to(x + w - 16, y + h - 16)
            ctx.fill()
        elif art == "family":
            vgrad(ctx, x + 16, y + 16, w - 32, h - 32, [(0, "#d9c9a8"), (1, "#b8a582")])
            for k, (px, ph) in enumerate(((0.3, 0.55), (0.55, 0.6), (0.75, 0.35))):
                rgba(ctx, "#5a4a3a", 0.85)
                ctx.arc(x + w * px, y + h * (1 - ph) + 8, w * 0.07 if k < 2 else w * 0.055, 0, TAU)
                ctx.fill()
                rrect(ctx, x + w * px - w * 0.08, y + h * (1 - ph) + 22, w * 0.16, h * ph - 40, 8)
                ctx.fill()
        if e.get("crooked"):
            pass

    def el_furniture(self, e):
        ctx = self.ctx
        kind, x = e["kind"], e["x"]
        y = FLOOR_Y - 110
        col = e.get("color", "#a0714f")
        if kind == "table":
            soft_shadow(ctx, x, y + 6, 190, 22)
            toon(ctx, lambda: rrect(ctx, x - 170, y - 200, 340, 34, 10), col, LW)
            for lx in (x - 140, x + 120):
                toon(ctx, lambda lx=lx: rrect(ctx, lx, y - 170, 22, 172, 6), shade(col, -0.1), LW, shadow=0)
        elif kind == "chair":
            toon(ctx, lambda: rrect(ctx, x - 50, y - 330, 20, 330, 6), shade(col, -0.1), LW, shadow=0)
            toon(ctx, lambda: rrect(ctx, x - 60, y - 160, 130, 26, 8), col, LW)
            toon(ctx, lambda: rrect(ctx, x + 50, y - 140, 18, 140, 6), shade(col, -0.1), LW, shadow=0)
        elif kind == "sofa":
            soft_shadow(ctx, x, y + 4, 260, 24)
            toon(ctx, lambda: rrect(ctx, x - 240, y - 300, 480, 200, 50), col, LW)
            toon(ctx, lambda: rrect(ctx, x - 260, y - 170, 520, 150, 40), shade(col, 0.08), LW)
        elif kind == "bed":
            toon(ctx, lambda: rrect(ctx, x - 260, y - 330, 40, 330, 10), "#8b5e3c", LW)
            toon(ctx, lambda: rrect(ctx, x - 240, y - 170, 500, 120, 20), "#f4f1ea", LW)
            toon(ctx, lambda: rrect(ctx, x - 100, y - 190, 360, 150, 26), col, LW)
            toon(ctx, lambda: rrect(ctx, x - 220, y - 210, 110, 70, 26), "#ffffff", LW)
        elif kind == "boxes":
            r = rng(int(x))
            for k in range(e.get("n", 3)):
                bw, bh = r.uniform(140, 200), r.uniform(110, 160)
                bx = x - 150 + k * 150 - (k // 2) * 220
                by = y - bh - (k // 2) * 140
                toon(ctx, lambda bx=bx, by=by, bw=bw, bh=bh: rrect(ctx, bx, by, bw, bh, 6), "#c89f6d", LW)
                rgba(ctx, "#a67c4e")
                ctx.rectangle(bx + bw / 2 - 14, by, 28, bh)
                ctx.fill()
        elif kind == "sheet_furniture":  # móveis tapados com lençóis (casa abandonada)
            toon(ctx, lambda: smooth_poly(ctx, [(x - 200, y), (x - 180, y - 260), (x - 60, y - 330), (x + 90, y - 320),
                                                (x + 190, y - 230), (x + 210, y)]), "#e8e4da", LW)
            rgba(ctx, "#cfc9bb")
            ctx.set_line_width(4)
            ctx.move_to(x - 60, y - 320)
            ctx.curve_to(x - 40, y - 200, x - 90, y - 90, x - 70, y)
            ctx.stroke()
        elif kind == "plant":
            toon(ctx, lambda: (ctx.move_to(x - 60, y - 140), ctx.line_to(x + 60, y - 140), ctx.line_to(x + 45, y),
                               ctx.line_to(x - 45, y), ctx.close_path()), "#d98c5f", LW)
            for k in range(7):
                a = -math.pi / 2 + (k - 3) * 0.35
                toon(ctx, lambda a=a: ellipse(ctx, x + math.cos(a) * 90, y - 150 + math.sin(a) * 120, 30, 70),
                     "#4caf50", LW * 0.8, shadow=0.1)
        elif kind == "lamp":
            toon(ctx, lambda: rrect(ctx, x - 8, y - 420, 16, 420, 4), "#555", LW * 0.6, shadow=0)
            toon(ctx, lambda: (ctx.move_to(x - 80, y - 400), ctx.line_to(x + 80, y - 400), ctx.line_to(x + 50, y - 500),
                               ctx.line_to(x - 50, y - 500), ctx.close_path()), "#f3d9a4", LW)
            if self.time in ("night", "dawn", "sunset"):
                radial_glow(ctx, x, y - 420, 380, "#ffd27a", 0.45)
        elif kind == "counter":
            w = e.get("w", 700)
            toon(ctx, lambda: rrect(ctx, x - w / 2, y - 330, w, 330, 10), col, LW)
            toon(ctx, lambda: rrect(ctx, x - w / 2 - 20, y - 350, w + 40, 40, 10), shade(col, 0.3), LW)
            if e.get("register"):
                toon(ctx, lambda: rrect(ctx, x + w / 2 - 220, y - 470, 150, 120, 12), "#636e72", LW)
                rgba(ctx, "#55efc4")
                ctx.rectangle(x + w / 2 - 200, y - 455, 110, 40)
                ctx.fill()
            if e.get("coffee_machine"):
                toon(ctx, lambda: rrect(ctx, x - w / 2 + 60, y - 560, 190, 210, 18), "#b2bec3", LW)
                toon(ctx, lambda: rrect(ctx, x - w / 2 + 90, y - 520, 130, 60, 10), "#2d3436", LW * 0.6, shadow=0)
        elif kind == "shelf":
            w = e.get("w", 420)
            hh = e.get("h", 620)
            toon(ctx, lambda: rrect(ctx, x - w / 2, y - hh, w, hh, 8), col, LW)
            r = rng(int(x) + 3)
            colors = e.get("items", ["#e74c3c", "#f1c40f", "#3498db", "#2ecc71", "#e67e22", "#9b59b6"])
            for sy in range(int(y - hh + 30), int(y - 40), int(hh / 4)):
                rgba(ctx, shade(col, -0.25))
                ctx.rectangle(x - w / 2 + 10, sy + hh / 4 - 40, w - 20, 14)
                ctx.fill()
                px = x - w / 2 + 24
                while px < x + w / 2 - 50:
                    pw, ph = r.uniform(34, 60), r.uniform(60, hh / 4 - 60)
                    c = r.choice(colors)
                    toon(ctx, lambda px=px, pw=pw, ph=ph, sy=sy, c=c: rrect(ctx, px, sy + hh / 4 - 40 - ph, pw, ph, 6),
                         c, 4, shadow=0.1)
                    px += pw + 8
        elif kind == "fridge":
            toon(ctx, lambda: rrect(ctx, x - 130, y - 700, 260, 700, 20), "#dfe6e9", LW)
            rgba(ctx, "#b2bec3")
            ctx.rectangle(x - 130, y - 440, 260, 8)
            ctx.fill()
        elif kind == "menu_board":
            toon(ctx, lambda: rrect(ctx, x - 220, e.get("y", 360), 440, 300, 14), "#2d3436", LW)
            for k, t in enumerate(e.get("lines", ["CAFÉ  2,50", "BOLO  3,00", "PÃO DE QUEIJO  4,00"])):
                plain_text(ctx, t, x, e.get("y", 360) + 80 + k * 70, 34, "#f5f6fa")
        elif kind == "checkout":
            toon(ctx, lambda: rrect(ctx, x - 250, y - 260, 500, 260, 12), "#74b9ff", LW)
            toon(ctx, lambda: rrect(ctx, x - 270, y - 290, 540, 40, 10), "#2d3436", LW)
            toon(ctx, lambda: rrect(ctx, x + 110, y - 430, 120, 140, 12), "#636e72", LW)

    def el_aisle(self, e):
        """Corredor de supermercado em perspetiva."""
        ctx = self.ctx
        vp = (540, 900)
        for side in (-1, 1):
            xo = 540 + side * 760
            for k in range(5):
                yb = 300 + k * 230
                c = ["#e74c3c", "#f39c12", "#27ae60", "#2980b9", "#8e44ad"][k]
                poly(ctx, [(xo, yb), (540 + side * 200, vp[1] - 300 + k * 120 + 40),
                           (540 + side * 200, vp[1] - 300 + k * 120 + 100), (xo, yb + 190)])
                rgba(ctx, shade(c, 0.2))
                ctx.fill()
            poly(ctx, [(xo, 200), (540 + side * 200, 560), (540 + side * 200, 1200), (xo, 1500)])
            rgba(ctx, "#ffffff", 0.0)
            ctx.fill()
            for k in range(6):
                rgba(ctx, "#dfe6e9")
                y1 = 300 + k * 230 + 190
                ctx.move_to(xo, y1)
                ctx.line_to(540 + side * 200, vp[1] - 300 + k * 120 + 100)
                ctx.set_line_width(14)
                ctx.stroke()
        for k in range(4):
            rgba(ctx, "#ffffff", 0.9)
            y = 120 + k * 90
            rrect(ctx, 540 - 220 + k * 50, y, 440 - k * 100, 20, 10)
            ctx.fill()

    # ---------------------------------------------------------------- exteriores
    def el_building(self, e):
        ctx = self.ctx
        x, w, h = e["x"], e.get("w", 360), e.get("h", 700)
        base = e.get("base", FLOOR_Y - 90)
        y = base - h
        col = e.get("color", "#e07a5f")
        night = self.time == "night"
        bc = mix(col, "#1b2550", 0.45) if night else col
        toon(ctx, lambda: ctx.rectangle(x, y, w, h), bc, LW, shadow=0.08, hilite=0.05)
        # cornija
        toon(ctx, lambda: rrect(ctx, x - 14, y - 10, w + 28, 34, 6), shade(bc, -0.2), LW, shadow=0)
        roof = e.get("roof", "flat")
        if roof == "gable":
            toon(ctx, lambda: poly(ctx, [(x - 30, y - 6), (x + w / 2, y - h * 0.22), (x + w + 30, y - 6)]),
                 e.get("roof_color", "#9c4a3a"), LW)
        elif roof == "dome":
            toon(ctx, lambda: ellipse(ctx, x + w / 2, y - 6, w * 0.3, w * 0.25, math.pi, TAU), e.get("roof_color",
                                                                                                     "#5e8c9a"), LW)
        elif roof == "sign_top" and e.get("top_sign"):
            sw = w * 0.85
            toon(ctx, lambda: rrect(ctx, x + (w - sw) / 2, y - 110, sw, 90, 14), e.get("sign_color", "#2d3436"), LW)
            plain_text(ctx, e["top_sign"], x + w / 2, y - 46, 46, e.get("sign_text_color", "#ffeaa7"))
            if lit(self.time) or self.time == "sunset":
                radial_glow(ctx, x + w / 2, y - 65, sw * 0.7, e.get("sign_text_color", "#ffeaa7"), 0.3)
        # janelas
        rows, cols = e.get("rows", 4), e.get("cols", 3)
        shop = e.get("shopfront", False)
        top_pad, bot_pad = 60, (300 if shop or e.get("door", True) else 80)
        r = rng(int(x * 7 + h))
        if rows > 0:
            ww = w / cols * 0.55
            wh = min((h - top_pad - bot_pad) / rows * 0.62, 150)
            for i in range(rows):
                for j in range(cols):
                    wx = x + w / cols * (j + 0.5) - ww / 2
                    wy = y + top_pad + (h - top_pad - bot_pad) / rows * i
                    on = lit(self.time) and r.random() < 0.55
                    self._window(wx, wy, ww, wh, on, e.get("window_color"))
        if shop:
            self._shopfront(x, w, base, e)
        elif e.get("door", True):
            dw = min(150, w * 0.35)
            dx = x + w / 2 - dw / 2 + e.get("door_offset", 0)
            toon(ctx, lambda: rrect(ctx, dx - 14, base - 270, dw + 28, 270, 10), shade(bc, -0.25), LW, shadow=0)
            toon(ctx, lambda: rrect(ctx, dx, base - 250, dw, 250, 8), e.get("door_color", "#5b3a29"), LW)
            toon(ctx, lambda: ctx.arc(dx + dw - 24, base - 120, 9, 0, TAU), "#e9c46a", 3, shadow=0)
        if e.get("sign"):
            sw = min(w * 0.9, 40 + len(e["sign"]) * 30)
            sy = base - (330 if not shop else 345)
            toon(ctx, lambda: rrect(ctx, x + w / 2 - sw / 2, sy - 70, sw, 78, 12), e.get("sign_color", "#264653"), LW)
            plain_text(ctx, e["sign"], x + w / 2, sy - 16, 42, e.get("sign_text_color", "#ffffff"))
            if lit(self.time):
                radial_glow(ctx, x + w / 2, sy - 30, sw * 0.6, e.get("sign_text_color", "#ffffff"), 0.18)
        if e.get("cross"):
            cx, cy = x + w / 2, y + 90
            rgba(ctx, "#ffffff")
            rrect(ctx, cx - 80, cy - 80, 160, 160, 20)
            ctx.fill()
            rgba(ctx, "#e63946")
            ctx.rectangle(cx - 22, cy - 60, 44, 120)
            ctx.rectangle(cx - 60, cy - 22, 120, 44)
            ctx.fill()
        if e.get("flag"):
            fx = x + w - 40
            rgba(ctx, "#555")
            ctx.rectangle(fx, y - 220, 8, 220)
            ctx.fill()
            toon(ctx, lambda: poly(ctx, [(fx + 8, y - 216), (fx + 130, y - 185), (fx + 8, y - 150)]),
                 e.get("flag_color", "#2a9d8f"), 4, shadow=0)
        if e.get("blue_light") and (self.time != "day"):
            radial_glow(ctx, x + w / 2, y - 20, 200, "#4aa3ff", 0.5)

    def _window(self, wx, wy, ww, wh, on, color=None):
        ctx = self.ctx
        frame = "#f1ece3" if self.time != "night" else "#8a8fa8"
        toon(ctx, lambda: rrect(ctx, wx - 8, wy - 8, ww + 16, wh + 16, 6), frame, LW * 0.8, shadow=0)
        if on:
            vgrad(ctx, wx, wy, ww, wh, [(0, "#ffe9a8"), (1, "#ffc861")])
        else:
            gc = color or ("#9fd3ec" if self.time == "day" else ("#2b3a6b" if self.time == "night" else "#e7a98a"))
            vgrad(ctx, wx, wy, ww, wh, [(0, shade(gc, 0.25)), (1, shade(gc, -0.1))])
            rgba(ctx, "#ffffff", 0.35)
            poly(ctx, [(wx + ww * 0.15, wy + wh), (wx + ww * 0.55, wy), (wx + ww * 0.75, wy), (wx + ww * 0.35, wy + wh)])
            ctx.fill()
        rgba(ctx, frame)
        ctx.rectangle(wx + ww / 2 - 3, wy, 6, wh)
        ctx.fill()
        if on:
            radial_glow(ctx, wx + ww / 2, wy + wh / 2, ww * 1.3, "#ffd27a", 0.22)

    def _shopfront(self, x, w, base, e):
        ctx = self.ctx
        aw = e.get("awning", "#e63946")
        gy = base - 260
        vgrad(ctx, x + 20, gy, w - 40, 250, [(0, "#bfe3f2" if self.time == "day" else "#ffe3a1"),
                                                (1, "#8cc6de" if self.time == "day" else "#ffc861")])
        rgba(ctx, "#ffffff", 0.3)
        poly(ctx, [(x + 60, base), (x + 160, gy), (x + 210, gy), (x + 110, base)])
        ctx.fill()
        toon(ctx, lambda: (ctx.rectangle(x + 10, gy - 10, w - 20, 270), ctx.rectangle(x + 20, gy, w - 40, 250)),
             "#f1ece3", LW, shadow=0)
        # toldo listrado
        ay = gy - 90
        n = max(4, int(w / 60))
        sw = (w + 40) / n
        for k in range(n):
            c = aw if k % 2 == 0 else "#fdfdfd"
            rgba(ctx, c)
            poly(ctx, [(x - 20 + k * sw, ay), (x - 20 + (k + 1) * sw, ay), (x - 20 + (k + 1) * sw + 6, ay + 70),
                       (x - 20 + k * sw + 6, ay + 70)])
            ctx.fill()
            ctx.arc(x - 20 + k * sw + sw / 2 + 6, ay + 70, sw / 2, 0, math.pi)
            ctx.fill()
        rgba(ctx, outline_of(aw))
        ctx.set_line_width(LW)
        ctx.rectangle(x - 20, ay, w + 40, 70)
        ctx.stroke()
        if lit(self.time):
            radial_glow(ctx, x + w / 2, gy + 140, w * 0.8, "#ffd27a", 0.3)

    def el_house(self, e):
        ctx = self.ctx
        x, w, h = e["x"], e.get("w", 420), e.get("h", 420)
        base = FLOOR_Y - 90
        y = base - h
        col = e.get("color", "#f4d35e")
        night = self.time == "night"
        bc = mix(col, "#1b2550", 0.45) if night else col
        if e.get("old"):
            bc = mix(bc, "#7f8c8d", 0.45)
        rc = e.get("roof_color", "#c1553b")
        if e.get("chimney"):
            toon(ctx, lambda: ctx.rectangle(x + w * 0.7, y - h * 0.45, 60, 160), shade(rc, -0.2), LW)
        toon(ctx, lambda: ctx.rectangle(x, y, w, h), bc, LW, shadow=0.1)
        toon(ctx, lambda: poly(ctx, [(x - 40, y + 10), (x + w / 2, y - h * 0.48), (x + w + 40, y + 10)]),
             mix(rc, "#1b2550", 0.4) if night else rc, LW)
        if e.get("old"):
            rgba(ctx, "#3d3d3d", 0.25)
            for k in range(5):
                ctx.move_to(x + 30 + k * 80, y + 20)
                ctx.curve_to(x + 50 + k * 80, y + 120, x + 20 + k * 80, y + 200, x + 40 + k * 80, y + 260)
                ctx.set_line_width(3)
                ctx.stroke()
            # tábuas nas janelas
        # janelas
        on = lit(self.time) and e.get("lights", not e.get("old"))
        self._window(x + 40, y + 60, 110, 120, on)
        self._window(x + w - 150, y + 60, 110, 120, on and not e.get("old"))
        if e.get("old"):
            for wx in (x + 40, x + w - 150):
                for k in (0, 1):
                    rgba(ctx, "#8b6b4a")
                    ctx.save()
                    ctx.translate(wx + 55, y + 120)
                    ctx.rotate(0.35 if k else -0.3)
                    rrect(ctx, -75, -12, 150, 24, 4)
                    ctx.fill_preserve()
                    rgba(ctx, "#4a3826")
                    ctx.set_line_width(3)
                    ctx.stroke()
                    ctx.restore()
        # porta
        dw = 120
        dx = x + w / 2 - dw / 2
        toon(ctx, lambda: rrect(ctx, dx - 10, base - 230, dw + 20, 230, 8), shade(bc, -0.25), LW, shadow=0)
        toon(ctx, lambda: rrect(ctx, dx, base - 220, dw, 220, 60 if e.get("arched") else 6),
             e.get("door_color", "#6b4226"), LW)
        toon(ctx, lambda: ctx.arc(dx + dw - 22, base - 110, 9, 0, TAU), "#e9c46a", 3, shadow=0)
        # degrau
        toon(ctx, lambda: rrect(ctx, dx - 30, base - 10, dw + 60, 26, 4), "#bdb2a5", LW * 0.8, shadow=0)
        if e.get("number") is not None:
            nx, ny = dx + dw + 40, base - 200
            toon(ctx, lambda: rrect(ctx, nx - 30, ny - 40, 60, 54, 8), "#2f3e46" if not e.get("old") else "#5a5a5a",
                 4, shadow=0)
            plain_text(ctx, str(e["number"]), nx, ny + 2, 32, "#f6f1e3")
        if e.get("porch_light") and self.time in ("night", "dawn", "sunset"):
            radial_glow(ctx, dx - 30, base - 250, 200, "#ffd27a", 0.55)
            rgba(ctx, "#fff3c4")
            ctx.arc(dx - 30, base - 250, 14, 0, TAU)
            ctx.fill()
        if e.get("garden"):
            r = rng(int(x))
            for k in range(9):
                fx = x + 10 + k * (w - 20) / 8
                toon(ctx, lambda fx=fx: ellipse(ctx, fx, base + 10, 40, 30), "#3f8f4a", LW * 0.6, shadow=0.15)
                c = r.choice(e["garden"])
                rgba(ctx, c)
                ctx.arc(fx + r.uniform(-15, 15), base - 5 + r.uniform(-10, 10), 9, 0, TAU)
                ctx.fill()
        if e.get("fence"):
            self.el_fence({"x0": x - 60, "x1": x + w + 60, "color": e.get("fence")})

    def el_fence(self, e):
        ctx = self.ctx
        col = e.get("color", "#ffffff")
        if self.time == "night":
            col = mix(col, "#1b2550", 0.45)
        y = FLOOR_Y - 60
        for x in range(int(e["x0"]), int(e["x1"]), 46):
            toon(ctx, lambda x=x: poly(ctx, [(x, y), (x, y - 130), (x + 16, y - 150), (x + 32, y - 130), (x + 32, y)]),
                 col, 4, shadow=0.08)
        rgba(ctx, col)
        ctx.rectangle(e["x0"], y - 100, e["x1"] - e["x0"], 18)
        ctx.rectangle(e["x0"], y - 45, e["x1"] - e["x0"], 18)
        ctx.fill()

    def el_tree(self, e):
        ctx = self.ctx
        x = e["x"]
        s = e.get("s", 1.0)
        base = e.get("y", FLOOR_Y - 70)
        kind = e.get("kind", "round")
        night = self.time == "night"
        trunk = "#7a5236" if not night else "#3b2c2a"
        toon(ctx, lambda: (ctx.move_to(x - 28 * s, base), ctx.curve_to(x - 20 * s, base - 200 * s, x - 30 * s,
                                                                         base - 300 * s, x - 14 * s, base - 380 * s),
                           ctx.line_to(x + 14 * s, base - 380 * s),
                           ctx.curve_to(x + 24 * s, base - 300 * s, x + 20 * s, base - 200 * s, x + 30 * s, base),
                           ctx.close_path()), trunk, LW)
        if kind == "pine":
            g = "#2f7d4a" if not night else "#183a32"
            for k in range(3):
                yy = base - 260 * s - k * 150 * s
                ww = (220 - k * 50) * s
                toon(ctx, lambda yy=yy, ww=ww: poly(ctx, [(x - ww, yy), (x, yy - 260 * s), (x + ww, yy)]), g, LW)
            return
        g = {"round": "#5aa84f", "blossom": "#f4a6c1", "autumn": "#e08e45", "ipe": "#f2c14e"}.get(kind, "#5aa84f")
        if night:
            g = mix(g, "#14203f", 0.6)
        r = rng(int(x * 3))
        blobs = [(0, -430, 170), (-120, -380, 130), (120, -380, 130), (-70, -520, 120), (80, -520, 120),
                 (0, -600, 110)]
        for bx, by, br in blobs:
            toon(ctx, lambda bx=bx, by=by, br=br: ctx.arc(x + bx * s, base + by * s, br * s, 0, TAU), g, LW,
                 shadow=0.16, hilite=0.12)
        if kind in ("blossom", "ipe", "round"):
            dots = {"blossom": "#ffe0ec", "ipe": "#fff3b0", "round": shade(g, 0.25)}[kind]
            for _ in range(18):
                rgba(ctx, dots, 0.8)
                ctx.arc(x + r.uniform(-200, 200) * s, base + r.uniform(-680, -330) * s, r.uniform(6, 12) * s, 0, TAU)
                ctx.fill()

    def el_lamp(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 40
        col = "#2f3e46"
        toon(ctx, lambda: rrect(ctx, x - 12, base - 560, 24, 560, 8), col, LW, shadow=0.1)
        toon(ctx, lambda: rrect(ctx, x - 30, base - 30, 60, 34, 8), col, LW, shadow=0)
        toon(ctx, lambda: (ctx.move_to(x - 50, base - 560), ctx.line_to(x + 50, base - 560),
                           ctx.line_to(x + 30, base - 640), ctx.line_to(x - 30, base - 640), ctx.close_path()),
             "#fff3c4" if self.time != "day" else "#e8eef0", LW)
        toon(ctx, lambda: poly(ctx, [(x - 46, base - 640), (x, base - 680), (x + 46, base - 640)]), col, LW, shadow=0)
        if self.time != "day":
            radial_glow(ctx, x, base - 600, 330, "#ffd27a", 0.55)
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            g = cairo.LinearGradient(0, base - 560, 0, base + 40)
            g.add_color_stop_rgba(0, 1, 0.85, 0.5, 0.18)
            g.add_color_stop_rgba(1, 1, 0.85, 0.5, 0.0)
            ctx.set_source(g)
            poly(ctx, [(x - 40, base - 560), (x + 40, base - 560), (x + 190, base + 40), (x - 190, base + 40)])
            ctx.fill()
            ctx.restore()

    def el_bench(self, e):
        ctx = self.ctx
        x = e["x"]
        y = FLOOR_Y - 50
        col = "#a0643c"
        soft_shadow(ctx, x, y + 10, 180, 20)
        for lx in (x - 130, x + 110):
            toon(ctx, lambda lx=lx: rrect(ctx, lx, y - 140, 20, 140, 4), "#2f3e46", LW * 0.8, shadow=0)
        for k in range(2):
            toon(ctx, lambda k=k: rrect(ctx, x - 170, y - 260 + k * 50, 340, 34, 8), col, LW)
        toon(ctx, lambda: rrect(ctx, x - 180, y - 150, 360, 36, 8), col, LW)

    def el_sign(self, e):
        """Placa grande (ex.: 'Bem-vindo a Valmira')."""
        ctx = self.ctx
        x, y = e["x"], e.get("y", 1000)
        w, h = e.get("w", 520), e.get("h", 220)
        col = e.get("color", "#2a9d8f")
        for px in (x - w * 0.35, x + w * 0.35):
            toon(ctx, lambda px=px: rrect(ctx, px - 14, y, 28, FLOOR_Y - 60 - y, 6), "#6d4c3d", LW, shadow=0.1)
        toon(ctx, lambda: rrect(ctx, x - w / 2, y - h / 2, w, h, 26), col, LW * 1.2)
        rgba(ctx, shade(col, 0.35))
        rrect(ctx, x - w / 2 + 16, y - h / 2 + 16, w - 32, h - 32, 18)
        ctx.set_line_width(5)
        ctx.stroke()
        lines = e.get("text", "BEM-VINDO").split("\n")
        for k, t in enumerate(lines):
            size = e.get("size", 54) * (1 if k == 0 else 1.35)
            plain_text(ctx, t, x, y - h / 2 + 30 + (k + 1) * (h - 40) / (len(lines) + 0.4), size,
                       e.get("text_color", "#fdf6e3"))

    def el_bus_stop(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 40
        toon(ctx, lambda: rrect(ctx, x - 230, base - 470, 460, 40, 10), "#2a9d8f", LW)
        for px in (x - 210, x + 190):
            toon(ctx, lambda px=px: rrect(ctx, px, base - 440, 20, 440, 4), "#566573", LW * 0.8, shadow=0)
        rgba(ctx, "#bfe3f2", 0.45)
        ctx.rectangle(x - 190, base - 430, 380, 300)
        ctx.fill()
        toon(ctx, lambda: rrect(ctx, x - 160, base - 130, 320, 30, 6), "#a0643c", LW * 0.8, shadow=0)
        toon(ctx, lambda: rrect(ctx, x + 250, base - 520, 70, 70, 35), "#f4a261", LW)
        plain_text(ctx, "BUS", x + 285, base - 474, 22, "#ffffff")
        rgba(ctx, "#566573")
        ctx.rectangle(x + 280, base - 450, 10, 450)
        ctx.fill()

    def el_bus(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y + 260
        col = e.get("color", "#f4a261")
        toon(ctx, lambda: rrect(ctx, x - 420, base - 400, 840, 360, 40), col, LW)
        for k in range(5):
            self._window(x - 380 + k * 150, base - 360, 120, 120, lit(self.time))
        rgba(ctx, shade(col, -0.25))
        ctx.rectangle(x - 420, base - 200, 840, 30)
        ctx.fill()
        for wx in (x - 260, x + 260):
            toon(ctx, lambda wx=wx: ctx.arc(wx, base - 40, 64, 0, TAU), "#2d3436", LW)
            toon(ctx, lambda wx=wx: ctx.arc(wx, base - 40, 28, 0, TAU), "#b2bec3", LW * 0.6, shadow=0)
        from .props import _city
        plain_text(ctx, e.get("text") or _city().upper(), x, base - 120, 40, "#ffffff")

    def el_car(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y + e.get("dy", 330)
        col = e.get("color", "#e76f51")
        if self.time == "night":
            col = mix(col, "#1b2550", 0.4)
        s = e.get("s", 1.0)
        ctx.translate(x, base)
        ctx.scale(s * (e.get("dir", 1)), s)
        soft_shadow(ctx, 0, 0, 260, 26)
        toon(ctx, lambda: smooth_poly(ctx, [(-250, -40), (-240, -130), (-130, -150), (-80, -230), (110, -230),
                                            (170, -150), (250, -120), (260, -40)], k=0.25), col, LW)
        for wx0, wx1 in ((-60, 30), (50, 140)):
            rgba(ctx, "#bfe3f2")
            poly(ctx, [(wx0, -150), (wx0 + 10 if wx0 < 0 else wx0, -215), (wx1 - 10 if wx1 > 100 else wx1, -215),
                       (wx1 + 20 if wx1 > 100 else wx1, -150)])
            ctx.fill()
        for wx in (-150, 160):
            toon(ctx, lambda wx=wx: ctx.arc(wx, -30, 46, 0, TAU), "#2d3436", LW)
            toon(ctx, lambda wx=wx: ctx.arc(wx, -30, 20, 0, TAU), "#b2bec3", LW * 0.6, shadow=0)
        if self.time != "day":
            radial_glow(ctx, 255, -95, 160, "#fff3c4", 0.6)

    def el_fountain(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y + 20
        toon(ctx, lambda: ellipse(ctx, x, base - 60, 330, 80), "#b8c4c8", LW)
        toon(ctx, lambda: ellipse(ctx, x, base - 80, 290, 56), "#5fb4d9", LW * 0.6, shadow=0, hilite=0.3)
        toon(ctx, lambda: rrect(ctx, x - 40, base - 380, 80, 300, 16), "#c9d3d6", LW)
        toon(ctx, lambda: ellipse(ctx, x, base - 380, 150, 36), "#b8c4c8", LW)
        toon(ctx, lambda: ellipse(ctx, x, base - 390, 120, 22), "#5fb4d9", LW * 0.5, shadow=0, hilite=0.3)

    def el_clock_tower(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 90
        w = e.get("w", 260)
        h = e.get("h", 1150)
        col = e.get("color", "#c7a27c")
        if self.time == "night":
            col = mix(col, "#1b2550", 0.45)
        toon(ctx, lambda: ctx.rectangle(x - w / 2, base - h, w, h), col, LW, shadow=0.12)
        toon(ctx, lambda: poly(ctx, [(x - w / 2 - 30, base - h), (x, base - h - 260), (x + w / 2 + 30, base - h)]),
             "#7c3f32" if self.time != "night" else "#3a2233", LW)
        cy = base - h + 170
        toon(ctx, lambda: ctx.arc(x, cy, w * 0.36, 0, TAU), "#fdf6e3", LW * 1.2, shadow=0.05)
        rgba(ctx, "#2d3436")
        for k in range(12):
            a = k / 12 * TAU
            ctx.arc(x + math.cos(a) * w * 0.29, cy + math.sin(a) * w * 0.29, 5, 0, TAU)
            ctx.fill()
        ctx.set_line_width(9)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        hh = e.get("hour", 3.0)
        for ln, ang in ((w * 0.17, hh / 12 * TAU), (w * 0.27, (hh % 1) * TAU)):
            ctx.move_to(x, cy)
            ctx.line_to(x + math.sin(ang) * ln, cy - math.cos(ang) * ln)
            ctx.stroke()
        if self.time == "night":
            radial_glow(ctx, x, cy, w * 0.7, "#fff3c4", 0.35)
        # janelas estreitas
        for k in range(4):
            self._window(x - 30, base - h + 360 + k * 170, 60, 110, lit(self.time) and k == 1)
        dw = 120
        toon(ctx, lambda: rrect(ctx, x - dw / 2, base - 220, dw, 220, 60), "#4a3326", LW)
        if e.get("secret_door"):
            rgba(ctx, "#1a1a1a", 0.6)
            rrect(ctx, x - dw / 2 + 14, base - 200, dw - 28, 200, 50)
            ctx.fill()

    def el_bush(self, e):
        ctx = self.ctx
        x, s = e["x"], e.get("s", 1)
        col = e.get("color", "#4f9a46")
        if self.time == "night":
            col = mix(col, "#14203f", 0.6)
        y = e.get("y", FLOOR_Y - 60)
        for bx, br in ((-70, 70), (0, 95), (75, 72)):
            toon(ctx, lambda bx=bx, br=br: ctx.arc(x + bx * s, y - br * s * 0.7, br * s, 0, TAU), col, LW,
                 shadow=0.15)
        if e.get("flowers"):
            r = rng(int(x))
            for _ in range(8):
                rgba(ctx, r.choice(e["flowers"]))
                ctx.arc(x + r.uniform(-120, 120) * s, y - r.uniform(20, 140) * s, 9 * s, 0, TAU)
                ctx.fill()

    def el_mailbox(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 60
        toon(ctx, lambda: rrect(ctx, x - 8, base - 220, 16, 220, 4), "#6d4c3d", LW * 0.8, shadow=0)
        toon(ctx, lambda: rrect(ctx, x - 60, base - 300, 120, 90, 40), e.get("color", "#2a6f97"), LW)
        if e.get("flag_up"):
            rgba(ctx, "#e63946")
            ctx.rectangle(x + 56, base - 330, 10, 60)
            ctx.rectangle(x + 56, base - 330, 36, 24)
            ctx.fill()

    def el_hydrant(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 40
        toon(ctx, lambda: rrect(ctx, x - 34, base - 150, 68, 150, 18), "#e63946", LW)
        toon(ctx, lambda: rrect(ctx, x - 50, base - 120, 100, 30, 10), "#c1121f", LW * 0.8, shadow=0)
        toon(ctx, lambda: ellipse(ctx, x, base - 152, 40, 24), "#c1121f", LW * 0.8, shadow=0)

    def el_trash(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 40
        toon(ctx, lambda: (ctx.move_to(x - 60, base - 200), ctx.line_to(x + 60, base - 200), ctx.line_to(x + 50, base),
                           ctx.line_to(x - 50, base), ctx.close_path()), "#2a9d8f", LW)
        toon(ctx, lambda: rrect(ctx, x - 70, base - 220, 140, 30, 10), "#21867a", LW * 0.8, shadow=0)

    def el_swings(self, e):
        ctx = self.ctx
        x = e["x"]
        base = FLOOR_Y - 60
        rgba(ctx, "#e76f51")
        ctx.set_line_width(22)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for a, b in (((x - 260, base), (x - 200, base - 520)), ((x - 140, base), (x - 200, base - 520)),
                     ((x + 260, base), (x + 200, base - 520)), ((x + 140, base), (x + 200, base - 520)),
                     ((x - 200, base - 520), (x + 200, base - 520))):
            ctx.move_to(*a)
            ctx.line_to(*b)
            ctx.stroke()
        for sx in (x - 90, x + 70):
            rgba(ctx, "#555")
            ctx.set_line_width(4)
            ctx.move_to(sx - 40, base - 520)
            ctx.line_to(sx - 40, base - 160)
            ctx.move_to(sx + 40, base - 520)
            ctx.line_to(sx + 40, base - 160)
            ctx.stroke()
            toon(ctx, lambda sx=sx: rrect(ctx, sx - 60, base - 170, 120, 22, 6), "#f4a261", LW * 0.8, shadow=0)

    def el_pond(self, e):
        ctx = self.ctx
        x = e["x"]
        y = e.get("y", FLOOR_Y + 160)
        toon(ctx, lambda: ellipse(ctx, x, y, e.get("w", 420), 70), "#5fa8d3", LW, shadow=0.05, hilite=0.4)
        rgba(ctx, "#ffffff", 0.4)
        ellipse(ctx, x - 60, y - 15, 120, 10)
        ctx.fill()

    def el_glasshouse(self, e):
        """Estufa abandonada (local secreto)."""
        ctx = self.ctx
        x, w, h = e["x"], e.get("w", 760), e.get("h", 760)
        base = FLOOR_Y - 90
        rgba(ctx, "#a9d6c8", 0.35)
        ctx.move_to(x - w / 2, base)
        ctx.line_to(x - w / 2, base - h * 0.6)
        ctx.curve_to(x - w / 2, base - h * 1.1, x + w / 2, base - h * 1.1, x + w / 2, base - h * 0.6)
        ctx.line_to(x + w / 2, base)
        ctx.close_path()
        ctx.fill_preserve()
        rgba(ctx, "#3d5a50")
        ctx.set_line_width(LW * 1.5)
        ctx.stroke()
        for k in range(1, 6):
            xx = x - w / 2 + k * w / 6
            ctx.move_to(xx, base)
            ctx.line_to(xx, base - h * 0.62 - math.sin(k / 6 * math.pi) * h * 0.3)
            ctx.stroke()
        for yy in (base - h * 0.3, base - h * 0.6):
            ctx.move_to(x - w / 2, yy)
            ctx.line_to(x + w / 2, yy)
            ctx.stroke()
        rgba(ctx, "#1d2b26", 0.7)
        poly(ctx, [(x - 120, base - h * 0.6), (x - 40, base - h * 0.75), (x + 30, base - h * 0.55),
                   (x - 60, base - h * 0.45)])
        ctx.fill()
        r = rng(5)
        for _ in range(14):
            bx = x + r.uniform(-w / 2, w / 2)
            toon(ctx, lambda bx=bx: ctx.arc(bx, base - r.uniform(20, 300), r.uniform(40, 90), 0, TAU),
                 r.choice(["#3e7d4f", "#2f6b3f", "#5b8f3a"]), LW * 0.8, shadow=0.15)

    def el_tunnel(self, e):
        ctx = self.ctx
        vgrad(ctx, X0, 0, X1 - X0, 1920, [(0, "#2a2622"), (1, "#1a1714")])
        rgba(ctx, "#3a332c")
        ctx.set_line_width(4)
        for row, y in enumerate(range(0, 1700, 60)):
            ctx.move_to(X0, y)
            ctx.line_to(X1, y)
            ctx.stroke()
            for x in range(X0 + (row % 2) * 50, X1, 100):
                ctx.move_to(x, y)
                ctx.line_to(x, y + 60)
                ctx.stroke()
        # arco de luz ao fundo
        ctx.move_to(340, 1520)
        ctx.line_to(340, 900)
        ctx.curve_to(340, 650, 740, 650, 740, 900)
        ctx.line_to(740, 1520)
        ctx.close_path()
        rgba(ctx, "#0c0a09")
        ctx.fill()
        radial_glow(ctx, 540, 1150, 220, "#ffd27a", 0.25)
        vgrad(ctx, X0, 1520, X1 - X0, 400, [(0, "#3b342d"), (1, "#26221d")])
        for tx in (120, 960):
            rgba(ctx, "#5a4632")
            ctx.rectangle(tx - 10, 700, 20, 120)
            ctx.fill()
            radial_glow(ctx, tx, 690, 160, "#ff9f43", 0.6)
            rgba(ctx, "#ffd27a")
            ellipse(ctx, tx, 680, 16, 30)
            ctx.fill()


FAR_TYPES = {"skyline", "hills", "clouds_static"}


def poly(ctx, pts, close=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if close:
        ctx.close_path()


def draw_cloud(ctx, x, y, s, time="day"):
    col = {"day": "#ffffff", "dawn": "#ffd9c7", "sunset": "#ffc2a1", "night": "#3b4a7a"}.get(time, "#ffffff")
    a = 0.95 if time != "night" else 0.6
    for bx, by, br in ((-70, 10, 55), (0, -20, 75), (75, 5, 58), (30, 25, 50), (-30, 25, 50)):
        rgba(ctx, shade(col, -0.06), a)
        ctx.arc(x + bx * s, y + by * s + 8 * s, br * s, 0, TAU)
        ctx.fill()
    for bx, by, br in ((-70, 10, 55), (0, -20, 75), (75, 5, 58)):
        rgba(ctx, col, a)
        ctx.arc(x + bx * s, y + by * s, br * s * 0.92, 0, TAU)
        ctx.fill()
