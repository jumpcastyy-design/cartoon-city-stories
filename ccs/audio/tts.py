"""Narração.

- ElevenLabs (voz Will): API oficial, com timestamps por caractere → legendas palavra a palavra exatas.
  A voz é procurada na conta pelo nome; o Voice ID real é guardado. NUNCA substitui por outra voz.
- Rascunho (Windows SAPI): só para testar o pipeline sem gastar créditos. Identificado como rascunho.
- Mudo: narração silenciosa cronometrada (legendas e tempos estimados).

Cache por hash (texto + definições): repetir uma geração não gasta créditos.
"""
import base64
import hashlib
import json
import re
import subprocess
import wave

import numpy as np
import requests

from .. import db
from ..config import CACHE_DIR, SAMPLE_RATE, env

API = "https://api.elevenlabs.io"

DEFAULT_VOICE = {"stability": 0.55, "similarity_boost": 0.80, "style": 0.12, "speed": 0.90,
                 "use_speaker_boost": True, "model_id": "eleven_multilingual_v2"}

# Interpretação por tipo de frase (ajustes sobre as definições base) + pausa depois da frase (s)
DELIVERY = {
    "hook":     {"stability": +0.00, "style": +0.10, "speed": -0.02, "pause": 0.30},
    "mystery":  {"stability": +0.10, "style": -0.04, "speed": -0.06, "pause": 0.55},
    "suspense": {"stability": +0.06, "style": +0.02, "speed": -0.08, "pause": 0.70},
    "dialog":   {"stability": -0.10, "style": +0.10, "speed": +0.00, "pause": 0.30},
    "serious":  {"stability": +0.15, "style": +0.00, "speed": -0.04, "pause": 0.45},
    "funny":    {"stability": -0.15, "style": +0.18, "speed": +0.04, "pause": 0.25},
}


class VoiceUnavailable(RuntimeError):
    pass


def _check(r):
    """Traduz erros de autenticação do ElevenLabs em mensagens claras (inclui permissões em falta)."""
    if r.status_code == 402:
        raise VoiceUnavailable("O plano gratuito do ElevenLabs não permite usar vozes da biblioteca (como a Will) "
                               "pela API. É preciso um plano pago. Não vou substituir por outra voz.")
    if r.status_code in (401, 403):
        try:
            det = r.json().get("detail", {})
        except ValueError:
            det = {}
        if isinstance(det, dict) and det.get("status") == "missing_permissions":
            raise VoiceUnavailable("A chave ElevenLabs não tem a permissão necessária: " + det.get("message", ""))
        raise VoiceUnavailable(f"Chave ElevenLabs recusada ({r.status_code}).")


def voice_settings():
    s = dict(DEFAULT_VOICE)
    s.update(db.get_state("voice_settings", {}) or {})
    return s


def settings_for(delivery, base=None):
    b = dict(base or voice_settings())
    d = DELIVERY.get(delivery, DELIVERY["serious"])
    clamp = lambda v, lo, hi: max(lo, min(hi, v))
    return {
        "stability": round(clamp(b["stability"] + d["stability"], 0, 1), 3),
        "similarity_boost": round(clamp(b["similarity_boost"], 0, 1), 3),
        "style": round(clamp(b["style"] + d["style"], 0, 1), 3),
        "speed": round(clamp(b["speed"] + d["speed"], 0.7, 1.2), 3),
        "use_speaker_boost": bool(b.get("use_speaker_boost", True)),
    }


# ----------------------------------------------------------------------------- ElevenLabs
def _key():
    k = env("ELEVENLABS_API_KEY")
    if not k:
        raise VoiceUnavailable("ELEVENLABS_API_KEY não está definida no ficheiro .env.")
    return k


def find_will():
    """Procura a voz 'Will' na conta (grátis, não gasta créditos). Devolve lista de candidatas."""
    r = requests.get(f"{API}/v2/voices", headers={"xi-api-key": _key()},
                     params={"search": "Will", "page_size": 100}, timeout=30)
    _check(r)
    r.raise_for_status()
    voices = r.json().get("voices", [])
    cands = [v for v in voices if re.match(r"^\s*will\b", v.get("name", ""), re.I)]
    return [{"voice_id": v["voice_id"], "name": v.get("name"), "category": v.get("category"),
             "labels": v.get("labels", {})} for v in cands]


