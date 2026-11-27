"""Motor de animação: câmara virtual, ações dos personagens, ambiente, grading, transições e legendas.

Recebe uma *timeline* (lista de planos com tempos absolutos) e produz frames 1080x1920.
"""
import math
import subprocess
import zlib

import cairo

from ..config import FPS, H, W
from .characters import Rig
from .gfx import (TAU, clear_grade, set_grade, ease, ease_in_out_cubic, ease_out_back, hexrgb, lerp, noise1, radial_glow, rgba, rrect,
                  text_outline, text_width)
from .props import draw_prop
from .scenery import AMBIENT, FLOOR_Y, X0, X1, Painter, draw_cloud

CHAR_H = 640.0  # altura base de um adulto no mundo

SHOT_ZOOM = {"wide": 1.12, "two_shot": 1.45, "medium": 1.75, "close": 3.0, "extreme_close": 4.4}

MOOD_GRADE = {
    #            tint (soft light)   alpha  desat  vignette
    "mystery":   ("#3a6ea5",         0.35,  0.15,  0.55),
    "suspense":  ("#2b2d42",         0.35,  0.35,  0.70),
    "tense":     ("#6d2e46",         0.25,  0.25,  0.60),
    "warm":      ("#ffb347",         0.30,  0.0,   0.30),
    "happy":     ("#ffd166",         0.25,  0.0,   0.25),
    "funny":     ("#ffe08a",         0.20,  0.0,   0.22),
    "sad":       ("#5c6f8a",         0.35,  0.50,  0.50),
    "neutral":   ("#ffffff",         0.0,   0.0,   0.32),
    "hope":      ("#ffcf99",         0.30,  0.0,   0.30),
}

SUB_DEFAULTS = {"size": 92, "color": "#ffffff", "highlight": "#ffd60a", "outline": "#000000", "y": 1300,
                "max_words": 3, "max_chars": 18, "uppercase": True, "font": "Arial Black", "enabled": True}


def _seed(s):
    return zlib.crc32(str(s).encode()) % 1000


