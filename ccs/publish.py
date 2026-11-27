"""Publicação: título, descrição, hashtags, capa, legendas .srt e exportação para TikTok / Shorts / Reels.

A publicação automática NÃO é feita aqui: exige contas e integrações oficiais (YouTube Data API, TikTok Content
Posting API, Instagram Graph API) autorizadas pelo utilizador. Este módulo prepara os ficheiros prontos a carregar.
"""
import json
import shutil
import subprocess

import cairo

from .config import H, W

PLATFORMS = {
    "tiktok": {"name": "TikTok", "max_s": 600, "title_max": 150},
    "shorts": {"name": "YouTube Shorts", "max_s": 180, "title_max": 100},
    "reels": {"name": "Instagram Reels", "max_s": 180, "title_max": 2200},
}

BASE_TAGS = ["#cartooncitystories", "#animação", "#historias", "#storytime", "#desenhoanimado", "#serie"]


def _series():
    from . import db
    name = db.get_state("series_title") or "Cartoon City Stories"
    base = db.get_state("hashtags") or (BASE_TAGS if name == "Cartoon City Stories" else
                                        ["#" + "".join(ch for ch in name.lower() if ch.isalnum()), "#animação",
                                         "#historias", "#storytime", "#desenhoanimado", "#serie"])
    return name, base


def ensure_publish_meta(ep):
    pub = ep.setdefault("publish", {})
    n = ep.get("number", 1)
    series, base_tags = _series()
    title = ep.get("title", f"Episódio {n}")
    pub.setdefault("title", f"{title} | {series} Ep.{n}")
    summ = (ep.get("continuity") or {}).get("summary") or ep.get("logline", "")
    ch = (ep.get("continuity") or {}).get("choice") or {}
    q = f" {ch['question']} Comenta!" if ch.get("question") else ""
    pub.setdefault("description", f"{summ[:400]}{q}\nEpisódio {n} de {series}.")
    tags = pub.get("hashtags") or []
    for t in base_tags + ["#fyp", "#shorts"]:
        if t not in tags:
            tags.append(t)
    pub["hashtags"] = tags[:12]
    return pub


def write_srt(words, path, max_words=4):
    def ts(t):
        h, r = divmod(max(0, t), 3600)
        m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"
    groups, grp = [], []
    for i, w in enumerate(words):
        grp.append(w)
        if len(grp) >= max_words or w["text"][-1:] in ".!?…" or i == len(words) - 1:
            groups.append(grp)
            grp = []
    lines = []
    for k, g in enumerate(groups):
        end = g[-1]["t1"] + 0.1
        if k + 1 < len(groups):
            end = min(end, groups[k + 1][0]["t0"] - 0.01)  # sem sobreposição entre blocos
        lines.append(f"{k + 1}\n{ts(g[0]['t0'])} --> {ts(end)}\n{' '.join(x['text'] for x in g)}\n")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def make_thumbnail(n, ep, timeline, out_jpg):
    """Capa: frame mais forte do episódio + título grande com contorno."""
    from .render.engine import Engine
    from .render.gfx import rgba, rrect, text_outline, text_width
    from .story import memory
    chars = {k: {"appearance": v["appearance"]} for k, v in memory.characters_map().items()}
    locs = {k: {"layout": v["layout"]} for k, v in memory.locations_map().items()}

    from . import db
    hero = db.get_state("protagonist") or "teo"

    def score(s):
        cam = s.get("camera", {}).get("type")
        sc = {"close": 5, "extreme_close": 4, "medium": 3, "two_shot": 3}.get(cam, 1)
        if any(c.get("expression") in ("shocked", "surprised", "scared") for c in s.get("cast", [])):
            sc += 3
        if s.get("camera", {}).get("focus") == hero or (s.get("cast") and s["cast"][0]["id"] == hero
                                                        and len(s["cast"]) == 1):
            sc += 4
        if s.get("prop"):
            sc += 1
        return sc
    best = max(timeline[:max(3, len(timeline) // 2)], key=score)
    eng = Engine(timeline, chars, locs, None, [], {"enabled": False}, {})
    surf = eng.render(best["start"] + min(1.0, best["dur"] * 0.6))
    ctx = cairo.Context(surf)
    # faixa escura no topo para o título
    g = cairo.LinearGradient(0, 0, 0, 900)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.75)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, 900)
    ctx.fill()
    title = ep.get("title", "").upper()
    words = title.split()
    size = 104
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_width(ctx, t, size) > 960 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    while len(lines) > 4 and size > 70:
        size -= 8
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if text_width(ctx, t, size) > 960 and cur:
                lines.append(cur)
                cur = w
            else:
                cur = t
        if cur:
            lines.append(cur)
    y = 260
    for i, ln in enumerate(lines):
        text_outline(ctx, ln, W / 2, y + i * size * 1.12, size, fill="#ffd60a" if i % 2 == 0 else "#ffffff",
                     lw=size * 0.2)
    badge = f"EPISÓDIO {n}"
    bw = text_width(ctx, badge, 48) + 70
    rgba(ctx, "#e63946")
    rrect(ctx, W / 2 - bw / 2, 90, bw, 84, 42)
    ctx.fill()
    text_outline(ctx, badge, W / 2, 150, 48, fill="#ffffff", lw=0, shadow=False)
    png = out_jpg.with_suffix(".png")
    surf.write_to_png(str(png))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(png), "-q:v", "2", str(out_jpg)], check=True)
    png.unlink(missing_ok=True)
    return out_jpg


def _probe_duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(p)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def export_platforms(n, video, meta, d):
    """Cria uma pasta por plataforma com vídeo (H.264/AAC 1080x1920), capa e texto de publicação."""
    out = {}
    dur = _probe_duration(video)
    exp = d / "export"
    exp.mkdir(exist_ok=True)
    for key, P in PLATFORMS.items():
        pd = exp / key
        pd.mkdir(exist_ok=True)
        dst = pd / f"{_file_prefix()}_ep{n:02d}_{key}.mp4"
        shutil.copyfile(video, dst)
        cover = d / meta.get("cover", "capa.jpg")
        if cover.exists():
            shutil.copyfile(cover, pd / "capa.jpg")
        srt = d / "legendas.srt"
        if srt.exists():
            shutil.copyfile(srt, pd / "legendas.srt")
        title = meta["title"][:P["title_max"]]
        txt = f"{title}\n\n{meta['description']}\n\n{' '.join(meta['hashtags'])}\n"
        (pd / "publicacao.txt").write_text(txt, encoding="utf-8")
        warn = None
        if dur > P["max_s"]:
            warn = f"Duração {dur:.0f}s acima do máximo de {P['max_s']}s em {P['name']}."
        out[key] = {"platform": P["name"], "video": str(dst), "warning": warn}
    return out


def _file_prefix():
    import re
    import unicodedata
    name, _ = _series()
    t = unicodedata.normalize("NFD", name.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return "cartoon_city" if t == "cartoon_city_stories" else (t[:30] or "serie")
