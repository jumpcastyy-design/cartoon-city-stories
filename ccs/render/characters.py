"""Rig 2D de personagens cartoon (vetorial, consistente entre cenas).

Unidades locais: altura ~1000, pés em y=0, cima = y negativo. A escala final converte para o mundo.
"""
import math

import cairo

from .gfx import (TAU, stop, ellipse, fill_stroke, hexrgb, mix, outline_of, rgba, rrect, shade, smooth_poly,
                  soft_shadow, toon)

EXPRESSIONS = {
    #             eyes       brow_ang brow_y  smile  open   blush
    "neutral":   ("open",    0.0,     0.0,    0.15,  0.0,   0.0),
    "happy":     ("open",   -0.10,   -6,      0.9,   0.25,  0.5),
    "joy":       ("happy",  -0.12,   -10,     1.0,   0.55,  0.7),
    "sad":       ("sad",     0.35,    4,     -0.6,   0.0,   0.0),
    "surprised": ("wide",   -0.15,   -22,     0.0,   0.6,   0.0),
    "shocked":   ("wide",   -0.20,   -28,    -0.2,   0.85,  0.0),
    "worried":   ("sad",     0.40,   -8,     -0.35,  0.1,   0.0),
    "angry":     ("angry",  -0.45,    8,     -0.5,   0.15,  0.0),
    "suspicious": ("half",  -0.25,    4,     -0.1,   0.0,   0.0),
    "scared":    ("wide",    0.45,   -16,    -0.5,   0.35,  0.0),
    "thinking":  ("half",    0.15,   -6,      0.0,   0.0,   0.0),
    "smug":      ("half",   -0.15,   -2,      0.6,   0.0,   0.2),
    "tired":     ("half",    0.2,     4,     -0.1,   0.0,   0.0),
    "determined": ("open",  -0.35,    4,      0.2,   0.0,   0.0),
}

BODY = {
    #        scale  head_r  torso_w  torso_h  leg_len  arm_len  lean
    "adult": (1.00, 185,    230,     260,     280,     250,     0.0),
    "kid":   (0.70, 182,    205,     200,     200,     200,     0.0),
    "elder": (0.90, 182,    235,     250,     250,     240,     0.06),
    "large": (1.04, 190,    300,     280,     270,     260,     0.0),
}


def default_pose():
    return {
        "turn": 0.0, "tilt": 0.0, "head_dy": 0.0, "lean": 0.0, "squash": 1.0, "dy": 0.0,
        "arm_l": (0.12, 0.15), "arm_r": (0.12, 0.15), "leg_l": 0.0, "leg_r": 0.0,
        "expression": "neutral", "blink": 0.0, "look": (0.0, 0.0), "mouth_open": None,
        "hold": None, "sweat": False, "tear": False, "flip": False,
    }