def resolve_voice_id():
    """Voice ID da Will: .env > guardado na base de dados > procura na conta. Se não houver, erro explícito."""
    vid = env("ELEVENLABS_VOICE_ID") or db.get_state("will_voice_id")
    if vid:
        return vid
    cands = find_will()
    exact = [c for c in cands if c["name"].strip().lower().startswith("will")]
    if not exact:
        raise VoiceUnavailable("A voz 'Will' não foi encontrada na tua conta ElevenLabs. "
                               "Não vou substituir por outra voz.")
    db.set_state("will_voice_id", exact[0]["voice_id"])
    db.set_state("will_voice_name", exact[0]["name"])
    return exact[0]["voice_id"]


def subscription():
    r = requests.get(f"{API}/v1/user/subscription", headers={"xi-api-key": _key()}, timeout=30)
    _check(r)
    r.raise_for_status()
    d = r.json()
    return {"tier": d.get("tier"), "used": d.get("character_count"), "limit": d.get("character_limit"),
            "reset_unix": d.get("next_character_count_reset_unix")}


def _cache_path(engine, text, settings, extra=""):
    h = hashlib.sha1(json.dumps([engine, text, settings, extra], sort_keys=True).encode()).hexdigest()[:20]
    return CACHE_DIR / "tts" / f"{engine}_{h}"


def eleven_tts(text, delivery, prev_text=None, next_text=None, base=None):
    """Gera uma frase com a Will. Devolve (wav_path, words) com tempos relativos ao início do ficheiro."""
    vid = resolve_voice_id()
    vs = settings_for(delivery, base)
    model = (base or voice_settings()).get("model_id", "eleven_multilingual_v2")
    stem = _cache_path("eleven", text, vs, f"{vid}|{model}|{prev_text}|{next_text}")
    wav_p, js_p = stem.with_suffix(".wav"), stem.with_suffix(".json")
    if wav_p.exists() and js_p.exists():
        return wav_p, json.loads(js_p.read_text(encoding="utf-8")), True
    body = {"text": text, "model_id": model, "voice_settings": vs}
    if prev_text:
        body["previous_text"] = prev_text
    if next_text:
        body["next_text"] = next_text
    r = requests.post(f"{API}/v1/text-to-speech/{vid}/with-timestamps",
                      params={"output_format": "mp3_44100_128"},
                      headers={"xi-api-key": _key(), "Content-Type": "application/json"},
                      json=body, timeout=120)
    _check(r)
    if r.status_code == 404:
        raise VoiceUnavailable("Voice ID da Will não existe nesta conta. Não vou substituir por outra voz.")
    r.raise_for_status()
    d = r.json()
    mp3 = stem.with_suffix(".mp3")
    mp3.write_bytes(base64.b64decode(d["audio_base64"]))
    _to_wav(mp3, wav_p)
    al = d.get("alignment") or d.get("normalized_alignment") or {}
    words = words_from_alignment(al)
    js_p.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    return wav_p, words, False


def words_from_alignment(al):
    chars = al.get("characters", [])
    st = al.get("character_start_times_seconds", [])
    en = al.get("character_end_times_seconds", [])
    words, cur, t0, t1 = [], "", None, None
    for c, a, b in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append({"text": cur, "t0": t0, "t1": t1})
            cur, t0 = "", None
            continue
        if t0 is None:
            t0 = a
        cur += c
        t1 = b
    if cur:
        words.append({"text": cur, "t0": t0, "t1": t1})
    return words


