"""Primitivas de desenho vetorial (Cairo) no estilo cartoon: contornos, cel-shading, gradientes."""
import math
import random

import cairo

TAU = math.tau


from functools import lru_cache


@lru_cache(maxsize=4096)
def _hex(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hexrgb(h):
    if isinstance(h, (tuple, list)):
        return tuple(h[:3])
    return _hex(h)


# ---------- color grading aplicado às cores (rápido: por chamada de desenho, não por pixel) ----------
_GRADE = None  # (amb_rgb, amb_k, desat, tint_rgb, tint_k)


def set_grade(ambient=("#ffffff", 0.0), desat=0.0, tint=("#ffffff", 0.0)):
    global _GRADE
    amb_c, amb_k = ambient
    t_c, t_k = tint
    if amb_k <= 0 and desat <= 0 and t_k <= 0:
        _GRADE = None
    else:
        _GRADE = (_hex(amb_c) if isinstance(amb_c, str) else amb_c, amb_k, desat,
                  _hex(t_c) if isinstance(t_c, str) else t_c, t_k)


def clear_grade():
    global _GRADE
    _GRADE = None


def _softlight(a, b):
    if b <= 0.5:
        return a - (1 - 2 * b) * a * (1 - a)
    d = ((16 * a - 12) * a + 4) * a if a <= 0.25 else math.sqrt(a)
    return a + (2 * b - 1) * (d - a)


def graded(c):
    r, g, b = hexrgb(c)
    if _GRADE is None:
        return r, g, b
    amb, ak, ds, tc, tk = _GRADE
    if ak > 0:
        r, g, b = r * (1 - ak + ak * amb[0]), g * (1 - ak + ak * amb[1]), b * (1 - ak + ak * amb[2])
    if ds > 0:
        l = 0.3 * r + 0.59 * g + 0.11 * b
        r, g, b = r + (l - r) * ds, g + (l - g) * ds, b + (l - b) * ds
    if tk > 0:
        r = r + (_softlight(r, tc[0]) - r) * tk
        g = g + (_softlight(g, tc[1]) - g) * tk
        b = b + (_softlight(b, tc[2]) - b) * tk
    return r, g, b


def stop(grad, off, c, a=1.0):
    r, g, b = graded(c)
    grad.add_color_stop_rgba(off, r, g, b, a)


def mix(a, b, t):
    a, b = hexrgb(a), hexrgb(b)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade(c, f):
    """f<0 escurece, f>0 clareia."""
    c = hexrgb(c)
    return mix(c, (0, 0, 0), -f) if f < 0 else mix(c, (1, 1, 1), f)


def outline_of(c):
    r, g, b = hexrgb(c)
    return (r * 0.28, g * 0.24, b * 0.30)


def rgba(ctx, c, a=1.0):
    r, g, b = graded(c)
    ctx.set_source_rgba(r, g, b, a)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_out_back(t, s=1.70158):
    t = max(0.0, min(1.0, t)) - 1
    return t * t * ((s + 1) * t + s) + 1


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def lerp(a, b, t):
    return a + (b - a) * t


def noise1(t, seed=0):
    """Ruído suave 1D (soma de senos) — para câmara à mão, respiração, etc."""
    s = seed * 1.618
    return (math.sin(t * 1.3 + s) * 0.5 + math.sin(t * 2.7 + s * 2.1) * 0.3 + math.sin(t * 5.9 + s * 3.7) * 0.2)


# ---------- formas ----------
def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -TAU / 4, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, TAU / 4)
    ctx.arc(x + r, y + h - r, r, TAU / 4, TAU / 2)
    ctx.arc(x + r, y + r, r, TAU / 2, TAU * 3 / 4)
    ctx.close_path()


def ellipse(ctx, cx, cy, rx, ry, a0=0, a1=TAU):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(max(rx, 1e-3), max(ry, 1e-3))
    ctx.new_sub_path()
    ctx.arc(0, 0, 1, a0, a1)
    ctx.restore()


def poly(ctx, pts, close=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if close:
        ctx.close_path()


def smooth_poly(ctx, pts, close=True, k=0.5):
    """Curva suave (Catmull-Rom → Bézier) a passar pelos pontos."""
    n = len(pts)
    if n < 3:
        poly(ctx, pts, close)
        return
    P = pts + pts[:3] if close else [pts[0]] + pts + [pts[-1]]
    ctx.move_to(*P[1] if close else pts[0])
    rng = range(1, n + 1) if close else range(1, n)
    for i in rng:
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) * k / 3, p1[1] + (p2[1] - p0[1]) * k / 3)
        c2 = (p2[0] - (p3[0] - p1[0]) * k / 3, p2[1] - (p3[1] - p1[1]) * k / 3)
        ctx.curve_to(*c1, *c2, *p2)
    if close:
        ctx.close_path()