class Rig:
    def __init__(self, appearance):
        a = appearance or {}
        self.a = a
        self.body = a.get("body", "adult")
        (self.bscale, self.head_r, self.torso_w, self.torso_h, self.leg_len, self.arm_len,
         self.base_lean) = BODY.get(self.body, BODY["adult"])
        self.bscale *= a.get("height", 1.0)
        self.width = a.get("width", 1.0)
        self.skin = a.get("skin", "#e8b48a")
        self.hair = a.get("hair_color", "#3a2618")
        self.hair_style = a.get("hair_style", "short")
        self.eye = a.get("eye_color", "#5a3a1a")
        top = a.get("top", {})
        self.top_style = top.get("style", "tshirt")
        self.top = top.get("color", "#4a90d9")
        self.accent = top.get("accent", shade(self.top, -0.25))
        bot = a.get("bottom", {})
        self.bottom_style = bot.get("style", "pants")
        self.bottom = bot.get("color", "#2b3a55")
        self.shoes = a.get("shoes", "#2a2a2a")
        self.extras = set(a.get("extras", []))
        self.lw = 9.0

        # geometria
        self.hip_y = -(self.leg_len + 30)
        self.sh_y = self.hip_y - self.torso_h
        self.head_cy = self.sh_y - 30 - self.head_r * 0.92

    @property
    def total_height(self):
        return -(self.head_cy - self.head_r) * self.bscale

    # ------------------------------------------------------------------
    def draw(self, ctx, x, y, height, pose, light_dir=-1):
        """Desenha o personagem com os pés em (x, y) e altura aproximada `height` (mundo)."""
        p = default_pose()
        p.update(pose or {})
        s = height / 1000.0 * self.bscale
        ctx.save()
        soft_shadow(ctx, x, y + 4, 170 * s * self.width, 34 * s, 0.38)
        ctx.translate(x, y + p["dy"])
        ctx.scale(s * (-1 if p["flip"] else 1), s * p["squash"])
        ctx.scale(1.0, 1.0)
        lean = p["lean"] + self.base_lean
        self._legs(ctx, p)
        ctx.save()
        ctx.translate(0, self.hip_y)
        ctx.rotate(lean)
        ctx.translate(0, -self.hip_y)
        back_hair = self.hair_style in ("ponytail", "long", "bob", "curly")
        if self.hair_style == "long" or self.hair_style == "ponytail":
            self._head_group(ctx, p, back_only=True)
        self._arm(ctx, p, side=-1, behind=True)
        self._arm(ctx, p, side=1, behind=True)
        self._torso(ctx, p)
        self._arm(ctx, p, side=-1)
        self._arm(ctx, p, side=1)
        self._head_group(ctx, p, back_only=False, skip_back=back_hair and self.hair_style in ("long", "ponytail"))
        ctx.restore()
        ctx.restore()

    # ------------------------------------------------------------------
    def _limb(self, ctx, pts, thick, color, lw):
        ol = outline_of(color)
        for width, col in ((thick + lw * 2, ol), (thick, hexrgb(color))):
            ctx.move_to(*pts[0])
            for q in pts[1:]:
                ctx.line_to(*q)
            rgba(ctx, col)
            ctx.set_line_width(width)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.stroke()

    def _legs(self, ctx, p):
        lw = self.lw
        hw = self.torso_w * self.width * 0.26
        thick = 74 * (1.15 if self.body == "large" else 1.0)
        pants = self.bottom if self.bottom_style == "pants" else self.skin
        for side, ang in ((-1, p["leg_l"]), (1, p["leg_r"])):
            hx, hy = side * hw, self.hip_y + 20
            L = self.leg_len
            fx, fy = hx + math.sin(ang) * L, hy + math.cos(ang) * L
            if self.bottom_style == "shorts":
                mx, my = hx + math.sin(ang) * L * 0.45, hy + math.cos(ang) * L * 0.45
                self._limb(ctx, [(mx, my), (fx, fy - 10)], thick * 0.8, self.skin, lw)
                self._limb(ctx, [(hx, hy), (mx, my)], thick * 1.08, self.bottom, lw)
            else:
                self._limb(ctx, [(hx, hy), (fx, fy - 10)], thick, pants, lw)
            # sapato
            toe = 1 if side > 0 else -1
            toon(ctx, lambda: ellipse(ctx, fx + toe * 14, fy - 4, 52, 30), self.shoes, lw, shadow=0.15)
            rgba(ctx, shade(self.shoes, 0.55), 0.9)
            ellipse(ctx, fx + toe * 4, fy + 14, 44, 8)
            ctx.fill()

    def _torso_path(self, ctx, top_y, bot_y, w_top, w_bot):
        def fn():
            ctx.move_to(-w_top / 2 + 30, top_y)
            ctx.line_to(w_top / 2 - 30, top_y)
            ctx.curve_to(w_top / 2 + 6, top_y, w_top / 2 + 4, top_y + 30, w_top / 2 + 2, top_y + 50)
            ctx.line_to(w_bot / 2, bot_y - 20)
            ctx.curve_to(w_bot / 2, bot_y, w_bot / 2 - 10, bot_y + 6, w_bot / 2 - 30, bot_y + 6)
            ctx.line_to(-w_bot / 2 + 30, bot_y + 6)
            ctx.curve_to(-w_bot / 2 + 10, bot_y + 6, -w_bot / 2, bot_y, -w_bot / 2, bot_y - 20)
            ctx.line_to(-w_top / 2 - 2, top_y + 50)
            ctx.curve_to(-w_top / 2 - 4, top_y + 30, -w_top / 2 - 6, top_y, -w_top / 2 + 30, top_y)
            ctx.close_path()
        return fn

    def _torso(self, ctx, p):
        lw = self.lw
        wt = self.torso_w * self.width
        wb = wt * (0.92 if self.body != "large" else 1.02)
        top, bot = self.sh_y, self.hip_y + 26
        st = self.top_style
        breath = 1.0
        # pescoço
        toon(ctx, lambda: rrect(ctx, -30, top - 46, 60, 70, 20), self.skin, lw, shadow=0.25)
        if st in ("dress",):
            def skirt():
                ctx.move_to(-wb / 2, bot - 40)
                ctx.line_to(wb / 2, bot - 40)
                ctx.line_to(wb / 2 + 70, bot + 150)
                ctx.curve_to(wb / 2, bot + 175, -wb / 2, bot + 175, -wb / 2 - 70, bot + 150)
                ctx.close_path()
            toon(ctx, skirt, self.top, lw)
        if self.bottom_style == "skirt":
            def skirt2():
                ctx.move_to(-wb / 2, bot - 30)
                ctx.line_to(wb / 2, bot - 30)
                ctx.line_to(wb / 2 + 55, bot + 120)
                ctx.curve_to(wb / 2, bot + 140, -wb / 2, bot + 140, -wb / 2 - 55, bot + 120)
                ctx.close_path()
            toon(ctx, skirt2, self.bottom, lw)
            if "floral" in self.extras:
                for i, (fx, fy) in enumerate([(-60, bot + 40), (10, bot + 80), (70, bot + 30), (-20, bot + 110),
                                              (50, bot + 115), (-90, bot + 100)]):
                    rgba(ctx, ("#fff3b0", "#ffd6e7", "#ffffff")[i % 3])
                    ctx.arc(fx, fy, 10, 0, TAU)
                    ctx.fill()
        if st in ("coat", "labcoat"):
            col = "#f4f6f8" if st == "labcoat" else self.top
            def coat():
                ctx.move_to(-wt / 2 + 20, top)
                ctx.line_to(wt / 2 - 20, top)
                ctx.line_to(wb / 2 + 34, bot + 170)
                ctx.line_to(-wb / 2 - 34, bot + 170)
                ctx.close_path()
            toon(ctx, coat, col, lw)
        inner = self.accent if st in ("jacket", "cardigan", "coat", "labcoat", "vest") else self.top
        if st in ("overalls",):
            inner = self.accent
        toon(ctx, self._torso_path(ctx, top, bot, wt, wb), inner, lw)
        if self.bottom_style in ("pants", "shorts") and st not in ("dress", "coat", "labcoat", "overalls"):
            # cinto/linha da calça
            toon(ctx, lambda: rrect(ctx, -wb / 2 + 2, bot - 34, wb - 4, 38, 12), self.bottom, lw * 0.8, shadow=0)
        # detalhes por estilo
        if st == "hoodie":
            toon(ctx, lambda: ellipse(ctx, 0, top + 8, wt * 0.42, 40), shade(self.top, -0.12), lw, shadow=0)
            rgba(ctx, outline_of(self.top))
            ctx.set_line_width(lw * 0.8)
            rrect(ctx, -wt * 0.3, bot - 120, wt * 0.6, 70, 18)
            ctx.stroke()
            for sx in (-24, 24):
                rgba(ctx, self.accent)
                ctx.set_line_width(9)
                ctx.move_to(sx, top + 30)
                ctx.line_to(sx + sx * 0.1, top + 110)
                ctx.stroke()
                ctx.arc(sx + sx * 0.1, top + 114, 9, 0, TAU)
                ctx.fill()
        elif st in ("shirt", "uniform"):
            rgba(ctx, outline_of(self.top))
            ctx.set_line_width(lw * 0.7)
            ctx.move_to(0, top + 20)
            ctx.line_to(0, bot - 40)
            ctx.stroke()
            for by in range(int(top + 60), int(bot - 40), 55):
                rgba(ctx, shade(self.top, -0.35))
                ctx.arc(10, by, 7, 0, TAU)
                ctx.fill()
            for sx in (-1, 1):
                def collar(sx=sx):
                    ctx.move_to(0, top + 6)
                    ctx.line_to(sx * 70, top - 6)
                    ctx.line_to(sx * 50, top + 48)
                    ctx.close_path()
                toon(ctx, collar, shade(self.top, 0.15), lw * 0.8, shadow=0)
            if st == "uniform":
                toon(ctx, lambda: rrect(ctx, -wb / 2 + 2, bot - 40, wb - 4, 36, 8), "#222831", lw * 0.8, shadow=0)
                toon(ctx, lambda: smooth_poly(ctx, [(-75, top + 60), (-45, top + 52), (-40, top + 95),
                                                    (-60, top + 112), (-80, top + 95)]), "#f2c14e", lw * 0.6,
                     shadow=0.1)
        elif st in ("jacket", "cardigan", "coat", "labcoat", "vest"):
            col = "#f4f6f8" if st == "labcoat" else self.top
            for sx in (-1, 1):
                def panel(sx=sx):
                    ctx.move_to(sx * 26, top)
                    ctx.line_to(sx * (wt / 2 - 6), top)
                    ctx.curve_to(sx * (wt / 2 + 6), top + 40, sx * (wb / 2 + 2), bot - 60, sx * (wb / 2), bot)
                    ctx.line_to(sx * 34, bot + 4)
                    ctx.line_to(sx * 50, top + 110)
                    ctx.close_path()
                toon(ctx, panel, col, lw)
            if st == "cardigan":
                for by in range(int(top + 120), int(bot - 10), 50):
                    rgba(ctx, shade(self.top, -0.4))
                    ctx.arc(-40, by, 8, 0, TAU)
                    ctx.fill()
        elif st == "apron" or "apron" in self.extras:
            pass
        elif st == "overalls":
            pass
        elif st == "tshirt" and "stripes" in self.extras:
            ctx.save()
            self._torso_path(ctx, top, bot, wt, wb)()
            ctx.clip()
            for yy in range(int(top + 40), int(bot), 46):
                rgba(ctx, self.accent)
                ctx.rectangle(-wt, yy, wt * 2, 18)
                ctx.fill()
            ctx.restore()
            self._torso_path(ctx, top, bot, wt, wb)()
            fill_stroke(ctx, None, outline_of(self.top), lw)
        if st == "overalls" or "overalls" in self.extras:
            col = self.bottom
            toon(ctx, lambda: rrect(ctx, -wb * 0.36, top + 90, wb * 0.72, bot - top - 80, 20), col, lw)
            for sx in (-1, 1):
                rgba(ctx, col)
                ctx.set_line_width(26)
                ctx.move_to(sx * wb * 0.3, top + 100)
                ctx.line_to(sx * wt * 0.32, top + 4)
                ctx.stroke()
                rgba(ctx, "#f2c14e")
                ctx.arc(sx * wb * 0.3, top + 104, 11, 0, TAU)
                ctx.fill()
        if st == "apron" or "apron" in self.extras:
            col = self.a.get("apron_color", "#2d6a4f")
            def apron():
                ctx.move_to(-wb * 0.33, top + 70)
                ctx.line_to(wb * 0.33, top + 70)
                ctx.line_to(wb * 0.42, bot + 90)
                ctx.line_to(-wb * 0.42, bot + 90)
                ctx.close_path()
            toon(ctx, apron, col, lw)
            rgba(ctx, shade(col, 0.4))
            ctx.set_line_width(5)
            rrect(ctx, -45, bot - 60, 90, 60, 10)
            ctx.stroke()
        if "scarf" in self.extras:
            toon(ctx, lambda: rrect(ctx, -wt * 0.36, top - 26, wt * 0.72, 52, 24), self.a.get("scarf_color", "#c0392b"),
                 lw)
            toon(ctx, lambda: rrect(ctx, wt * 0.08, top + 10, 46, 120, 16), self.a.get("scarf_color", "#c0392b"), lw)
        if "stethoscope" in self.extras:
            rgba(ctx, "#2c3e50")
            ctx.set_line_width(9)
            ctx.move_to(-40, top + 4)
            ctx.curve_to(-60, top + 120, 30, top + 160, 40, top + 4)
            ctx.stroke()
            rgba(ctx, "#bdc3c7")
            ctx.arc(-10, top + 150, 18, 0, TAU)
            ctx.fill()
        if "badge" in self.extras and st != "uniform":
            toon(ctx, lambda: rrect(ctx, -wt * 0.36, top + 60, 50, 34, 6), "#ecf0f1", lw * 0.5, shadow=0)
        if "bowtie" in self.extras:
            toon(ctx, lambda: (ctx.move_to(0, top + 10), ctx.line_to(-36, top - 10), ctx.line_to(-36, top + 30),
                               ctx.close_path(), ctx.move_to(0, top + 10), ctx.line_to(36, top - 10),
                               ctx.line_to(36, top + 30), ctx.close_path()), "#8e2a2a", lw * 0.6, shadow=0)
        if "backpack" in self.extras:
            for sx in (-1, 1):
                rgba(ctx, self.a.get("backpack_color", "#e76f51"))
                ctx.set_line_width(20)
                ctx.move_to(sx * wt * 0.28, top + 4)
                ctx.line_to(sx * wt * 0.32, top + 150)
                ctx.stroke()

    def _arm(self, ctx, p, side, behind=False):
        a_sh, a_el = p["arm_l"] if side < 0 else p["arm_r"]
        raised = a_sh > 1.7
        if behind != (a_sh < -0.2):  # braço para trás do corpo só quando muito recuado
            return
        lw = self.lw
        wt = self.torso_w * self.width
        sx, sy = side * (wt / 2 - 6), self.sh_y + 34
        L1 = self.arm_len * 0.52
        L2 = self.arm_len * 0.48
        ang1 = a_sh * side
        ex, ey = sx + math.sin(ang1) * L1, sy + math.cos(ang1) * L1
        ang2 = ang1 + a_el * side
        hx, hy = ex + math.sin(ang2) * L2, ey + math.cos(ang2) * L2
        st = self.top_style
        sleeve = {"tshirt": "short", "dress": "short", "apron": "short"}.get(st, "long")
        col_sleeve = "#f4f6f8" if st == "labcoat" else self.top
        thick = 58 * (1.2 if self.body == "large" else 1.0)
        if sleeve == "short":
            mx, my = sx + math.sin(ang1) * L1 * 0.62, sy + math.cos(ang1) * L1 * 0.62
            self._limb(ctx, [(mx, my), (ex, ey), (hx, hy)], thick * 0.78, self.skin, lw)
            self._limb(ctx, [(sx, sy), (mx, my)], thick * 1.1, col_sleeve, lw)
        else:
            self._limb(ctx, [(sx, sy), (ex, ey), (hx, hy)], thick, col_sleeve, lw)
            rgba(ctx, shade(col_sleeve, -0.25))
            ctx.arc(hx, hy, thick * 0.5, 0, TAU)
            ctx.fill()
        # mão
        hold = p.get("hold") if side > 0 else p.get("hold_l")
        if hold:
            self._held(ctx, hold, hx, hy, ang2)
        toon(ctx, lambda: ctx.arc(hx + math.sin(ang2) * 10, hy + math.cos(ang2) * 10, 34, 0, TAU), self.skin, lw,
             shadow=0.12)
        if raised and not hold:
            # dedos abertos para acenar
            rgba(ctx, outline_of(self.skin))
            ctx.set_line_width(5)
            for k in (-0.5, 0, 0.5):
                aa = ang2 + k
                ctx.move_to(hx + math.sin(aa) * 22, hy + math.cos(aa) * 22)
                ctx.line_to(hx + math.sin(aa) * 44, hy + math.cos(aa) * 44)
                ctx.stroke()

    def _held(self, ctx, what, hx, hy, ang):
        lw = self.lw
        ctx.save()
        ctx.translate(hx, hy)
        if what == "suitcase":
            toon(ctx, lambda: rrect(ctx, -110, 30, 220, 170, 22), "#8c5a3c", lw)
            toon(ctx, lambda: rrect(ctx, -40, 4, 80, 34, 12), "#4a2f20", lw * 0.8, shadow=0)
            rgba(ctx, "#d4a373")
            ctx.rectangle(-110, 95, 220, 14)
            ctx.fill()
            for sx in (-70, 70):
                toon(ctx, lambda sx=sx: rrect(ctx, sx - 12, 86, 24, 32, 5), "#e9c46a", lw * 0.5, shadow=0)
        elif what == "key":
            draw_key(ctx, 0, -20, 0.55, lw)
        elif what in ("letter", "note"):
            ctx.rotate(-0.25)
            toon(ctx, lambda: rrect(ctx, -60, -90, 120, 84, 6), "#f6ecd2", lw * 0.7, shadow=0.08)
            rgba(ctx, "#c0392b")
            ctx.arc(0, -48, 12, 0, TAU)
            ctx.fill()
        elif what == "cake":
            toon(ctx, lambda: ellipse(ctx, 0, -10, 120, 30), "#ecf0f1", lw)
            toon(ctx, lambda: rrect(ctx, -90, -110, 180, 100, 30), "#f4a6b8", lw)
            rgba(ctx, "#fff")
            ellipse(ctx, 0, -104, 86, 20)
            ctx.fill()
            rgba(ctx, "#c0392b")
            ctx.arc(0, -128, 14, 0, TAU)
            ctx.fill()
        elif what == "phone":
            ctx.rotate(-0.3)
            toon(ctx, lambda: rrect(ctx, -32, -110, 64, 120, 12), "#2d3436", lw * 0.8, shadow=0)
            rgba(ctx, "#74b9ff")
            rrect(ctx, -24, -100, 48, 96, 6)
            ctx.fill()
        elif what == "map":
            toon(ctx, lambda: rrect(ctx, -90, -140, 180, 130, 6), "#f1e3b8", lw * 0.7, shadow=0.05)
            rgba(ctx, "#c0392b")
            ctx.set_line_width(6)
            ctx.move_to(-60, -40)
            ctx.curve_to(-20, -120, 20, -30, 60, -110)
            ctx.stroke()
        elif what == "cup":
            toon(ctx, lambda: rrect(ctx, -40, -80, 80, 90, 14), "#fdfdfd", lw)
            rgba(ctx, "#6f4e37")
            ellipse(ctx, 0, -78, 34, 8)
            ctx.fill()
        elif what == "bag":
            toon(ctx, lambda: rrect(ctx, -80, 10, 160, 170, 14), "#d4a373", lw)
            for i, c in enumerate(("#27ae60", "#e74c3c", "#f1c40f")):
                rgba(ctx, c)
                ctx.arc(-40 + i * 40, 4, 26, 0, TAU)
                ctx.fill()
        elif what == "flashlight":
            ctx.rotate(-1.2)
            toon(ctx, lambda: rrect(ctx, -18, -100, 36, 110, 10), "#34495e", lw * 0.8, shadow=0)
        ctx.restore()

    # ------------------------------------------------------------------
    def _head_group(self, ctx, p, back_only=False, skip_back=False):
        lw = self.lw
        r = self.head_r
        cx, cy = 0, self.head_cy + p["head_dy"]
        ctx.save()
        ctx.translate(cx, self.sh_y)
        ctx.rotate(p["tilt"])
        ctx.translate(-cx, -self.sh_y)
        t = max(-1, min(1, p["turn"]))
        if back_only:
            self._hair_back(ctx, cx, cy, r, t)
            ctx.restore()
            return
        if not skip_back and self.hair_style in ("bob", "curly"):
            self._hair_back(ctx, cx, cy, r, t)
        # orelhas
        for side in (-1, 1):
            vis = 1 - max(0, side * t) * 1.2
            if vis <= 0.05:
                continue
            ex = cx + side * (r * 0.97) - t * r * 0.18
            toon(ctx, lambda ex=ex: ellipse(ctx, ex, cy + 18, 34 * vis, 46), self.skin, lw, shadow=0.15)
        # cara
        toon(ctx, lambda: ellipse(ctx, cx, cy, r, r * 0.97), self.skin, lw, shadow=0.13, hilite=0.15)
        if "wrinkles" in self.extras:
            rgba(ctx, shade(self.skin, -0.25), 0.7)
            ctx.set_line_width(4)
            for sx in (-1, 1):
                ctx.move_to(cx + sx * 95 + t * 40, cy + 40)
                ctx.curve_to(cx + sx * 105 + t * 40, cy + 60, cx + sx * 100 + t * 40, cy + 70,
                             cx + sx * 92 + t * 40, cy + 82)
                ctx.stroke()
        self._face(ctx, p, cx, cy, r, t)
        self._hair_front(ctx, cx, cy, r, t)
        self._head_extras(ctx, p, cx, cy, r, t)
        ctx.restore()

    def _face(self, ctx, p, cx, cy, r, t):
        lw = self.lw
        expr = EXPRESSIONS.get(p["expression"], EXPRESSIONS["neutral"])
        eyes, brow_ang, brow_y, smile, open_base, blush = expr
        fx = t * r * 0.33
        look = p["look"]
        lx, ly = look[0] * 0.6 + t * 0.35, look[1]
        # bochechas
        bl = max(blush, 0.25 if self.body == "kid" else 0.12)
        for side in (-1, 1):
            rgba(ctx, "#ff7b7b", 0.22 * bl / 0.5 + 0.06)
            ellipse(ctx, cx + fx + side * 92 * (1 - abs(t) * 0.25), cy + 52, 36, 20)
            ctx.fill()
        if "freckles" in self.extras:
            rgba(ctx, shade(self.skin, -0.35))
            for side in (-1, 1):
                for k, (ox, oy) in enumerate(((0, 0), (16, 8), (-14, 10), (6, 18))):
                    ctx.arc(cx + fx + side * 88 + ox, cy + 40 + oy, 4, 0, TAU)
                    ctx.fill()
        # olhos
        ey = cy + 6
        shadow_face = "shadow_face" in self.extras
        for side in (-1, 1):
            far = (side * t) > 0
            sxk = 1 - abs(t) * (0.35 if far else 0.08)
            ex = cx + fx + side * 66 * (1 - abs(t) * 0.18)
            rx, ry = 44 * sxk, 56
            blink = p["blink"]
            self._eye(ctx, ex, ey, rx, ry, eyes, blink, lx, ly, side, brow_ang, shadow_face)
            # sobrancelha
            if not shadow_face:
                by = ey - ry - 26 + brow_y
                ang = brow_ang * side
                thick = 16 if "thick_brows" in self.extras else 12
                ctx.save()
                ctx.translate(ex, by)
                ctx.rotate(ang)
                rgba(ctx, shade(self.hair, -0.2) if self.hair_style != "bald" else "#7f8c8d")
                ctx.set_line_width(thick)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.move_to(-32 * sxk, 6)
                ctx.curve_to(-12 * sxk, -6, 12 * sxk, -6, 32 * sxk, 4)
                ctx.stroke()
                ctx.restore()
        if shadow_face:
            return
        # nariz
        rgba(ctx, shade(self.skin, -0.3))
        ctx.set_line_width(6)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        nx = cx + fx * 1.15
        ctx.move_to(nx - 6 + t * 8, cy + 40)
        ctx.curve_to(nx + t * 14, cy + 52, nx + 12 + t * 10, cy + 50, nx + 10, cy + 42)
        ctx.stroke()
        # bigode / barba
        my = cy + 90
        mx = cx + fx * 1.05
        if "beard" in self.extras:
            def beard():
                ctx.move_to(cx - r * 0.93 + fx * 0.3, cy + 30)
                ctx.curve_to(cx - r * 0.95, cy + r * 1.3, cx + r * 0.95, cy + r * 1.3, cx + r * 0.93 + fx * 0.3,
                             cy + 30)
                ctx.curve_to(cx + r * 0.7, cy + 120, mx + 50, my + 50, mx, my + 46)
                ctx.curve_to(mx - 50, my + 50, cx - r * 0.7, cy + 120, cx - r * 0.93 + fx * 0.3, cy + 30)
                ctx.close_path()
            toon(ctx, beard, self.a.get("beard_color", self.hair), lw, shadow=0.1, hilite=0.15)
        # boca
        mo = p["mouth_open"]
        open_ = open_base if mo is None else max(open_base * 0.3, mo)
        self._mouth(ctx, mx, my, open_, smile, t)
        if "mustache" in self.extras:
            mc = self.a.get("mustache_color", self.hair)
            for side in (-1, 1):
                def mus(side=side):
                    ctx.move_to(mx, my - 22)
                    ctx.curve_to(mx + side * 30, my - 40, mx + side * 70, my - 30, mx + side * 78, my - 6)
                    ctx.curve_to(mx + side * 50, my - 14, mx + side * 26, my - 10, mx, my - 12)
                    ctx.close_path()
                toon(ctx, mus, mc, lw * 0.8, shadow=0.1)
        if p.get("sweat"):
            toon(ctx, lambda: smooth_poly(ctx, [(cx + r * 0.75, cy - 70), (cx + r * 0.85, cy - 30),
                                                (cx + r * 0.75, cy - 18), (cx + r * 0.66, cy - 30)]),
                 "#a8e0ff", lw * 0.6, shadow=0)
        if p.get("tear"):
            for side in (-1, 1):
                toon(ctx, lambda side=side: ellipse(ctx, cx + fx + side * 66, ey + 70, 12, 20), "#8fd3ff",
                     lw * 0.5, shadow=0)

    def _eye(self, ctx, ex, ey, rx, ry, kind, blink, lx, ly, side, brow_ang, shadow_face):
        lw = self.lw
        line = (0.12, 0.08, 0.1)
        if shadow_face:
            radial = cairo.RadialGradient(ex, ey, 0, ex, ey, 40)
            radial.add_color_stop_rgba(0, 1, 0.95, 0.7, 1)
            radial.add_color_stop_rgba(0.35, 1, 0.85, 0.3, 0.6)
            radial.add_color_stop_rgba(1, 1, 0.8, 0.2, 0)
            ctx.set_source(radial)
            ellipse(ctx, ex, ey, 40, 20)
            ctx.fill()
            return
        if kind == "happy" or blink >= 0.95:
            ctx.set_line_width(lw * 1.1)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            rgba(ctx, line)
            if kind == "happy":
                ctx.move_to(ex - rx * 0.8, ey + 8)
                ctx.curve_to(ex - rx * 0.4, ey - ry * 0.55, ex + rx * 0.4, ey - ry * 0.55, ex + rx * 0.8, ey + 8)
            else:
                ctx.move_to(ex - rx * 0.85, ey + 4)
                ctx.curve_to(ex - rx * 0.3, ey + ry * 0.35, ex + rx * 0.3, ey + ry * 0.35, ex + rx * 0.85, ey + 4)
            ctx.stroke()
            return
        wide = kind == "wide"
        # branco
        ellipse(ctx, ex, ey, rx, ry)
        rgba(ctx, "#ffffff")
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        ir = rx * (0.62 if wide else 0.78)
        ix, iy = ex + lx * rx * 0.35, ey + 6 + ly * ry * 0.3
        g = cairo.RadialGradient(ix, iy - ir * 0.3, ir * 0.1, ix, iy, ir)
        c1, c0 = shade(self.eye, 0.25), shade(self.eye, -0.25)
        stop(g, 0, c1)
        stop(g, 1, c0)
        ctx.set_source(g)
        ctx.arc(ix, iy, ir, 0, TAU)
        ctx.fill()
        rgba(ctx, "#140c10")
        ctx.arc(ix, iy, ir * (0.38 if wide else 0.5), 0, TAU)
        ctx.fill()
        rgba(ctx, "#ffffff")
        ctx.arc(ix - ir * 0.35, iy - ir * 0.4, ir * 0.3, 0, TAU)
        ctx.fill()
        ctx.arc(ix + ir * 0.35, iy + ir * 0.35, ir * 0.13, 0, TAU)
        ctx.fill()
        # pálpebra
        closure = blink
        tilt = 0.0
        if kind == "half":
            closure = max(closure, 0.42)
        elif kind == "sad":
            closure = max(closure, 0.22)
            tilt = -0.35 * side
        elif kind == "angry":
            closure = max(closure, 0.3)
            tilt = 0.45 * side
        if closure > 0.01:
            top = ey - ry
            ly0 = top + 2 * ry * closure
            y_in = ly0 + tilt * ry * 0.6 * (-side) * -1
            y_out = ly0 - tilt * ry * 0.6 * (-side) * -1
            x_in, x_out = ex - side * rx, ex + side * rx
            ctx.move_to(x_in - side * 10, top - 20)
            ctx.line_to(x_out + side * 10, top - 20)
            ctx.line_to(x_out + side * 10, y_out)
            ctx.line_to(x_in - side * 10, y_in)
            ctx.close_path()
            rgba(ctx, shade(self.skin, -0.06))
            ctx.fill()
            ctx.move_to(x_in, y_in)
            ctx.line_to(x_out, y_out)
            rgba(ctx, line)
            ctx.set_line_width(lw)
            ctx.stroke()
        ctx.restore()
        ellipse(ctx, ex, ey, rx, ry)
        rgba(ctx, line)
        ctx.set_line_width(lw * (0.9 if wide else 1.0))
        ctx.stroke()
        # pestanas
        if "lashes" in self.extras:
            ctx.set_line_width(lw * 0.8)
            ctx.move_to(ex + side * rx * 0.8, ey - ry * 0.6)
            ctx.line_to(ex + side * (rx + 16), ey - ry * 0.85)
            ctx.stroke()

    def _mouth(self, ctx, mx, my, open_, smile, t):
        lw = self.lw
        w = 58 + 20 * max(0, smile)
        line = (0.25, 0.08, 0.1)
        if open_ < 0.08:
            rgba(ctx, line)
            ctx.set_line_width(lw)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(mx - w / 2, my - smile * 8)
            ctx.curve_to(mx - w / 4, my + smile * 22, mx + w / 4, my + smile * 22, mx + w / 2, my - smile * 8)
            ctx.stroke()
            return
        h = 14 + open_ * 66
        w2 = w * (0.85 + 0.25 * open_ - (0.25 if smile < 0 else 0))
        top_y = my - h * 0.35 - smile * 6
        def path():
            ctx.move_to(mx - w2 / 2, top_y)
            ctx.curve_to(mx - w2 / 4, top_y + smile * 10, mx + w2 / 4, top_y + smile * 10, mx + w2 / 2, top_y)
            ctx.curve_to(mx + w2 / 2, top_y + h, mx - w2 / 2, top_y + h, mx - w2 / 2, top_y)
            ctx.close_path()
        path()
        rgba(ctx, "#5a1a22")
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        rgba(ctx, "#e86f7d")
        ellipse(ctx, mx, top_y + h * 0.95, w2 * 0.35, h * 0.35)
        ctx.fill()
        if open_ > 0.3:
            rgba(ctx, "#ffffff")
            ctx.rectangle(mx - w2 / 2, top_y - 4, w2, 6 + h * 0.18)
            ctx.fill()
        ctx.restore()
        path()
        rgba(ctx, line)
        ctx.set_line_width(lw * 0.9)
        ctx.stroke()

    # ------------------------------------------------------------------
    def _hair_back(self, ctx, cx, cy, r, t):
        lw = self.lw
        hs, col = self.hair_style, self.hair
        if hs == "long":
            def fn():
                ctx.move_to(cx - r * 1.02, cy - 10)
                ctx.curve_to(cx - r * 1.2, cy + r * 1.2, cx - r * 0.9, cy + r * 1.9, cx - r * 0.5, cy + r * 2.0)
                ctx.line_to(cx + r * 0.5, cy + r * 2.0)
                ctx.curve_to(cx + r * 0.9, cy + r * 1.9, cx + r * 1.2, cy + r * 1.2, cx + r * 1.02, cy - 10)
                ctx.close_path()
            toon(ctx, fn, col, lw)
        elif hs == "ponytail":
            px = cx - t * r * 0.9 + (r * 0.75 if t <= 0 else -r * 0.75)
            def fn():
                smooth_poly(ctx, [(px - 30, cy - r * 0.6), (px + 60, cy - r * 0.3), (px + 70, cy + r * 0.6),
                                  (px + 20, cy + r * 1.25), (px - 20, cy + r * 0.5)])
            toon(ctx, fn, col, lw)
        elif hs == "bob":
            def fn():
                ctx.move_to(cx - r * 1.12, cy - r * 0.2)
                ctx.curve_to(cx - r * 1.2, cy + r * 0.7, cx - r * 1.0, cy + r * 0.95, cx - r * 0.7, cy + r * 0.85)
                ctx.line_to(cx + r * 0.7, cy + r * 0.85)
                ctx.curve_to(cx + r * 1.0, cy + r * 0.95, cx + r * 1.2, cy + r * 0.7, cx + r * 1.12, cy - r * 0.2)
                ctx.close_path()
            toon(ctx, fn, col, lw)
        elif hs == "curly":
            ctx.save()
            for i in range(16):
                a = math.pi * 0.95 + i / 15 * math.pi * 1.1
                rr = r * 1.08
                x, y = cx + math.cos(a) * rr, cy - r * 0.05 + math.sin(a) * rr * 0.98
                if y > cy + r * 0.55:
                    continue
                toon(ctx, lambda x=x, y=y: ctx.arc(x, y, r * 0.36, 0, TAU), col, lw, shadow=0.12, hilite=0.08)
            ctx.restore()

    def _hair_front(self, ctx, cx, cy, r, t):
        lw = self.lw
        hs, col = self.hair_style, self.hair
        off = -t * r * 0.12
        if hs == "bald":
            for side in (-1, 1):
                if side * t > 0.6:
                    continue
                toon(ctx, lambda side=side: ellipse(ctx, cx + side * r * 0.9 + off, cy - r * 0.15, r * 0.22,
                                                    r * 0.32), col, lw, shadow=0.1)
            rgba(ctx, "#ffffff", 0.35)
            ellipse(ctx, cx - r * 0.3, cy - r * 0.72, r * 0.25, r * 0.1)
            ctx.fill()
            return
        if hs == "curly":
            for i in range(9):
                a = math.pi * 1.12 + i / 8 * math.pi * 0.76
                x, y = cx + off + math.cos(a) * r * 0.9, cy - r * 0.18 + math.sin(a) * r * 0.82
                toon(ctx, lambda x=x, y=y: ctx.arc(x, y, r * 0.3, 0, TAU), col, lw, shadow=0.1, hilite=0.1)
            return
        # calote base
        def cap():
            ctx.move_to(cx - r * 1.04, cy - r * 0.05)
            ctx.curve_to(cx - r * 1.1, cy - r * 1.25, cx + r * 1.1, cy - r * 1.25, cx + r * 1.04, cy - r * 0.05)
            if hs in ("messy", "spiky"):
                pts = [(0.85, -0.25), (0.62, -0.62), (0.45, -0.28), (0.2, -0.66), (0.0, -0.32), (-0.25, -0.7),
                       (-0.42, -0.34), (-0.7, -0.6), (-0.86, -0.2)]
                for k, (px, py) in enumerate(pts):
                    ctx.line_to(cx + off + px * r, cy + py * r + (12 if k % 2 == 0 else 0))
            elif hs in ("bob", "long", "ponytail"):
                ctx.curve_to(cx + r * 0.7, cy - r * 0.55, cx + off + r * 0.2, cy - r * 0.65, cx + off - r * 0.1,
                             cy - r * 0.4)
                ctx.curve_to(cx + off - r * 0.35, cy - r * 0.68, cx - r * 0.8, cy - r * 0.6, cx - r * 1.04,
                             cy - r * 0.05)
            elif hs == "bun":
                ctx.curve_to(cx + r * 0.6, cy - r * 0.75, cx - r * 0.6, cy - r * 0.75, cx - r * 1.04, cy - r * 0.05)
            else:  # short / cap / buzz
                ctx.curve_to(cx + r * 0.75, cy - r * 0.55, cx + off + r * 0.3, cy - r * 0.6, cx + off,
                             cy - r * 0.55)
                ctx.curve_to(cx + off - r * 0.4, cy - r * 0.6, cx - r * 0.75, cy - r * 0.45, cx - r * 1.04,
                             cy - r * 0.05)
            ctx.close_path()
        toon(ctx, cap, col, lw, shadow=0.12, hilite=0.2)
        if hs == "bun":
            toon(ctx, lambda: ctx.arc(cx + off * 0.5, cy - r * 1.12, r * 0.34, 0, TAU), col, lw, hilite=0.2)
        if hs in ("bob", "long") :
            for side in (-1, 1):
                def lock(side=side):
                    ctx.move_to(cx + side * r * 1.04, cy - r * 0.1)
                    ctx.curve_to(cx + side * r * 1.1, cy + r * 0.4, cx + side * r * 1.0, cy + r * 0.7,
                                 cx + side * r * 0.86, cy + r * 0.8)
                    ctx.curve_to(cx + side * r * 0.92, cy + r * 0.3, cx + side * r * 0.9, cy, cx + side * r * 0.8,
                                 cy - r * 0.3)
                    ctx.close_path()
                toon(ctx, lock, col, lw, shadow=0.1)
        # brilho do cabelo
        rgba(ctx, "#ffffff", 0.22)
        ctx.set_line_width(10)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(cx - r * 0.55, cy - r * 0.78)
        ctx.curve_to(cx - r * 0.35, cy - r * 0.92, cx - r * 0.1, cy - r * 0.95, cx + r * 0.05, cy - r * 0.93)
        ctx.stroke()

    def _head_extras(self, ctx, p, cx, cy, r, t):
        lw = self.lw
        fx = t * r * 0.33
        if "shadow_face" in self.extras:
            ctx.save()
            ellipse(ctx, cx, cy, r * 0.99, r * 0.96)
            ctx.clip()
            g = cairo.LinearGradient(0, cy - r, 0, cy + r)
            g.add_color_stop_rgba(0, 0.05, 0.05, 0.08, 0.98)
            g.add_color_stop_rgba(1, 0.08, 0.08, 0.12, 0.92)
            ctx.set_source(g)
            ctx.paint()
            ctx.restore()
            # repintar os olhos brilhantes por cima da sombra
            for side in (-1, 1):
                ex = cx + fx + side * 66 * (1 - abs(t) * 0.18)
                self._eye(ctx, ex, cy + 6, 44, 56, "open", 0, 0, 0, side, 0, True)
        if "glasses" in self.extras:
            col = self.a.get("glasses_color", "#5b3a29")
            ctx.set_line_width(8)
            rgba(ctx, col)
            for side in (-1, 1):
                ex = cx + fx + side * 66 * (1 - abs(t) * 0.18)
                rrect(ctx, ex - 52, cy - 46, 104, 100, 30)
                ctx.stroke()
                rgba(ctx, "#ffffff", 0.18)
                rrect(ctx, ex - 52, cy - 46, 104, 100, 30)
                ctx.fill()
                rgba(ctx, col)
            ctx.move_to(cx + fx - 14, cy - 6)
            ctx.line_to(cx + fx + 14, cy - 6)
            ctx.stroke()
        if "cap" in self.extras:
            col = self.a.get("cap_color", "#d63031")
            def capf():
                ctx.move_to(cx - r * 1.02, cy - r * 0.32)
                ctx.curve_to(cx - r * 1.05, cy - r * 1.3, cx + r * 1.05, cy - r * 1.3, cx + r * 1.02, cy - r * 0.32)
                ctx.close_path()
            toon(ctx, capf, col, lw)
            vs = 1 if t >= 0 else -1
            toon(ctx, lambda: ellipse(ctx, cx + fx * 1.4 + vs * r * 0.35, cy - r * 0.34, r * 0.75, r * 0.13),
                 shade(col, -0.15), lw)
        if "police_cap" in self.extras:
            toon(ctx, lambda: rrect(ctx, cx - r * 0.95, cy - r * 1.18, r * 1.9, r * 0.62, 30), "#1e3a5f", lw)
            toon(ctx, lambda: ellipse(ctx, cx + fx, cy - r * 0.55, r * 1.05, r * 0.14), "#111", lw)
            toon(ctx, lambda: smooth_poly(ctx, [(cx + fx, cy - r * 1.05), (cx + fx + 22, cy - r * 0.9),
                                                (cx + fx, cy - r * 0.72), (cx + fx - 22, cy - r * 0.9)]), "#f2c14e",
                 lw * 0.6, shadow=0)
        if "fedora" in self.extras:
            col = self.a.get("hat_color", "#5d6168")
            toon(ctx, lambda: ellipse(ctx, cx, cy - r * 0.55, r * 1.45, r * 0.22), shade(col, -0.1), lw)
            def crown():
                ctx.move_to(cx - r * 0.85, cy - r * 0.55)
                ctx.curve_to(cx - r * 0.9, cy - r * 1.4, cx + r * 0.9, cy - r * 1.4, cx + r * 0.85, cy - r * 0.55)
                ctx.close_path()
            toon(ctx, crown, col, lw)
            rgba(ctx, "#2d2f33")
            ctx.rectangle(cx - r * 0.86, cy - r * 0.78, r * 1.72, r * 0.18)
            ctx.fill()
        if "earrings" in self.extras:
            for side in (-1, 1):
                if side * t > 0.4:
                    continue
                rgba(ctx, "#f1c40f")
                ctx.arc(cx + side * r * 0.97 - t * r * 0.18, cy + 70, 10, 0, TAU)
                ctx.fill()


def draw_key(ctx, x, y, s, lw=9):
    """Chave antiga de latão (adereço importante da série)."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    col = "#d4a63a"
    def bow():
        ctx.arc(0, -120, 70, 0, TAU)
        ctx.new_sub_path()
        ctx.arc(0, -120, 32, 0, TAU)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    toon(ctx, bow, col, lw * 1.6, hilite=0.3)
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    toon(ctx, lambda: rrect(ctx, -18, -60, 36, 260, 10), col, lw * 1.6, hilite=0.3)
    toon(ctx, lambda: (ctx.rectangle(18, 140, 50, 26), ctx.rectangle(18, 180, 36, 22)), col, lw * 1.4, shadow=0.1)
    rgba(ctx, "#8a6a1f")
    ctx.arc(0, -120, 12, 0, TAU)
    ctx.fill()
    ctx.restore()
