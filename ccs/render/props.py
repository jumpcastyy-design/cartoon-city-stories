"""Planos de detalhe de objetos importantes (chave, carta, bilhete, fotografia, número da casa…).

Cada prop é desenhado centrado em (0,0) numa área de ~800x800 unidades de ecrã.
"""
import math

import cairo

from .characters import draw_key
from .gfx import TAU, ellipse, plain_text, radial_glow, rgba, rrect, shade, smooth_poly, toon

LW = 10


def _wrap(ctx, text, size, maxw, font="Arial Black"):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if ctx.text_extents(t).x_advance > maxw and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def _paper_text(ctx, text, y0, size, maxw, color="#2b2b2b", hand=True):
    font = "Comic Sans MS" if hand else "Arial Black"
    for k, ln in enumerate(_wrap(ctx, text, size, maxw, font)):
        plain_text(ctx, ln, 0, y0 + k * size * 1.3, size, color, font=font)


def draw_prop(ctx, name, t, text=None):
    """t = tempo local (s), para pequenas animações."""
    fn = PROPS.get(name, prop_generic)
    ctx.save()
    fn(ctx, t, text)
    ctx.restore()


def prop_key(ctx, t, text):
    radial_glow(ctx, 0, 0, 420, "#ffd27a", 0.5)
    ctx.rotate(0.5 + math.sin(t * 1.2) * 0.08)
    draw_key(ctx, 0, 40, 1.6, 8)
    # brilho
    k = (t * 0.7) % 1.0
    rgba(ctx, "#ffffff", max(0, 1 - abs(k - 0.5) * 4) * 0.9)
    ctx.move_to(-20, -260)
    ctx.line_to(0, -200)
    ctx.line_to(20, -260)
    ctx.line_to(0, -320)
    ctx.close_path()
    ctx.fill()


def prop_letter(ctx, t, text):
    ctx.rotate(-0.06 + math.sin(t) * 0.02)
    toon(ctx, lambda: rrect(ctx, -360, -260, 720, 520, 14), "#f6ecd2", LW, shadow=0.06)
    rgba(ctx, "#e6d7b0")
    ctx.move_to(-360, -260)
    ctx.line_to(0, 40)
    ctx.line_to(360, -260)
    ctx.set_line_width(8)
    ctx.stroke()
    toon(ctx, lambda: ctx.arc(0, 40, 50, 0, TAU), "#b5302b", LW * 0.6, shadow=0.15)
    plain_text(ctx, "V", 0, 58, 50, "#f2c9a0")
    rgba(ctx, "#2b2b2b")
    _paper_text(ctx, text or "Rua das Glicínias, 17", 150, 40, 640)


def prop_note(ctx, t, text):
    ctx.rotate(0.04 + math.sin(t * 0.8) * 0.02)
    toon(ctx, lambda: rrect(ctx, -330, -300, 660, 600, 6), "#fdf8e8", LW, shadow=0.05)
    rgba(ctx, "#b8d4e8")
    ctx.set_line_width(3)
    for y in range(-220, 300, 64):
        ctx.move_to(-300, y)
        ctx.line_to(300, y)
        ctx.stroke()
    _paper_text(ctx, text or "Bem-vindo de volta.", -150, 56, 560, "#1d3557")


def prop_photo(ctx, t, text):
    ctx.rotate(-0.08)
    toon(ctx, lambda: rrect(ctx, -300, -360, 600, 720, 8), "#fbfbf6", LW, shadow=0.05)
    g = cairo.LinearGradient(0, -320, 0, 200)
    g.add_color_stop_rgb(0, 0.82, 0.74, 0.58)
    g.add_color_stop_rgb(1, 0.62, 0.52, 0.38)
    ctx.set_source(g)
    ctx.rectangle(-260, -320, 520, 520)
    ctx.fill()
    # casa ao fundo + duas figuras (adulto e criança) em sépia
    rgba(ctx, "#7a6448")
    ctx.rectangle(-200, -140, 260, 200)
    ctx.fill()
    ctx.move_to(-230, -140)
    ctx.line_to(-70, -250)
    ctx.line_to(90, -140)
    ctx.close_path()
    ctx.fill()
    rgba(ctx, "#4e3d2a")
    ctx.arc(140, -60, 40, 0, TAU)
    ctx.fill()
    rrect(ctx, 100, -20, 80, 210, 20)
    ctx.fill()
    ctx.arc(60, 40, 28, 0, TAU)
    ctx.fill()
    rrect(ctx, 32, 66, 56, 130, 16)
    ctx.fill()
    plain_text(ctx, text or "17 — 2006", 0, 300, 44, "#5a4a3a", font="Comic Sans MS")