def fill_stroke(ctx, fill, line=None, lw=6, alpha=1.0, line_alpha=1.0):
    if fill is not None:
        rgba(ctx, fill, alpha)
        if line is not None and lw > 0:
            ctx.fill_preserve()
        else:
            ctx.fill()
    if line is not None and lw > 0:
        rgba(ctx, line, line_alpha)
        ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()
    ctx.new_path()


def toon(ctx, path_fn, color, lw, light=(-0.6, -0.8), shadow=0.18, hilite=0.12, line=None):
    """Preenche uma forma com cel-shading (sombra dura + brilho suave) e contorno. Um único clip por forma."""
    path_fn()
    x0, y0, x1, y1 = ctx.fill_extents()
    w, h = x1 - x0, y1 - y0
    rgba(ctx, color)
    if (shadow or hilite) and w > 0:
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        if shadow:
            rgba(ctx, shade(color, -shadow), 1)
            ctx.rectangle(x0, y0, w, h)
            ellipse(ctx, x0 + w * (0.5 - light[0] * 0.55) + w * 0.35, y0 + h * (0.5 - light[1] * 0.5) + h * 0.3,
                    w * 0.75, h * 0.8)
            ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            ctx.fill()
            ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
        if hilite:
            rgba(ctx, shade(color, 0.55), min(0.5, hilite * 1.6))
            ellipse(ctx, x0 + w * 0.32, y0 + h * 0.24, w * 0.22, h * 0.14)
            ctx.fill()
        ctx.restore()
    else:
        ctx.fill()
    path_fn()
    rgba(ctx, line or outline_of(color))
    ctx.set_line_width(lw)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()


def vgrad(ctx, x, y, w, h, stops):
    g = cairo.LinearGradient(x, y, x, y + h)
    for off, c, *a in stops:
        stop(g, off, c, a[0] if a else 1)
    ctx.set_source(g)
    ctx.rectangle(x, y, w, h)
    ctx.fill()


def radial_glow(ctx, cx, cy, r, color, alpha=0.6):
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
    stop(g, 0, color, alpha)
    stop(g, 0.4, color, alpha * 0.35)
    stop(g, 1, color, 0)
    ctx.set_source(g)
    ctx.arc(cx, cy, r, 0, TAU)
    ctx.fill()


def soft_shadow(ctx, cx, cy, rx, ry, alpha=0.35):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    g.add_color_stop_rgba(0, 0, 0, 0.05, alpha)
    g.add_color_stop_rgba(0.6, 0, 0, 0.05, alpha * 0.6)
    g.add_color_stop_rgba(1, 0, 0, 0.05, 0)
    ctx.set_source(g)
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.fill()
    ctx.restore()


# ---------- texto ----------
def text_outline(ctx, text, x, y, size, font="Arial Black", fill="#ffffff", line="#000000", lw=None,
                 align="center", bold=True, alpha=1.0, shadow=True):
    ctx.save()
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    if align == "center":
        tx = x - ext.x_advance / 2
    elif align == "right":
        tx = x - ext.x_advance
    else:
        tx = x
    ty = y
    lw = lw if lw is not None else size * 0.16
    if shadow:
        ctx.move_to(tx + size * 0.04, ty + size * 0.07)
        ctx.text_path(text)
        ctx.set_source_rgba(0, 0, 0, 0.45 * alpha)
        ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
        ctx.fill()
    ctx.move_to(tx, ty)
    ctx.text_path(text)
    rgba(ctx, line, alpha)
    ctx.set_line_width(lw)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    rgba(ctx, fill, alpha)
    ctx.fill()
    ctx.restore()
    return ext.x_advance


def text_width(ctx, text, size, font="Arial Black", bold=True):
    ctx.save()
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    w = ctx.text_extents(text).x_advance
    ctx.restore()
    return w


def plain_text(ctx, text, x, y, size, color, font="Arial Black", align="center", alpha=1.0, bold=True):
    ctx.save()
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    tx = x - ext.x_advance / 2 if align == "center" else (x - ext.x_advance if align == "right" else x)
    ctx.move_to(tx, y)
    rgba(ctx, color, alpha)
    ctx.show_text(text)
    ctx.restore()


def rng(seed):
    return random.Random(seed)
