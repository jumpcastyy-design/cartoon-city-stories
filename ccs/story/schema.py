"""Formato de episódio (roteiro por *beats*) e validação/normalização."""
from ..render.characters import EXPRESSIONS

DELIVERIES = ["hook", "mystery", "suspense", "dialog", "serious", "funny"]
MOODS = ["mystery", "suspense", "tense", "warm", "happy", "funny", "sad", "neutral", "hope"]
TIMES = ["day", "dawn", "sunset", "night"]
CAMERA_TYPES = ["wide", "two_shot", "medium", "close", "extreme_close"]
CAMERA_MOVES = ["static", "push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "zoom_punch",
                "slow_zoom", "shake"]
ACTIONS = ["idle", "walk_in", "walk_out", "walk", "run_in", "run_out", "wave", "point", "knock", "look_around",
           "nod", "shake_head", "shrug", "jump", "think", "shiver", "give", "hands_hips", "cross_arms", "laugh",
           "sigh"]
HOLDS = [None, "suitcase", "key", "letter", "note", "cake", "phone", "map", "cup", "bag", "flashlight"]
PROPS = ["key", "letter", "note", "photo", "house_number", "door", "cake", "phone", "clock", "hat", "eyes_dark",
         "suitcase", "newspaper", "wallet", "map"]
TRANSITIONS = ["cut", "fade", "flash", "whip", "dip"]
SFX = ["impact", "whoosh", "bus_leave", "keys", "paper", "city", "boing", "birds", "wind", "sting", "low_sting",
       "footsteps", "unlock", "door_creak", "room_tone", "riser", "heartbeat", "knock", "owl", "pop", "ding",
       "crowd", "phone_buzz", "rain", "clock_tick", "laugh_kid", "cash"]
MUSIC = ["mystery", "tension", "warm", "city", "funny", "sad", "hope"]
EXPR = list(EXPRESSIONS.keys())


class ScriptError(ValueError):
    pass


def normalize(ep, characters, locations):
    """Valida o roteiro contra as bibliotecas e corrige valores inválidos para os mais próximos seguros.

    Devolve (episódio_normalizado, avisos)."""
    warns = []
    chars = set(characters)
    locs = set(locations)
    if not ep.get("beats"):
        raise ScriptError("O roteiro não tem beats.")
    out_beats = []
    last_loc = None
    # protagonista / local por omissão: vêm do mundo (Valmira → teo / rua_glicinias)
    from .. import db
    hero = db.get_state("protagonist")
    hero = hero if hero in chars else next(iter(characters), "teo")
    first_loc = "rua_glicinias" if "rua_glicinias" in locs else next(iter(locations), "rua_glicinias")
    for i, b in enumerate(ep["beats"]):
        b = dict(b)
        b.setdefault("id", f"b{i + 1:02d}")
        if b.get("location") not in locs:
            warns.append(f"{b['id']}: local '{b.get('location')}' desconhecido → {last_loc or first_loc}")
            b["location"] = last_loc or first_loc
        last_loc = b["location"]
        b["time"] = b.get("time") if b.get("time") in TIMES else "day"
        b["mood"] = b.get("mood") if b.get("mood") in MOODS else "neutral"
        b["transition"] = b.get("transition") if b.get("transition") in TRANSITIONS else "cut"
        nar = b.get("narration") or {}
        if not nar.get("text"):
            raise ScriptError(f"{b['id']}: narração vazia.")
        nar["delivery"] = nar.get("delivery") if nar.get("delivery") in DELIVERIES else "serious"
        nar["emphasis"] = [w for w in nar.get("emphasis", []) if isinstance(w, str)]
        nar["speaker"] = nar.get("speaker") if nar.get("speaker") in chars else hero
        b["narration"] = nar
        if b.get("prop"):
            if b["prop"] not in PROPS:
                warns.append(f"{b['id']}: prop '{b['prop']}' desconhecido → plano de personagem")
                b.pop("prop")
        if not b.get("prop"):
            cam = dict(b.get("camera") or {})
            cam["type"] = cam.get("type") if cam.get("type") in CAMERA_TYPES else "medium"
            cam["move"] = cam.get("move") if cam.get("move") in CAMERA_MOVES else "push_in"
            cast = []
            for c in b.get("cast", []):
                if c.get("id") not in chars:
                    warns.append(f"{b['id']}: personagem '{c.get('id')}' não existe — removido")
                    continue
                c = dict(c)
                c["action"] = c.get("action") if c.get("action") in ACTIONS else "idle"
                c["expression"] = c.get("expression") if c.get("expression") in EXPR else "neutral"
                if c.get("expression_to") not in EXPR:
                    c.pop("expression_to", None)
                if c.get("hold") not in HOLDS:
                    c["hold"] = None
                try:
                    c["x"] = min(0.92, max(0.08, float(c.get("x", 0.5))))
                except (TypeError, ValueError):
                    c["x"] = 0.5
                cast.append(c)
            if not cast:
                cast = [{"id": nar["speaker"] if nar["speaker"] in chars else hero, "x": 0.5, "action": "idle",
                         "expression": "neutral"}]
                warns.append(f"{b['id']}: plano sem elenco → {cast[0]['id']}")
            ids = [c["id"] for c in cast]
            if cam.get("focus") not in ids:
                cam["focus"] = nar["speaker"] if nar["speaker"] in ids else ids[0]
            if cam["type"] == "two_shot" and len(cast) < 2:
                cam["type"] = "medium"
            b["camera"] = cam
            b["cast"] = cast
            if b.get("speaker") not in ids:
                b["speaker"] = nar["speaker"] if nar["speaker"] in ids else None
        b["sfx"] = [s for s in b.get("sfx", []) if s in SFX]
        out_beats.append(b)
    ep = dict(ep)
    ep["beats"] = out_beats
    ids = {b["id"] for b in out_beats}
    ep["music"] = [m for m in ep.get("music", []) if m.get("track") in MUSIC and m.get("from") in ids] or \
        [{"from": out_beats[0]["id"], "track": "mystery"}]
    ep.setdefault("end_card", {"text": "CONTINUA…", "sub": ""})
    ep.setdefault("continuity", {})
    ep.setdefault("publish", {})
    return ep, warns