def prop_house_number(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -420, -420, 840, 840, 10), "#8f8f87", LW, shadow=0.1)
    rgba(ctx, "#6f6f68")
    ctx.set_line_width(4)
    for y in range(-400, 420, 70):
        ctx.move_to(-420, y)
        ctx.line_to(420, y)
        ctx.stroke()
    toon(ctx, lambda: rrect(ctx, -230, -170, 460, 340, 24), "#3a3a3a", LW)
    plain_text(ctx, text or "17", 0, 95, 260, "#e8e1cf")
    for sx, sy in ((-200, -140), (200, -140), (-200, 140), (200, 140)):
        rgba(ctx, "#b0a58a")
        ctx.arc(sx, sy, 12, 0, TAU)
        ctx.fill()


def prop_door(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -330, -560, 660, 1120, 12), "#5b4636", LW)
    for py in (-480, 20):
        rgba(ctx, shade("#5b4636", -0.25))
        rrect(ctx, -250, py, 500, 420, 10)
        ctx.set_line_width(10)
        ctx.stroke()
    toon(ctx, lambda: ctx.arc(240, 0, 34, 0, TAU), "#d4a63a", LW * 0.7)
    toon(ctx, lambda: rrect(ctx, 220, 50, 40, 70, 10), "#3a2a1e", LW * 0.6, shadow=0)
    # pancadas na porta: anéis
    k = (t * 1.6) % 1.0
    rgba(ctx, "#ffffff", (1 - k) * 0.6)
    ctx.set_line_width(8)
    ctx.arc(-60, -100, 60 + k * 160, 0, TAU)
    ctx.stroke()


def prop_cake(ctx, t, text):
    radial_glow(ctx, 0, 0, 450, "#ffe3a1", 0.5)
    toon(ctx, lambda: ellipse(ctx, 0, 220, 380, 70), "#ecf0f1", LW)
    toon(ctx, lambda: rrect(ctx, -300, -120, 600, 330, 80), "#f4a6b8", LW)
    rgba(ctx, "#ffffff")
    smooth_poly(ctx, [(-300, -60), (-200, -10), (-100, -70), (0, 0), (100, -70), (200, -10), (300, -60),
                      (300, -120), (-300, -120)])
    ctx.fill()
    ellipse(ctx, 0, -120, 300, 60)
    ctx.fill()
    for x in (-150, 0, 150):
        toon(ctx, lambda x=x: ctx.arc(x, -150, 34, 0, TAU), "#d62828", LW * 0.6, shadow=0.15)
    for k in range(3):
        a = (t * 0.6 + k / 3) % 1
        rgba(ctx, "#ffffff", (1 - a) * 0.5)
        ctx.set_line_width(10)
        ctx.move_to(-80 + k * 80, -220 - a * 200)
        ctx.curve_to(-60 + k * 80, -260 - a * 200, -100 + k * 80, -300 - a * 200, -80 + k * 80, -340 - a * 200)
        ctx.stroke()


def prop_phone(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -260, -480, 520, 960, 60), "#2d3436", LW)
    g = cairo.LinearGradient(0, -430, 0, 430)
    g.add_color_stop_rgb(0, 0.2, 0.3, 0.45)
    g.add_color_stop_rgb(1, 0.1, 0.15, 0.25)
    ctx.set_source(g)
    rrect(ctx, -225, -430, 450, 860, 30)
    ctx.fill()
    toon(ctx, lambda: rrect(ctx, -200, -160, 400, 260, 30), "#ecf0f1", LW * 0.5, shadow=0)
    plain_text(ctx, "Número desconhecido", 0, -200, 32, "#dfe6e9")
    _paper_text(ctx, text or "Já chegaste?", -70, 44, 340, "#2d3436", hand=False)


def prop_clock(ctx, t, text):
    toon(ctx, lambda: ctx.arc(0, 0, 380, 0, TAU), "#c7a27c", LW)
    toon(ctx, lambda: ctx.arc(0, 0, 320, 0, TAU), "#fdf6e3", LW)
    rgba(ctx, "#2d3436")
    for k in range(12):
        a = k / 12 * TAU
        ctx.arc(math.cos(a) * 270, math.sin(a) * 270, 14 if k % 3 == 0 else 8, 0, TAU)
        ctx.fill()
    ctx.set_line_width(22)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(0, 0)
    ctx.line_to(150, 0)
    ctx.stroke()
    ctx.set_line_width(14)
    jit = math.sin(t * 30) * 0.02 if (t % 2) < 0.3 else 0
    ctx.move_to(0, 0)
    ctx.line_to(math.sin(jit) * 230, -math.cos(jit) * 230)
    ctx.stroke()
    toon(ctx, lambda: ctx.arc(0, 0, 26, 0, TAU), "#2d3436", 6, shadow=0)