# ----------------------------------------------------------------------------- Rascunho
def draft_tts(text, delivery):
    """Voz de RASCUNHO do Windows (não é a Will). Para testes gratuitos do pipeline."""
    vs = settings_for(delivery)
    stem = _cache_path("sapi", text, vs, "rate+2")
    wav_p = stem.with_suffix(".wav")
    if not wav_p.exists():
        raw = stem.with_suffix(".raw.wav")
        rate = int(round((vs["speed"] - 1.0) * 10)) + 2  # a Zira lê português devagar
        txt = text.replace("'", "''")
        ps = ("Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.Rate={rate}; $s.SetOutputToWaveFile('{raw}'); $s.Speak('{txt}'); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)
        _to_wav(raw, wav_p)
        raw.unlink(missing_ok=True)
    return wav_p, estimate_words(text, wav_p), True


def silent_tts(text, delivery):
    vs = settings_for(delivery)
    dur = max(1.0, len(text) / (14.5 * vs["speed"]))
    stem = _cache_path("mute", text, vs)
    wav_p = stem.with_suffix(".wav")
    if not wav_p.exists():
        write_wav(wav_p, np.zeros(int(dur * SAMPLE_RATE), np.float32))
    return wav_p, estimate_words(text, wav_p), True


def estimate_words(text, wav_p):
    """Tempos aproximados por palavra (proporcionais ao nº de letras) dentro da zona com som."""
    x = read_wav(wav_p)
    dur = len(x) / SAMPLE_RATE
    env_ = np.abs(x)
    thr = max(0.01, env_.max() * 0.05) if len(x) else 0
    idx = np.where(env_ > thr)[0]
    if len(idx):
        a, b = idx[0] / SAMPLE_RATE, idx[-1] / SAMPLE_RATE
    else:
        a, b = 0.05, dur - 0.05
    toks = text.split()
    weights = [len(re.sub(r"\W", "", t)) + 2 + (4 if t[-1:] in ",.…!?" else 0) for t in toks]
    tot = sum(weights) or 1
    t, words = a, []
    for tok, w in zip(toks, weights):
        span = (b - a) * w / tot
        words.append({"text": tok, "t0": round(t, 3), "t1": round(t + span * 0.85, 3)})
        t += span
    return words


# ----------------------------------------------------------------------------- utilidades de áudio
def _to_wav(src, dst):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ac", "1", "-ar", str(SAMPLE_RATE),
                    "-sample_fmt", "s16", str(dst)], check=True)


def read_wav(p):
    with wave.open(str(p), "rb") as w:
        n = w.getnframes()
        ch = w.getnchannels()
        data = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
        if ch > 1:
            data = data.reshape(-1, ch).mean(axis=1)
        return data


def write_wav(p, x, sr=SAMPLE_RATE, stereo=False):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2 if stereo else 1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def synth(engine, text, delivery, prev_text=None, next_text=None, folder=None, beat_id=None):
    if engine == "import":
        return import_tts(text, folder, beat_id)
    if engine == "eleven":
        return eleven_tts(text, delivery, prev_text, next_text)
    if engine == "draft":
        return draft_tts(text, delivery)
    return silent_tts(text, delivery)


# ----------------------------------------------------------------------------- Áudio importado pelo utilizador
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".opus", ".webm")


def find_import(folder, beat_id):
    for ext in AUDIO_EXT:
        p = folder / f"{beat_id}{ext}"
        if p.exists():
            return p
    return None


def import_tts(text, folder, beat_id):
    """Usa o ficheiro gravado/gerado pelo utilizador para esta fala. Legendas alinhadas com faster-whisper."""
    src = find_import(folder, beat_id)
    if not src:
        raise FileNotFoundError(f"Falta o áudio {beat_id} na pasta {folder}")
    st = src.stat()
    stem = _cache_path("import", text, {}, f"{src}|{st.st_size}|{st.st_mtime}")
    wav_p, js_p = stem.with_suffix(".wav"), stem.with_suffix(".json")
    if wav_p.exists() and js_p.exists():
        return wav_p, json.loads(js_p.read_text(encoding="utf-8")), True
    _to_wav(src, wav_p)
    try:
        words = align_words(wav_p, text)
    except Exception:  # noqa: BLE001 — sem whisper: tempos estimados pela energia do áudio
        words = estimate_words(text, wav_p)
    js_p.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    return wav_p, words, False


_WHISPER = None