# =====================================================================================
class Engine:
    def __init__(self, timeline, characters, locations, envelope=None, words=None, sub_settings=None,
                 overlays=None, fps=FPS):
        self.fps = fps
        self.tl = timeline
        self.rigs = {cid: Rig(c["appearance"]) for cid, c in characters.items()}
        self.locs = locations
        self.env = envelope or []
        self.words = words or []
        self.subs = dict(SUB_DEFAULTS)
        self.subs.update(sub_settings or {})
        self.overlays = overlays or {}
        self.duration = timeline[-1]["start"] + timeline[-1]["dur"] if timeline else 0
        self._cache = {}
        self._chunks = build_chunks(self.words, self.subs)
        self._vignette = {}

    # -------------------------------------------------------------- utilidades
    def shot_at(self, t):
        for i, s in enumerate(self.tl):
            if s["start"] <= t < s["start"] + s["dur"]:
                return i
        return len(self.tl) - 1

    def env_at(self, t):
        if not self.env:
            return 0.0
        i = int(t * FPS)  # o envelope é sempre calculado a 30 fps
        return self.env[i] if 0 <= i < len(self.env) else 0.0

    # -------------------------------------------------------------- câmara
    def char_world(self, shot, cid, tau):
        for c in shot.get("cast", []):
            if c["id"] == cid:
                x, _ = self.char_xy(shot, c, tau)
                rig = self.rigs.get(cid)
                h = CHAR_H * (rig.bscale if rig else 1)
                head_y = FLOOR_Y - h * 0.80
                return x, head_y, h
        return None

    def camera(self, shot, tau):
        cam = shot.get("camera", {})
        kind = cam.get("type", "wide")
        move = cam.get("move", "static")
        d = max(shot["dur"], 0.01)
        u = ease_in_out_cubic(tau / d)
        z = SHOT_ZOOM.get(kind, 1.12)
        cx, cy = 540.0, 1150.0
        focus = cam.get("focus")
        if kind == "two_shot" and len(shot.get("cast", [])) >= 2:
            xs = [self.char_xy(shot, c, tau)[0] for c in shot["cast"][:2]]
            cx = sum(xs) / 2
            cy = FLOOR_Y - 380
        elif focus and kind != "wide":
            fw = self.char_world(shot, focus, tau)
            if fw:
                fx, head_y, h = fw
                cx = fx
                cy = {"medium": head_y + h * 0.22, "close": head_y + h * 0.09,
                      "extreme_close": head_y - h * 0.01}.get(kind, head_y + h * 0.2)
        elif kind == "wide":
            cy = 1100.0
        elif kind != "wide":
            cy = FLOOR_Y - 420
        zm, dx, dy = 1.0, 0.0, 0.0
        if move == "push_in":
            zm = lerp(1.0, 1.14, u)
        elif move == "pull_out":
            zm = lerp(1.14, 1.0, u)
        elif move == "pan_left":
            dx = lerp(70, -70, u) / z * 1.6
        elif move == "pan_right":
            dx = lerp(-70, 70, u) / z * 1.6
        elif move == "tilt_up":
            dy = lerp(160, -60, u) / z * 1.5
        elif move == "tilt_down":
            dy = lerp(-160, 40, u) / z * 1.5
        elif move == "zoom_punch":
            p = ease_out_back(min(1, tau / 0.35), 2.2)
            zm = lerp(0.86, 1.0, p) * lerp(1.0, 1.06, u)
        elif move == "slow_zoom":
            zm = lerp(1.0, 1.25, u)
        else:
            zm = lerp(1.0, 1.035, u)
        sh = 2.5 + (9 if move == "shake" else 0)
        T = shot["start"] + tau
        dx += noise1(T * 0.9, 1) * sh / z
        dy += noise1(T * 0.8, 2) * sh / z
        z = z * zm
        cx, cy = cx + dx, cy + dy
        # limitar ao mundo
        hw, hh = W / 2 / z, H / 2 / z
        cx = min(max(cx, X0 + hw), X1 - hw)
        cy = min(max(cy, hh), 1920 - hh)
        return cx, cy, z

    # -------------------------------------------------------------- personagens
    def char_xy(self, shot, c, tau):
        x = c.get("x", 0.5)
        x = x * 1080 if x <= 1.5 else x
        act = c.get("action", "idle")
        if act in ("walk_in", "run_in"):
            frm = c.get("from", "left")
            sx = -260 if frm == "left" else 1340
            dur = 1.7 if act == "walk_in" else 1.0
            k = ease(min(1, tau / dur))
            x = lerp(sx, x, k)
        elif act in ("walk_out", "run_out"):
            to = c.get("to", "right")
            ex = 1380 if to == "right" else -300
            st = c.get("delay", max(0, shot["dur"] - 2.0))
            k = ease(max(0, min(1, (tau - st) / 1.8)))
            x = lerp(x, ex, k)
        elif act == "walk":
            to = c.get("to", "right")
            span = 240
            x = x + lerp(-span, span, tau / max(shot["dur"], 0.1)) * (1 if to == "right" else -1)
        return x, FLOOR_Y

    def char_pose(self, shot, c, tau, T):
        cid = c["id"]
        sd = _seed(cid)
        act = c.get("action", "idle")
        expr = c.get("expression", "neutral")
        if c.get("expression_to") and tau >= c.get("at", 0.5) * shot["dur"]:
            expr = c["expression_to"]
        p = {"expression": expr, "hold": c.get("hold")}
        facing = c.get("facing", "front")
        base_turn = {"left": -0.4, "right": 0.4, "front": 0.0}.get(facing, 0.0)
        # respirar + balanço
        br = math.sin(T * TAU / 3.4 + sd)
        p["squash"] = 1 + br * 0.008
        p["head_dy"] = br * 4
        p["tilt"] = noise1(T * 0.5, sd) * 0.03
        p["arm_l"] = (0.10 + br * 0.02, 0.18)
        p["arm_r"] = (0.10 - br * 0.02, 0.18)
        p["turn"] = base_turn + noise1(T * 0.3, sd + 3) * 0.05
        # pestanejar
        p["blink"] = blink_at(T, sd)
        # falar
        speaking = shot.get("speaker") == cid
        if speaking:
            e = self.env_at(T)
            p["mouth_open"] = min(1.0, e * 1.35)
            p["head_dy"] += -e * 10
            p["tilt"] += math.sin(T * 3.1 + sd) * 0.03 * e
            if c.get("gesture", True) and act == "idle":
                g = max(0, math.sin(T * 1.3 + sd))
                p["arm_r"] = (0.1 + g * 0.55, 0.2 + g * 1.0)
        else:
            sp = shot.get("speaker")
            if sp and sp != cid:
                sw = self.char_world(shot, sp, tau)
                mx = self.char_xy(shot, c, tau)[0]
                if sw:
                    dirn = 1 if sw[0] > mx else -1
                    p["look"] = (dirn * 0.8, 0)
                    p["turn"] = base_turn * 0.4 + dirn * 0.25
        hold = c.get("hold")
        if hold == "suitcase":
            p["arm_r"] = (0.08, 0.05)
        elif hold in ("key", "letter", "note", "phone", "cup", "map", "cake"):
            p["arm_r"] = (0.65, 1.45)
        # ações
        if act in ("walk_in", "walk_out", "walk", "run_in", "run_out"):
            moving = True
            if act == "walk_in":
                moving = tau < 1.7
            elif act == "run_in":
                moving = tau < 1.0
            elif act in ("walk_out", "run_out"):
                st = c.get("delay", max(0, shot["dur"] - 2.0))
                moving = st <= tau <= st + 1.8
            if moving:
                fast = act.startswith("run")
                f = 3.0 if fast else 2.0
                ph = T * TAU * f / 2
                amp = 0.42 if fast else 0.30
                p["leg_l"] = math.sin(ph) * amp
                p["leg_r"] = -math.sin(ph) * amp
                p["dy"] = -abs(math.sin(ph)) * (22 if fast else 12)
                if hold != "suitcase":
                    p["arm_l"] = (0.15 + math.sin(ph) * 0.35, 0.3)
                    p["arm_r"] = (0.15 - math.sin(ph) * 0.35, 0.3)
                direction = 1 if (c.get("from", "left") == "left" if act.endswith("_in") else
                                  c.get("to", "right") == "right") else -1
                p["turn"] = 0.55 * direction
                p["lean"] = 0.08 * direction * (2 if fast else 1)
        elif act == "wave":
            p["arm_r"] = (2.55, 0.35 + math.sin(T * 9) * 0.35)
            if expr == "neutral":
                p["expression"] = "happy"
        elif act == "point":
            k = ease(min(1, tau / 0.4))
            p["arm_r"] = (lerp(0.1, 1.75, k), 0.05)
            p["turn"] = base_turn + 0.3
        elif act == "knock":
            p["arm_r"] = (1.25, 1.1 + max(0, math.sin(T * 14)) * 0.5)
            p["turn"] = 0.6
        elif act == "look_around":
            p["turn"] = math.sin(tau * 1.6) * 0.7
            p["look"] = (math.sin(tau * 1.6) * 1.0, -0.2)
        elif act == "nod":
            p["tilt"] += 0
            p["head_dy"] += max(0, math.sin(tau * 7)) * 14
        elif act == "shake_head":
            p["turn"] = base_turn + math.sin(tau * 9) * 0.3 * max(0, 1 - tau / 1.6)
        elif act == "shrug":
            k = ease(min(1, tau / 0.35)) * (1 - ease(max(0, (tau - 1.4) / 0.4)))
            p["arm_l"] = (lerp(0.1, 0.9, k), lerp(0.18, -1.3, k))
            p["arm_r"] = (lerp(0.1, 0.9, k), lerp(0.18, -1.3, k))
            p["tilt"] += 0.1 * k
        elif act == "jump":
            k = min(1, tau / 0.55)
            p["dy"] = -math.sin(k * math.pi) * 90
            p["squash"] = 1 + math.sin(k * math.pi) * 0.06 - (0.08 if tau < 0.08 else 0)
            p["arm_l"] = (lerp(1.6, 0.2, k), 0.4)
            p["arm_r"] = (lerp(1.6, 0.2, k), 0.4)
        elif act == "think":
            p["arm_r"] = (0.55, 2.55)
            p["look"] = (0.4, -0.8)
            p["tilt"] += 0.08
        elif act == "shiver" or act == "scared":
            p["dy"] = math.sin(T * 60) * 2.5
            p["tilt"] += math.sin(T * 47) * 0.015
            p["arm_l"] = (0.5, 2.2)
            p["arm_r"] = (0.5, 2.2)
        elif act == "give":
            k = ease(min(1, tau / 0.6))
            p["arm_r"] = (lerp(0.1, 1.35, k), lerp(0.2, 0.3, k))
        elif act == "hands_hips":
            p["arm_l"] = (0.65, -1.9)
            p["arm_r"] = (0.65, -1.9)
        elif act == "cross_arms":
            p["arm_l"] = (0.35, 2.4)
            p["arm_r"] = (0.35, 2.4)
        elif act == "laugh":
            p["expression"] = "joy"
            p["head_dy"] += abs(math.sin(T * 10)) * 10
            p["mouth_open"] = 0.5 + abs(math.sin(T * 10)) * 0.3
        elif act == "sigh":
            p["expression"] = expr if expr != "neutral" else "tired"
            p["head_dy"] += ease(min(1, tau / 1.0)) * 12
        if c.get("sweat"):
            p["sweat"] = True
        if c.get("tear"):
            p["tear"] = True
        if c.get("look"):
            p["look"] = tuple(c["look"])
        if c.get("turn") is not None:
            p["turn"] = c["turn"]
        return p

    # -------------------------------------------------------------- cenário em cache
    def _layer_cache(self, si, shot, layer):
        key = (si, layer)
        if key in self._cache:
            return self._cache[key]
        if len(self._cache) > 6:
            self._cache.clear()
        loc = self.locs.get(shot["location"]) or next(iter(self.locs.values()))
        cam_kind = shot.get("camera", {}).get("type", "wide")
        par = 0.55 if layer == "far" else 1.0
        xs, ys, zs = [], [], []
        base = self.camera(shot, 0)
        for k in range(9):
            tau = shot["dur"] * k / 8
            cx, cy, z = self.camera(shot, tau)
            if layer == "far":
                cx = base[0] + (cx - base[0]) * par
            hw, hh = W / 2 / z, H / 2 / z
            xs += [cx - hw, cx + hw]
            ys += [cy - hh, cy + hh]
            zs.append(z)
        pad = 30
        rx0, rx1 = max(X0, min(xs) - pad), min(X1, max(xs) + pad)
        ry0, ry1 = max(0, min(ys) - pad), min(1920, max(ys) + pad)
        s = max(zs)
        if cam_kind in ("close", "extreme_close") or shot.get("blur_bg"):
            s *= 0.33  # profundidade de campo: fundo desfocado
        s = min(s, 2.2)
        wpx, hpx = max(2, int((rx1 - rx0) * s)), max(2, int((ry1 - ry0) * s))
        fmt = cairo.FORMAT_RGB24 if layer == "far" else cairo.FORMAT_ARGB32
        surf = cairo.ImageSurface(fmt, wpx, hpx)
        ctx = cairo.Context(surf)
        ctx.scale(s, s)
        ctx.translate(-rx0, -ry0)
        Painter(ctx, loc["layout"], shot.get("time", "day"), seed=_seed(shot["location"])).paint(layer)
        surf.flush()
        self._cache[key] = (surf, rx0, ry0, s, base)
        return self._cache[key]

    # -------------------------------------------------------------- frame
    def render(self, t, ctx=None, surface=None):
        if surface is None:
            surface = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        ctx = cairo.Context(surface)
        ctx.set_tolerance(0.3)
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        si = self.shot_at(t)
        shot = self.tl[si]
        self._draw_shot(ctx, si, shot, t)
        # transições
        tr = shot.get("transition", "cut")
        tau = t - shot["start"]
        if si > 0 and tr != "cut":
            prev = self.tl[si - 1]
            D = {"fade": 0.4, "flash": 0.3, "whip": 0.28, "dip": 0.5}.get(tr, 0.3)
            if tau < D:
                u = tau / D
                if tr == "fade":
                    tmp = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
                    tc = cairo.Context(tmp)
                    tc.set_tolerance(0.3)
                    self._draw_shot(tc, si - 1, prev, t)
                    ctx.set_source_surface(tmp, 0, 0)
                    ctx.paint_with_alpha(1 - ease(u))
                elif tr == "flash":
                    ctx.set_source_rgba(1, 1, 1, (1 - u) ** 2)
                    ctx.paint()
                elif tr == "dip":
                    ctx.set_source_rgba(0, 0, 0, (1 - u) ** 1.5)
                    ctx.paint()
                elif tr == "whip":
                    snap = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
                    sc = cairo.Context(snap)
                    sc.set_source_surface(surface, 0, 0)
                    sc.paint()
                    off = (1 - ease(u)) * 900
                    ctx.set_source_rgb(0, 0, 0)
                    ctx.paint()
                    for k in range(6):
                        ctx.set_source_surface(snap, off - k * 40 * (1 - u), 0)
                        ctx.paint_with_alpha(0.32)
        self._overlays(ctx, t)
        self._subtitles(ctx, t)
        return surface

    def _draw_shot(self, ctx, si, shot, t):
        set_grade(**self.grade_for(shot)[0])
        try:
            self._draw_shot_inner(ctx, si, shot, t)
        finally:
            clear_grade()

    def _draw_shot_inner(self, ctx, si, shot, t):
        tau = t - shot["start"]
        cx, cy, z = self.camera(shot, tau)
        prop = shot.get("prop")
        # fundo (2 camadas com paralaxe)
        far = self._layer_cache(si, shot, "far")
        mid = self._layer_cache(si, shot, "mid")
        for layer, (surf, rx0, ry0, s, base) in (("far", far), ("mid", mid)):
            ccx = base[0] + (cx - base[0]) * 0.55 if layer == "far" else cx
            ctx.save()
            ctx.translate(W / 2, H / 2)
            ctx.scale(z, z)
            ctx.translate(-ccx, -cy)
            if layer == "far":
                self._ambient(ctx, shot, t, far=True, pre=True)
            ctx.translate(rx0, ry0)
            ctx.scale(1 / s, 1 / s)
            ctx.set_source_surface(surf, 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
            ctx.paint()
            ctx.restore()
            if layer == "far":
                ctx.save()
                ctx.translate(W / 2, H / 2)
                ctx.scale(z, z)
                ctx.translate(-ccx, -cy)
                self._ambient(ctx, shot, t, far=True)
                ctx.restore()
        if prop:
            ctx.set_source_rgba(0.02, 0.02, 0.06, 0.45)
            ctx.rectangle(0, 0, W, H)
            ctx.fill()
            ctx.save()
            ctx.translate(W / 2, H * 0.47)
            k = ease_out_back(min(1, tau / 0.5), 1.4)
            sc = (0.75 + 0.25 * k) * (1 + tau * 0.025)
            ctx.scale(sc, sc)
            draw_prop(ctx, prop, tau, shot.get("prop_text"))
            ctx.restore()
        else:
            ctx.save()
            ctx.translate(W / 2, H / 2)
            ctx.scale(z, z)
            ctx.translate(-cx, -cy)
            cast = sorted(shot.get("cast", []), key=lambda c: (c.get("z", 0), c.get("x", 0.5)))
            for c in cast:
                rig = self.rigs.get(c["id"])
                if rig is None:
                    continue
                x, y = self.char_xy(shot, c, tau)
                pose = self.char_pose(shot, c, tau, t)
                zf = 1 - c.get("z", 0) * 0.12
                rig.draw(ctx, x, y - c.get("z", 0) * 30, CHAR_H * zf, pose)
            self._ambient(ctx, shot, t, far=False)
            ctx.restore()
        self._grade(ctx, shot, t)

    # -------------------------------------------------------------- ambiente
    def _ambient(self, ctx, shot, t, far=False, pre=False):
        loc = self.locs.get(shot["location"], {})
        amb = loc.get("layout", {}).get("ambient", [])
        time = shot.get("time", "day")
        if pre:
            return
        if far:
            if "clouds" in amb:
                for k in range(4):
                    sp = 12 + k * 5
                    x = ((k * 520 + t * sp) % 2200) - 600
                    draw_cloud(ctx, x, 230 + k * 140, 0.8 + 0.25 * (k % 2), time)
            if "birds" in amb and time != "night":
                for k in range(3):
                    x = ((t * 70 + k * 120) % 1900) - 400
                    y = 520 + k * 40 + math.sin(t * 2 + k) * 20
                    flap = math.sin(t * 12 + k * 2) * 14
                    ctx.set_source_rgba(0.15, 0.15, 0.2, 0.8)
                    ctx.set_line_width(5)
                    ctx.move_to(x - 22, y - flap)
                    ctx.curve_to(x - 14, y - 6, x - 6, y - 4, x, y)
                    ctx.curve_to(x + 6, y - 4, x + 14, y - 6, x + 22, y - flap)
                    ctx.stroke()
            return
        if "leaves" in amb or "petals" in amb:
            col = "#f4a6c1" if "petals" in amb else "#e9a23b"
            for k in range(10):
                ph = k * 0.37
                period = 7 + (k % 3)
                u = ((t + ph * period) % period) / period
                x = (k * 137) % 1300 - 100 + math.sin(t * 1.4 + k) * 60
                y = -50 + u * 1900
                rgba(ctx, col, 0.85)
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(t * 2 + k)
                ctx.scale(1, 0.5 + 0.5 * abs(math.sin(t * 3 + k)))
                ctx.arc(0, 0, 11, 0, TAU)
                ctx.fill()
                ctx.restore()
        if "dust" in amb:
            for k in range(26):
                x = (k * 173) % 1200 - 60 + math.sin(t * 0.4 + k) * 40
                y = (k * 311) % 1500 + 200 + math.sin(t * 0.3 + k * 2) * 50
                a = 0.25 + 0.25 * math.sin(t * 1.5 + k)
                ctx.set_source_rgba(1, 0.95, 0.8, max(0, a))
                ctx.arc(x, y, 3 + (k % 3), 0, TAU)
                ctx.fill()
        if "fireflies" in amb:
            for k in range(14):
                x = (k * 211) % 1100 + math.sin(t * 0.7 + k) * 60
                y = 900 + (k * 97) % 700 + math.cos(t * 0.6 + k) * 40
                a = max(0, math.sin(t * 2.2 + k * 1.3))
                radial_glow(ctx, x, y, 34, "#fff59d", 0.8 * a)
        if "steam" in amb and shot.get("camera", {}).get("type", "wide") in ("wide", "two_shot"):
            for k in range(3):
                u = ((t * 0.5 + k / 3) % 1)
                x0, y0 = 640 + k * 30, 1280
                ctx.set_source_rgba(1, 1, 1, (1 - u) * 0.35)
                ctx.set_line_width(12)
                ctx.move_to(x0, y0 - u * 260)
                ctx.curve_to(x0 + 30, y0 - 60 - u * 260, x0 - 30, y0 - 120 - u * 260, x0, y0 - 180 - u * 260)
                ctx.stroke()
        if "water" in amb and shot.get("camera", {}).get("type", "wide") in ("wide", "two_shot"):
            for k in range(16):
                u = ((t * 1.1 + k / 16) % 1)
                ang = (k / 16 - 0.5) * 2.2
                x = 540 + math.sin(ang) * 230 * u
                y = FLOOR_Y - 380 - math.sin(u * math.pi) * 120 + u * 300
                ctx.set_source_rgba(0.8, 0.93, 1, 0.8 * (1 - u))
                ctx.arc(x, y, 7, 0, TAU)
                ctx.fill()
        if "cars" in amb:
            u = (t % 9) / 9
            from .scenery import Painter as _P
            p = _P(ctx, {}, time)
            p.el_car({"x": lerp(-500, 1600, u), "color": "#457b9d", "dy": 300, "dir": 1})
        if "rain" in amb:
            ctx.set_source_rgba(0.75, 0.85, 1, 0.45)
            ctx.set_line_width(3)
            for k in range(90):
                x = (k * 97 + t * 200) % 1500 - 200
                y = (k * 211 + t * 1500) % 2000 - 50
                ctx.move_to(x, y)
                ctx.line_to(x - 12, y + 50)
            ctx.stroke()

    # -------------------------------------------------------------- grading
    def grade_for(self, shot):
        time = shot.get("time", "day")
        amb = AMBIENT.get(time, ("#ffffff", 0))
        tint, ta, desat, vig = MOOD_GRADE.get(shot.get("mood", "neutral"), MOOD_GRADE["neutral"])
        layout = self.locs.get(shot.get("location"), {}).get("layout", {})
        if layout.get("ground") == "interior" and amb[1] > 0:
            # interiores têm luz própria: a noite escurece bem menos (senão as personagens desaparecem)
            amb = (amb[0], amb[1] * 0.4)
            vig = min(vig, 0.5)
        return {"ambient": amb, "desat": desat, "tint": (tint, ta)}, vig

    def _grade(self, ctx, shot, t):
        _, vig = self.grade_for(shot)
        if "flicker" in self.locs.get(shot["location"], {}).get("layout", {}).get("ambient", []):
            f = max(0, noise1(t * 6, 9)) * 0.12
            ctx.set_source_rgba(0, 0, 0, f)
            ctx.paint()
        ctx.set_source_surface(self._vig(vig), 0, 0)
        ctx.paint()

    def _vig(self, strength):
        key = round(strength, 2)
        if key not in self._vignette:
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            c = cairo.Context(s)
            c.translate(W / 2, H / 2)
            c.scale(1, H / W)
            g = cairo.RadialGradient(0, 0, W * 0.38, 0, 0, W * 0.78)
            g.add_color_stop_rgba(0, 0, 0, 0, 0)
            g.add_color_stop_rgba(1, 0.02, 0.0, 0.05, strength)
            c.set_source(g)
            c.paint()
            self._vignette[key] = s
        return self._vignette[key]

    # -------------------------------------------------------------- textos sobrepostos
    def _overlays(self, ctx, t):
        ov = self.overlays
        if ov.get("episode_label") and t < 3.2:
            a = min(1, t / 0.3) * min(1, (3.2 - t) / 0.4)
            label = ov["episode_label"]
            w = text_width(ctx, label, 40) + 60
            ctx.save()
            rgba(ctx, "#000000", 0.55 * a)
            rrect(ctx, W / 2 - w / 2, 150, w, 70, 35)
            ctx.fill()
            text_outline(ctx, label, W / 2, 200, 40, fill="#ffd60a", lw=0, alpha=a, shadow=False)
            ctx.restore()
        end = ov.get("end_card")
        if end and t > self.duration - 2.6:
            u = (t - (self.duration - 2.6)) / 2.6
            a = min(1, u * 4)
            ctx.set_source_rgba(0, 0, 0, 0.35 * a)
            ctx.paint()
            sc = 0.9 + 0.1 * ease(min(1, u * 3))
            ctx.save()
            ctx.translate(W / 2, 760)
            ctx.scale(sc, sc)
            text_outline(ctx, end, 0, 0, 110, fill="#ffffff", alpha=a)
            if ov.get("end_sub"):
                text_outline(ctx, ov["end_sub"], 0, 110, 52, fill="#ffd60a", alpha=a)
            ctx.restore()

    def _subtitles(self, ctx, t):
        if not self.subs.get("enabled", True):
            return
        ch = None
        for c in self._chunks:
            if c["t0"] <= t < c["t1"]:
                ch = c
                break
        if not ch:
            return
        S = self.subs
        size = S["size"]
        words = ch["words"]
        # layout em 1–2 linhas
        sp = size * 0.28
        widths = [text_width(ctx, w["text"], size, S["font"]) for w in words]
        lines, cur, cw = [], [], 0
        for i, wv in enumerate(widths):
            if cur and cw + sp + wv > 940:
                lines.append(cur)
                cur, cw = [], 0
            cur.append(i)
            cw += wv + (sp if len(cur) > 1 else 0)
        if cur:
            lines.append(cur)
        y0 = S["y"] - (len(lines) - 1) * size * 0.6
        for li, ln in enumerate(lines):
            lw_ = sum(widths[i] for i in ln) + sp * (len(ln) - 1)
            x = W / 2 - lw_ / 2
            y = y0 + li * size * 1.18
            for i in ln:
                w = words[i]
                if t >= w["t0"]:
                    age = t - w["t0"]
                    pop = 1 + 0.18 * max(0, 1 - age / 0.12) if age < 0.12 else 1.0
                    active = w["t0"] <= t < w["t1"] + 0.05
                    col = S["highlight"] if w.get("emph") else S["color"]
                    ctx.save()
                    ctx.translate(x + widths[i] / 2, y - (6 if active else 0))
                    ctx.scale(pop, pop)
                    text_outline(ctx, w["text"], 0, 0, size, font=S["font"], fill=col, line=S["outline"],
                                 lw=size * 0.2)
                    ctx.restore()
                x += widths[i] + sp


# =====================================================================================
def blink_at(T, seed):
    period = 3.1 + (seed % 7) * 0.25
    ph = (T + seed * 0.37) % period
    if ph < 0.07:
        return ph / 0.07
    if ph < 0.15:
        return 1 - (ph - 0.07) / 0.08
    return 0.0


def build_chunks(words, S):
    """Agrupa palavras em blocos curtos (2–3 palavras) para legendas estilo TikTok."""
    chunks, cur = [], []
    maxw, maxc = S.get("max_words", 3), S.get("max_chars", 18)
    for w in words:
        txt = w["text"].upper() if S.get("uppercase", True) else w["text"]
        ww = dict(w, text=txt)
        cur_len = sum(len(x["text"]) + 1 for x in cur)
        if cur and (len(cur) >= maxw or cur_len + len(txt) > maxc or w["t0"] - cur[-1]["t1"] > 0.45):
            chunks.append(cur)
            cur = []
        cur.append(ww)
        if txt and txt[-1] in ".!?…":
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        t0 = c[0]["t0"]
        t1 = c[-1]["t1"] + 0.25
        if i + 1 < len(chunks):
            t1 = min(max(t1, c[-1]["t1"]), chunks[i + 1][0]["t0"])
        out.append({"t0": t0, "t1": t1, "words": c})
    return out


# =====================================================================================
def render_segment(args):
    """Worker (processo separado): renderiza frames [f0, f1) e codifica com FFmpeg."""
    (timeline, characters, locations, envelope, words, subs, overlays, f0, f1, out_path, fps, crf) = args
    eng = Engine(timeline, characters, locations, envelope, words, subs, overlays, fps)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-g", str(fps * 2), str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    for f in range(f0, f1):
        eng.render(f / fps, surface=surf)
        surf.flush()
        proc.stdin.write(bytes(surf.get_data()))
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg falhou no segmento {out_path}")
    return str(out_path)