def prop_hat(ctx, t, text):
    toon(ctx, lambda: ellipse(ctx, 0, 120, 400, 90), "#4f535a", LW)
    toon(ctx, lambda: (ctx.move_to(-240, 120), ctx.curve_to(-260, -240, 260, -240, 240, 120), ctx.close_path()),
         "#5d6168", LW)
    rgba(ctx, "#2d2f33")
    ctx.rectangle(-242, 40, 484, 60)
    ctx.fill()


def prop_eyes_dark(ctx, t, text):
    rgba(ctx, "#000000", 0.85)
    ctx.paint()
    blink = (t % 3.0) > 2.82
    for sx in (-140, 140):
        radial_glow(ctx, sx, 0, 170, "#ffd166", 0.55)
        rgba(ctx, "#fff3c4")
        ellipse(ctx, sx, 0, 80, 6 if blink else 34)
        ctx.fill()


def prop_suitcase(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -360, -220, 720, 470, 50), "#8c5a3c", LW)
    toon(ctx, lambda: rrect(ctx, -110, -300, 220, 100, 30), "#4a2f20", LW)
    rgba(ctx, "#d4a373")
    ctx.rectangle(-360, -10, 720, 40)
    ctx.fill()
    for sx in (-240, 240):
        toon(ctx, lambda sx=sx: rrect(ctx, sx - 34, -40, 68, 100, 12), "#e9c46a", LW * 0.6, shadow=0)
    toon(ctx, lambda: rrect(ctx, 60, 80, 220, 120, 10), "#f6ecd2", LW * 0.5, shadow=0)
    plain_text(ctx, "T.V.", 170, 158, 50, "#3a2a1e", font="Comic Sans MS")


def prop_newspaper(ctx, t, text):
    ctx.rotate(-0.05)
    toon(ctx, lambda: rrect(ctx, -380, -480, 760, 960, 6), "#efeae0", LW, shadow=0.05)
    plain_text(ctx, _city_paper(), 0, -380, 52, "#1b1b1b")
    rgba(ctx, "#1b1b1b")
    ctx.rectangle(-340, -350, 680, 6)
    ctx.fill()
    _paper_text(ctx, text or "Casa 17 continua fechada", -250, 50, 660, "#1b1b1b", hand=False)
    rgba(ctx, "#9a9a9a")
    ctx.rectangle(-340, -60, 320, 260)
    ctx.fill()
    for y in range(-50, 420, 34):
        rgba(ctx, "#bbbbbb")
        ctx.rectangle(20 if y < 210 else -340, y, 320 if y < 210 else 680, 14)
        ctx.fill()


def prop_wallet(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -340, -220, 680, 440, 40), "#6b4226", LW)
    toon(ctx, lambda: rrect(ctx, -300, -300, 400, 220, 12), "#7bc67e", LW * 0.6, shadow=0)
    plain_text(ctx, text or "R$ 340", -100, -160, 60, "#1e5631")
    for k in range(3):
        toon(ctx, lambda k=k: ctx.arc(120 + k * 70, 150 - k * 20, 50, 0, TAU), "#f2c14e", LW * 0.6)


def prop_map(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -400, -300, 800, 600, 8), "#f1e3b8", LW, shadow=0.05)
    rgba(ctx, "#a8cf8e")
    ellipse(ctx, -150, -60, 160, 120)
    ctx.fill()
    rgba(ctx, "#8ecae6")
    ellipse(ctx, 200, 140, 120, 70)
    ctx.fill()
    rgba(ctx, "#b5838d")
    ctx.set_line_width(14)
    ctx.move_to(-380, 60)
    ctx.line_to(380, 60)
    ctx.move_to(0, -280)
    ctx.line_to(0, 280)
    ctx.stroke()
    rgba(ctx, "#d62828")
    ctx.set_line_width(10)
    ctx.move_to(180, -170)
    ctx.line_to(240, -110)
    ctx.move_to(240, -170)
    ctx.line_to(180, -110)
    ctx.stroke()
    plain_text(ctx, text or _city().upper(), 0, 260, 44, "#5a4a3a", font="Comic Sans MS")


def prop_generic(ctx, t, text):
    toon(ctx, lambda: rrect(ctx, -300, -300, 600, 600, 60), "#f2c14e", LW)
    if text:
        _paper_text(ctx, text, 0, 60, 500, "#2b2b2b", hand=False)


PROPS = {
    "key": prop_key, "letter": prop_letter, "note": prop_note, "photo": prop_photo,
    "house_number": prop_house_number, "door": prop_door, "cake": prop_cake, "phone": prop_phone,
    "clock": prop_clock, "hat": prop_hat, "eyes_dark": prop_eyes_dark, "suitcase": prop_suitcase,
    "newspaper": prop_newspaper, "wallet": prop_wallet, "map": prop_map,
}


def _city():
    try:
        from .. import db
        return db.get_state("city_name") or "Valmira"
    except Exception:  # noqa: BLE001
        return "Valmira"


def _city_paper():
    return f"GAZETA DE {_city().upper()}"[:26]