def narration_chars(ep):
    return sum(len(b["narration"]["text"]) for b in ep["beats"])


SCHEMA_DOC = f"""
Formato JSON de um episódio:
{{
  "number": int, "title": "TÍTULO EM MAIÚSCULAS (gancho)", "logline": str, "target_duration": segundos,
  "beats": [  // um beat = uma frase de narração + um plano. 18 a 30 beats para 60–120 s.
    {{
      "id": "b01", "location": <id de local>, "time": {TIMES}, "mood": {MOODS},
      // OU plano de personagens:
      "camera": {{"type": {CAMERA_TYPES}, "move": {CAMERA_MOVES}, "focus": <id personagem>}},
      "cast": [{{"id": <id personagem>, "x": 0.1–0.9, "action": {ACTIONS},
                 "expression": {EXPR}, "expression_to": <opcional>, "at": 0–1,
                 "facing": "left|right|front", "hold": {HOLDS[1:]}, "from": "left|right", "to": "left|right",
                 "sweat": bool, "tear": bool}}],
      "speaker": <id de quem fala neste plano (boca anima)>,
      // OU plano de detalhe de objeto:
      "prop": {PROPS}, "prop_text": "texto escrito no objeto (carta, bilhete, telemóvel, jornal…)",
      "narration": {{"speaker": <id>, "text": "frase curta, máx. ~110 caracteres",
                    "delivery": {DELIVERIES}, "emphasis": ["palavras", "importantes"]}},
      "sfx": {SFX},
      "transition": {TRANSITIONS}
    }}
  ],
  "music": [{{"from": <id do beat>, "track": {MUSIC}}}],
  "end_card": {{"text": "CONTINUA…", "sub": "pergunta para o próximo episódio"}},
  "continuity": {{
    "summary": "resumo do episódio (3–5 frases)",
    "events": [{{"description": str, "characters": [ids], "location": id, "importance": 1–3}}],
    "relationships": [{{"a": id, "b": id, "kind": str, "strength": 0–100, "notes": str}}],
    "items": [{{"id": str, "name": str, "owner": id, "status": str, "description": str}}],
    "state": {{"current_status": str, ...outras chaves de estado da série}},
    "choice": {{"question": str, "options": [str, str, str]}}
  }},
  "publish": {{"title": str, "description": str, "hashtags": [str]}}
}}
"""