def align_words(wav_p, text):
    """Tempos por palavra do TEXTO DO ROTEIRO, usando os tempos reconhecidos pelo faster-whisper (local, grátis)."""
    global _WHISPER
    import difflib
    import unicodedata
    from faster_whisper import WhisperModel
    if _WHISPER is None:
        _WHISPER = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = _WHISPER.transcribe(load_16k(wav_p), language="pt", word_timestamps=True, vad_filter=False,
                                  initial_prompt=text)
    rec = [w for s in segs for w in (s.words or [])]
    if not rec:
        raise ValueError("whisper não reconheceu palavras")

    def norm(w):
        w = unicodedata.normalize("NFD", w.lower())
        return re.sub(r"[^\w]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))
    toks = text.split()
    a = [norm(t) for t in toks]
    b = [norm(w.word) for w in rec]
    times = [None] * len(toks)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            w = rec[blk.b + k]
            times[blk.a + k] = (float(w.start), float(w.end))
    # interpolar palavras não reconhecidas entre vizinhas
    dur = len(read_wav(wav_p)) / SAMPLE_RATE
    known = [i for i, t in enumerate(times) if t]
    if not known:
        raise ValueError("sem correspondências")
    out = []
    for i, tok in enumerate(toks):
        if times[i]:
            t0, t1 = times[i]
        else:
            prev = max([k for k in known if k < i], default=None)
            nxt = min([k for k in known if k > i], default=None)
            lo = times[prev][1] if prev is not None else 0.0
            hi = times[nxt][0] if nxt is not None else dur
            span_n = (nxt if nxt is not None else len(toks)) - (prev if prev is not None else -1) - 1
            pos = i - (prev if prev is not None else -1) - 1
            step = (hi - lo) / max(1, span_n)
            t0, t1 = lo + step * pos, lo + step * (pos + 0.9)
        out.append({"text": tok, "t0": round(t0, 3), "t1": round(max(t1, t0 + 0.05), 3)})
    return out


def load_16k(path):
    """Descodifica qualquer áudio para float32 mono 16 kHz via FFmpeg (evita depender da biblioteca 'av')."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def split_full_narration(src, beats, out_folder, log=print):
    """Divide UM ficheiro com a narração completa em b01..bNN, alinhando o roteiro com o faster-whisper.

    Os cortes ficam no ponto de menor energia entre o fim de uma fala e o início da seguinte."""
    import difflib
    import unicodedata
    from faster_whisper import WhisperModel
    global _WHISPER
    if _WHISPER is None:
        _WHISPER = WhisperModel("small", device="cpu", compute_type="int8")
    audio16 = load_16k(src)
    segs, _ = _WHISPER.transcribe(audio16, language="pt", word_timestamps=True, vad_filter=False)
    rec = [w for s in segs for w in (s.words or [])]

    def norm(w):
        w = unicodedata.normalize("NFD", w.lower())
        return re.sub(r"[^\w]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))
    toks, owner = [], []
    for bi, b in enumerate(beats):
        for t in b["narration"]["text"].split():
            toks.append(norm(t))
            owner.append(bi)
    hyp = [norm(w.word) for w in rec]
    t_of = [None] * len(toks)
    for blk in difflib.SequenceMatcher(None, toks, hyp, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            t_of[blk.a + k] = (float(rec[blk.b + k].start), float(rec[blk.b + k].end))
    spans = []
    for bi in range(len(beats)):
        ts = [t_of[i] for i in range(len(toks)) if owner[i] == bi and t_of[i]]
        cover = len(ts) / max(1, sum(1 for o in owner if o == bi))
        spans.append((ts[0][0], ts[-1][1], cover) if ts else None)
    missing = [beats[i]["id"] for i, s in enumerate(spans) if s is None]
    if missing:
        raise ValueError("Não encontrei no áudio as falas: " + ", ".join(missing))
    full = read_wav_any(src)
    sr = SAMPLE_RATE
    dur = len(full) / sr
    # energia em janelas de 10 ms para escolher o ponto de corte mais silencioso
    hop = sr // 100
    en = np.sqrt((np.pad(full, (0, hop - len(full) % hop)).reshape(-1, hop) ** 2).mean(axis=1))
    cuts = [0.0]
    for i in range(len(spans) - 1):
        a, b = spans[i][1], spans[i + 1][0]
        if b <= a:
            cuts.append((a + b) / 2)
            continue
        ia, ib = int(a * 100), max(int(a * 100) + 1, int(b * 100))
        cuts.append((ia + int(np.argmin(en[ia:ib]))) / 100)
    cuts.append(dur)
    out_folder.mkdir(parents=True, exist_ok=True)
    report = []
    for i, b in enumerate(beats):
        a, z = cuts[i], cuts[i + 1]
        seg = full[int(a * sr):int(z * sr)]
        write_wav(out_folder / f"{b['id']}.wav", seg)
        report.append({"id": b["id"], "start": round(a, 2), "end": round(z, 2), "match": round(spans[i][2], 2)})
        log(f"{b['id']}: {a:6.2f}–{z:6.2f}s  (palavras reconhecidas {spans[i][2] * 100:.0f}%)")
    return report


def read_wav_any(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SAMPLE_RATE),
                        "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()
