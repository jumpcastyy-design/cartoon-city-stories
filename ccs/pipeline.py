"""Orquestrador: roteiro → voz → timeline → áudio → animação → legendas → montagem → exportação."""
import json
import math
import multiprocessing as mp
import re
import shutil
import subprocess
import time
import unicodedata

import numpy as np

from . import db
from .audio import synth, tts
from .config import EPISODES_DIR, FPS, SAMPLE_RATE as SR
from .publish import ensure_publish_meta, export_platforms, make_thumbnail, write_srt
from .story import memory

TRANS_SFX = {"whip": "whoosh", "flash": "whoosh"}


def ep_dir(n):
    d = EPISODES_DIR / f"ep{n:02d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _norm(w):
    w = unicodedata.normalize("NFD", w.lower())
    return re.sub(r"[^\w]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))


# ------------------------------------------------------------------------- custos
def tts_estimate(ep, engine):
    """Caracteres que ainda NÃO estão em cache (só esses seriam cobrados)."""
    if engine != "eleven":
        return {"engine": engine, "chars_total": 0, "chars_to_bill": 0, "usd_est": 0.0}
    beats = ep["beats"]
    total, bill = 0, 0
    try:
        vid = tts.resolve_voice_id()
    except Exception:  # noqa: BLE001 — sem chave/voz: estimativa só por caracteres
        vid = None
    base = tts.voice_settings()
    for i, b in enumerate(beats):
        n = b["narration"]
        total += len(n["text"])
        prev_t = beats[i - 1]["narration"]["text"] if i else None
        next_t = beats[i + 1]["narration"]["text"] if i + 1 < len(beats) else None
        vs = tts.settings_for(n["delivery"], base)
        stem = tts._cache_path("eleven", n["text"], vs, f"{vid}|{base.get('model_id')}|{prev_t}|{next_t}")
        if not (vid and stem.with_suffix(".wav").exists()):
            bill += len(n["text"])
    # Planos ElevenLabs (nov/2026): ~1 crédito por caractere no multilingual v2.
    # Referência: plano Creator ≈ 22 USD / 100 000 créditos → 0,00022 USD por caractere.
    return {"engine": "eleven", "chars_total": total, "chars_to_bill": bill,
            "credits_est": bill, "usd_est": round(bill * 0.00022, 3),
            "note": "Custo real depende do teu plano ElevenLabs; textos já gerados ficam em cache e não são cobrados."}


# ------------------------------------------------------------------------- etapa 1: voz + timeline
def build_audio_and_timeline(n, ep, engine, log, settings, max_beats=None):
    d = ep_dir(n)
    beats = ep["beats"]
    use = len(beats) if not max_beats else min(max_beats, len(beats))
    lead_first, lead = 0.08, 0.12
    clips, words, t = [], [], 0.0
    limit = int(settings.get("max_tts_chars", 3000))
    if engine == "eleven" and tts_estimate(ep, engine)["chars_to_bill"] > limit:
        raise RuntimeError(f"Este episódio excede o limite de segurança de {limit} caracteres no ElevenLabs.")
    if engine == "import":
        missing = [b["id"] for b in beats[:use] if not tts.find_import(d / "voz", b["id"])]
        if missing:
            raise FileNotFoundError(f"Faltam {len(missing)} áudios na pasta {d / 'voz'}: " + ", ".join(missing))
    shots = []
    for i, b in enumerate(beats[:use]):
        nar = b["narration"]
        prev_t = beats[i - 1]["narration"]["text"] if i else None
        next_t = beats[i + 1]["narration"]["text"] if i + 1 < len(beats) else None
        wav, wds, cached = tts.synth(engine, nar["text"], nar["delivery"], prev_t, next_t, d / "voz", b["id"])
        log(f"Voz {i + 1}/{use} ({'cache' if cached else ('importada' if engine == 'import' else 'gerada')}): "
            f"{nar['text'][:50]}")
        x = tts.read_wav(wav)
        # aparar silêncio inicial/final para ritmo apertado
        a0, a1 = _trim_bounds(x)
        x = x[a0:a1]
        off = a0 / SR
        dur = len(x) / SR
        start = t + (lead_first if i == 0 else lead)
        clips.append((start, x))
        emph = {_norm(p) for e in nar.get("emphasis", []) for p in e.split()}
        for w in wds:
            words.append({"text": w["text"], "t0": round(start + w["t0"] - off, 3),
                          "t1": round(start + w["t1"] - off, 3), "emph": _norm(w["text"]) in emph})
        pause = tts.DELIVERY.get(nar["delivery"], tts.DELIVERY["serious"])["pause"]
        bdur = (start - t) + dur + pause
        if b.get("prop"):
            bdur = max(bdur, 1.8)
        bdur = max(bdur, 1.4) + float(b.get("end_hold", 0)) + (1.0 if max_beats and i == use - 1 else 0)
        shots += coverage(b, t, bdur, i)
        t += bdur
    total = t
    voice = np.zeros(int(total * SR) + SR)
    for start, x in clips:
        i0 = int(start * SR)
        voice[i0:i0 + len(x)] += x[:max(0, len(voice) - i0)]
    voice = voice[:int(total * SR)]
    # normalizar voz a um pico confortável
    pk = np.percentile(np.abs(voice), 99.9) or 1
    voice *= 0.85 / pk
    timeline = shots
    (d / "timeline.json").write_text(json.dumps({"total": total, "shots": timeline, "words": words},
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    return voice, timeline, words, total


def _trim_bounds(x, thr=0.012):
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return 0, len(x)
    return max(0, idx[0] - int(0.03 * SR)), min(len(x), idx[-1] + int(0.08 * SR))


ALT = {"wide": "medium", "two_shot": "close", "medium": "close", "close": "medium", "extreme_close": "close"}


def coverage(b, t0, dur, idx):
    """Um beat vira 1–2 planos: frases longas ganham um segundo ângulo (ritmo de corte ~2 s)."""
    base = {k: b.get(k) for k in ("location", "time", "mood", "prop", "prop_text", "speaker")}
    base["transition"] = b.get("transition", "cut")
    base["sfx"] = b.get("sfx", [])
    if b.get("prop") or dur < 3.8:
        s = dict(base, start=round(t0, 4), dur=round(dur, 4), camera=b.get("camera", {"type": "wide"}),
                 cast=b.get("cast", []), beat=b["id"])
        return [s]
    cut = dur * 0.52
    a = dict(base, start=round(t0, 4), dur=round(cut, 4), camera=b["camera"], cast=b["cast"], beat=b["id"])
    cam = dict(b["camera"])
    cast2 = []
    for c in b["cast"]:
        c2 = dict(c)
        if c2.get("action") in ("walk_in", "run_in", "jump", "give", "wave", "point", "shrug", "shake_head", "knock"):
            c2["action"] = "idle" if c2["action"] in ("walk_in", "run_in", "jump") else c2["action"]
        if c2.get("expression_to"):
            c2["expression"] = c2.pop("expression_to")
        if c2.get("action") == "walk":
            c2["action"] = "idle"
        cast2.append(c2)
    focus = b.get("speaker") or cam.get("focus")
    new_type = ALT.get(cam.get("type", "wide"), "medium")
    if new_type in ("close", "medium") and focus not in [c["id"] for c in cast2]:
        new_type = "wide"
    cam2 = {"type": new_type, "move": "push_in" if idx % 2 == 0 else "pan_left", "focus": focus}
    bb = dict(base, start=round(t0 + cut, 4), dur=round(dur - cut, 4), camera=cam2, cast=cast2, beat=b["id"],
              transition="cut", sfx=[])
    return [a, bb]


# ------------------------------------------------------------------------- etapa 2: mistura
def mix_audio(n, ep, voice, timeline, total, settings, log):
    d = ep_dir(n)
    L = len(voice)
    # sfx
    fx = np.zeros(L + SR * 3)
    for s in timeline:
        names = list(s.get("sfx", []))
        if s.get("transition") in TRANS_SFX and s["start"] > 0:
            names.append(TRANS_SFX[s["transition"]])
        for name in names:
            y = synth.sfx(name, s["dur"])
            synth.place(fx, y, s["start"] + (0.0 if name != "whoosh" else -0.15))
    fx = fx[:L] * float(settings.get("sfx_volume", 0.8))
    # música
    beat_start = {}
    for s in timeline:
        beat_start.setdefault(s["beat"], s["start"])
    segs = []
    music = ep.get("music") or [{"from": ep["beats"][0]["id"], "track": "mystery"}]
    pts = sorted(((beat_start.get(m["from"], 0), m["track"]) for m in music))
    for i, (a, tr) in enumerate(pts):
        b = pts[i + 1][0] if i + 1 < len(pts) else total
        if b > a:
            segs.append((a, b, tr))
    bed = synth.music_bed(segs, total)[:L]
    # ducking: a música baixa quando há voz
    env = _envelope(voice, attack=0.04, release=0.45)
    duck_depth = float(settings.get("duck", 0.65))
    gain = 1 - duck_depth * np.clip(env / (np.percentile(env, 90) + 1e-6), 0, 1)
    mv = float(settings.get("music_volume", 0.30))
    bed = bed * mv * gain
    mixd = voice + fx + bed
    mixd = np.tanh(mixd * 1.1) / np.tanh(1.1)
    tts.write_wav(d / "voice.wav", voice)
    tts.write_wav(d / "mix_raw.wav", mixd)
    # normalização de loudness para redes sociais (-14 LUFS, pico -1 dBTP)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "mix_raw.wav"), "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2", str(d / "audio_mix.wav")],
                   check=True)
    log("Áudio misturado: voz + efeitos + música com ducking, normalizado a -14 LUFS.")
    return d / "audio_mix.wav"


def _envelope(x, attack=0.03, release=0.3):
    """Envelope de amplitude (seguidor de picos) a 200 Hz, interpolado para a taxa original."""
    hop = SR // 200
    frames = np.abs(x[:len(x) // hop * hop]).reshape(-1, hop).max(axis=1)
    out = np.zeros_like(frames)
    a, r = math.exp(-1 / (attack * 200)), math.exp(-1 / (release * 200))
    e = 0.0
    for i, v in enumerate(frames):
        e = a * e + (1 - a) * v if v > e else r * e + (1 - r) * v
        out[i] = e
    return np.interp(np.arange(len(x)), np.arange(len(out)) * hop, out)


def mouth_envelope(voice, total):
    hop = SR // FPS
    nfr = int(total * FPS) + 2
    x = np.pad(voice, (0, max(0, nfr * hop - len(voice))))[:nfr * hop]
    rms = np.sqrt((x.reshape(-1, hop) ** 2).mean(axis=1))
    ref = np.percentile(rms[rms > 1e-4], 90) if (rms > 1e-4).any() else 1
    e = np.clip(rms / (ref + 1e-9), 0, 1.2)
    # pequena variação para a boca não ficar "a vibrar"
    sm = np.convolve(e, [0.25, 0.5, 0.25], mode="same")
    return [round(float(v), 3) for v in sm]


# ------------------------------------------------------------------------- etapa 3: vídeo
def render_video(n, timeline, words, voice, total, settings, log, progress, fps=FPS):
    d = ep_dir(n)
    chars = memory.characters_map()
    locs = memory.locations_map()
    chars = {k: {"appearance": v["appearance"]} for k, v in chars.items()}
    locs = {k: {"layout": v["layout"]} for k, v in locs.items()}
    env = mouth_envelope(voice, total)
    st = db.all_state()
    ep_label = f"EPISÓDIO {n}"
    end = settings.get("end_card") or {}
    overlays = {"episode_label": ep_label, "end_card": end.get("text"), "end_sub": end.get("sub")}
    subs = settings.get("subtitles", {})
    nfr = int(total * fps)
    workers = max(1, min(int(settings.get("workers", 3)), mp.cpu_count()))
    nseg = workers * 2
    bounds = [round(nfr * k / nseg) for k in range(nseg + 1)]
    seg_dir = d / "segments"
    if seg_dir.exists():
        shutil.rmtree(seg_dir)
    seg_dir.mkdir()
    crf = int(settings.get("crf", 19))
    jobs = [(timeline, chars, locs, env, words, subs, overlays, bounds[k], bounds[k + 1],
             seg_dir / f"seg{k:03d}.mp4", fps, crf) for k in range(nseg) if bounds[k + 1] > bounds[k]]
    from .render.engine import render_segment
    log(f"A animar {nfr} frames ({total:.1f} s a {fps} fps) em {workers} processos…")
    t0 = time.time()
    done = 0
    ctx = mp.get_context("spawn")
    with ctx.Pool(workers) as pool:
        for _ in pool.imap_unordered(render_segment, jobs):
            done += 1
            progress(done / len(jobs))
            el = time.time() - t0
            log(f"Segmento {done}/{len(jobs)} pronto ({el:.0f} s decorridos)")
    lst = seg_dir / "list.txt"
    lst.write_text("".join(f"file '{j[9].name}'\n" for j in jobs), encoding="utf-8")
    raw = d / "video_raw.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(raw)], check=True)
    return raw


def mux(n, raw, audio, out_name):
    d = ep_dir(n)
    out = d / out_name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                    str(out)], check=True)
    return out


# ------------------------------------------------------------------------- tudo
def produce(n, engine="draft", quality="final", settings=None, log=print, progress=lambda p, m=None: None,
            confirm_paid=False, max_beats=None):
    """Produz o episódio n a partir do roteiro guardado. Devolve dicionário com caminhos dos ficheiros."""
    settings = dict(settings or {})
    epr = db.episode(n)
    if not epr or not epr.get("script"):
        raise RuntimeError(f"O episódio {n} não tem roteiro.")
    ep = epr["script"]
    if engine == "eleven" and not confirm_paid:
        est = tts_estimate(ep, engine)
        if est["chars_to_bill"] > 0:
            raise PermissionError("Geração com ElevenLabs precisa de autorização explícita (custo estimado: "
                                  f"{est['chars_to_bill']} caracteres).")
    ensure_publish_meta(ep)
    settings.setdefault("end_card", ep.get("end_card"))
    settings.setdefault("subtitles", db.get_state("subtitle_settings", {}) or {})
    for k, v in (db.get_state("audio_settings", {}) or {}).items():
        settings.setdefault(k, v)
    fps = FPS if quality == "final" else 15
    d = ep_dir(n)
    db.save_episode(n, status="a produzir")
    progress(0.02, "Narração")
    voice, timeline, words, total = build_audio_and_timeline(n, ep, engine, log, settings, max_beats)
    progress(0.15, "Mistura de áudio")
    audio = mix_audio(n, ep, voice, timeline, total, settings, log)
    write_srt(words, d / "legendas.srt")
    progress(0.2, "Animação")
    raw = render_video(n, timeline, words, voice, total, settings, log,
                       lambda p: progress(0.2 + 0.7 * p, "Animação"), fps=fps)
    progress(0.92, "Montagem")
    tag = {"eleven": "", "import": "", "draft": "_RASCUNHO"}.get(engine, "_MUDO")
    suffix = f"_teste{max_beats}frases" if max_beats else ("_preview" if quality != "final" else "")
    out = mux(n, raw, audio, f"ep{n:02d}{suffix}{tag}.mp4")
    progress(0.95, "Capa e metadados")
    cover = make_thumbnail(n, ep, timeline, d / "capa.jpg")
    meta = {"title": ep["publish"]["title"], "description": ep["publish"]["description"],
            "hashtags": ep["publish"]["hashtags"], "duration": round(total, 2), "voice_engine": engine,
            "voice": {"eleven": db.get_state("will_voice_name"), "import": "áudio importado pelo utilizador",
                      "draft": "RASCUNHO (Windows SAPI — não é a Will)"}.get(engine, "sem voz"),
            "quality": quality, "fps": fps, "video": out.name, "cover": cover.name, "srt": "legendas.srt",
            "rendered_at": time.strftime("%Y-%m-%d %H:%M")}
    if max_beats:
        log(f"Teste parcial pronto: {out.name}")
        progress(1.0, "Concluído")
        return {"video": str(out), "duration": total, "meta": meta}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    db.save_episode(n, status="produzido" if engine in ("eleven", "import") and quality == "final" else "pré-visualização",
                    video_path=str(out.relative_to(EPISODES_DIR.parent)), meta=meta)
    progress(1.0, "Concluído")
    log(f"Vídeo pronto: {out.name} ({total:.1f} s)")
    return {"video": str(out), "cover": str(cover), "meta": meta, "duration": total}


def export(n):
    d = ep_dir(n)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    return export_platforms(n, d / meta["video"], meta, d)
