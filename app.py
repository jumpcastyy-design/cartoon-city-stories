"""Interface web da fábrica Cartoon City Stories.  Executar:  python app.py  →  http://127.0.0.1:5050"""
import io
import threading
import traceback
import uuid

import cairo
from flask import Flask, abort, jsonify, request, send_file, send_from_directory

from ccs import db, pipeline
import json
import time

from ccs.config import DATA, PREVIEWS_DIR, ROOT, WORLD_FILE, env
from ccs.story import memory
from ccs.story.generator import ClaudeGenerator, finalize, get_generator

app = Flask(__name__, static_folder=str(ROOT / "web"), static_url_path="/static")
_running = threading.Lock()


def ok(**k):
    return jsonify({"ok": True, **k})


def err(msg, code=400):
    return jsonify({"ok": False, "error": msg}), code


# ------------------------------------------------------------------------------ páginas e media
@app.get("/")
def index():
    return send_from_directory(ROOT / "web", "index.html")


@app.get("/media/<path:p>")
def media(p):
    f = (DATA / p).resolve()
    if DATA.resolve() not in f.parents or not f.exists():
        abort(404)
    return send_file(f, conditional=True)


# ------------------------------------------------------------------------------ estado
@app.get("/api/state")
def state():
    from ccs.audio.tts import voice_settings
    from ccs.render.engine import SUB_DEFAULTS
    subs = dict(SUB_DEFAULTS)
    subs.update(db.get_state("subtitle_settings", {}) or {})
    audio = {"music_volume": 0.30, "sfx_volume": 0.8, "duck": 0.65}
    audio.update(db.get_state("audio_settings", {}) or {})
    st = db.all_state()
    return ok(series={k: st.get(k) for k in ("series_title", "city_name", "current_status", "premise",
                                             "season_mysteries", "teo_home", "teo_job", "teo_money")},
              keys={"elevenlabs": bool(env("ELEVENLABS_API_KEY")), "anthropic": ClaudeGenerator.available()},
              will={"voice_id": env("ELEVENLABS_VOICE_ID") or st.get("will_voice_id"),
                    "name": st.get("will_voice_name")},
              voice=voice_settings(), subtitles=subs, audio=audio,
              next_episode=(max([e["number"] for e in db.episodes()] or [0]) + 1),
              project=bool(WORLD_FILE), series_title=st.get("series_title"))


@app.post("/api/world/reload")
def world_reload():
    """Modo projeto: volta a ler world.json e episodios/*.json (roteiros escritos pelo Claude no chat)."""
    if not WORLD_FILE:
        return ok(imported=[])
    return ok(imported=memory.seed_world())


def _save_request(n, idea, dur):
    f = WORLD_FILE.parent / "pedidos.json"
    reqs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    reqs = [r for r in reqs if not (r.get("episode") == n and r.get("status") == "à espera")]
    reqs.append({"episode": n, "idea": idea, "duration": dur, "status": "à espera",
                 "created": time.strftime("%Y-%m-%d %H:%M")})
    f.write_text(json.dumps(reqs, ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/api/episodes")
def episodes():
    return ok(episodes=db.episodes())


@app.get("/api/episode/<int:n>")
def episode(n):
    e = db.episode(n)
    if not e:
        return err("Episódio não existe", 404)
    d = pipeline.ep_dir(n)
    files = {p.name: f"/media/episodes/ep{n:02d}/{p.name}" for p in d.glob("*") if p.is_file()}
    return ok(episode=e, files=files)


@app.put("/api/episode/<int:n>/script")
def save_script(n):
    ep = request.json.get("script")
    try:
        ep, warns = finalize(ep, n)
    except Exception as e:  # noqa: BLE001
        return err(f"Roteiro inválido: {e}")
    db.save_episode(n, script=ep, title=ep.get("title"), status="roteiro")
    return ok(warnings=warns, script=ep)


# ------------------------------------------------------------------------------ histórias
@app.post("/api/story/estimate")
def story_estimate():
    j = request.json
    gen = get_generator(j.get("engine", "offline"))
    if j.get("engine") == "claude" and not gen.available():
        return err("ANTHROPIC_API_KEY não está definida no .env.")
    return ok(estimate=gen.estimate(int(j["ep"]), j.get("idea", ""), int(j.get("duration", 75))))


@app.post("/api/story/generate")
def story_generate():
    j = request.json
    n, idea, dur, eng = int(j["ep"]), j.get("idea", ""), int(j.get("duration", 75)), j.get("engine", "offline")
    if WORLD_FILE and eng != "claude":
        cur = db.episode(n)
        if cur and (cur.get("canon") or cur.get("video_path")):
            return err(f"O episódio {n} já foi produzido. Escolhe o próximo episódio.", 409)
        _save_request(n, idea, dur)
        return ok(request=True, message=f"Pedido do episódio {n} guardado. Diz no chat ao Claude: "
                                        f"\"escreve os pedidos da Fábrica de Ideias\". Quando ele terminar, "
                                        f"recarrega esta página e o roteiro aparece.")
    if eng == "claude" and not j.get("confirm"):
        return err("Confirma o custo antes de gerar com a Claude.", 402)
    cur = db.episode(n)
    if cur and cur.get("script"):
        if cur.get("canon") or cur.get("video_path"):
            return err(f"O episódio {n} já foi produzido/canonizado e está protegido. Escolhe o próximo episódio.",
                       409)
        if not j.get("overwrite"):
            return err(f"O episódio {n} já tem roteiro. Confirma que queres substituí-lo.", 428)
    if n > 1 and not db.episode(n - 1):
        return err(f"Primeiro é preciso existir o episódio {n - 1}.")
    prev = db.episode(n - 1) if n > 1 else None
    if prev and not prev["canon"]:
        memory.canonize(n - 1)  # o episódio anterior passa a fazer parte da memória antes de continuar
    jid = _start_job("roteiro", n, lambda log, prog: _gen_story(n, idea, dur, eng, log, prog))
    return ok(job=jid)


def _gen_story(n, idea, dur, eng, log, prog):
    gen = get_generator(eng)
    prog(0.1, "A escrever o roteiro")
    ep = gen.generate(n, idea, dur, log=log)
    ep, warns = finalize(ep, n)
    for w in warns:
        log("Aviso: " + w)
    db.save_episode(n, title=ep["title"], idea=idea, duration=dur, status="roteiro", script=ep,
                    summary=ep.get("continuity", {}).get("summary"), canon=0)
    prog(1.0, "Roteiro pronto")
    return {"episode": n, "title": ep["title"], "beats": len(ep["beats"])}


# ------------------------------------------------------------------------------ produção
@app.post("/api/produce/estimate")
def produce_estimate():
    j = request.json
    e = db.episode(int(j["ep"]))
    if not e or not e.get("script"):
        return err("Sem roteiro.")
    est = pipeline.tts_estimate(e["script"], j.get("voice", "draft"))
    if j.get("voice") == "eleven":
        try:
            from ccs.audio import tts
            est["subscription"] = tts.subscription()
        except Exception as ex:  # noqa: BLE001
            est["subscription_error"] = str(ex)
    return ok(estimate=est)


@app.post("/api/produce")
def produce():
    j = request.json
    n = int(j["ep"])
    voice, quality = j.get("voice", "draft"), j.get("quality", "preview")
    if voice == "eleven" and not env("ELEVENLABS_API_KEY"):
        return err("ELEVENLABS_API_KEY não está definida no .env. A voz Will não está disponível — não vou "
                   "substituir automaticamente.")
    if voice == "eleven" and not j.get("confirm"):
        return err("Confirma o custo antes de gerar a narração Will.", 402)
    e = db.episode(n)
    if not e or not e.get("script"):
        return err("Este episódio ainda não tem roteiro.")
    jid = _start_job("video", n, lambda log, prog: pipeline.produce(
        n, engine=voice, quality=quality, log=log, progress=prog, confirm_paid=bool(j.get("confirm"))))
    return ok(job=jid)


@app.post("/api/episode/<int:n>/narration")
def upload_narration(n):
    """Recebe a narração completa (um ficheiro) e divide-a automaticamente pelas falas do roteiro."""
    e = db.episode(n)
    if not e or not e.get("script"):
        return err("Este episódio ainda não tem roteiro.")
    f = request.files.get("file")
    if not f or not f.filename:
        return err("Nenhum ficheiro recebido.")
    ext = "." + f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ".mp3"
    from ccs.audio import tts
    if ext not in tts.AUDIO_EXT:
        return err("Formato de áudio não suportado.")
    d = pipeline.ep_dir(n)
    dst = d / f"narracao_completa{ext}"
    f.save(dst)
    beats = e["script"]["beats"]
    jid = _start_job("dividir", n, lambda log, prog: {"falas": tts.split_full_narration(dst, beats, d / "voz",
                                                                                         log=log)})
    return ok(job=jid)


@app.post("/api/export/<int:n>")
def export(n):
    try:
        return ok(exports=pipeline.export(n))
    except FileNotFoundError:
        return err("Produz o vídeo primeiro.")


@app.post("/api/canonize/<int:n>")
def canonize(n):
    return ok(changed=memory.canonize(n))


@app.post("/api/choice/<int:n>")
def choice(n):
    memory.set_choice(n, request.json.get("chosen"))
    return ok()


# ------------------------------------------------------------------------------ jobs
def _start_job(kind, n, fn):
    if not _running.acquire(blocking=False):
        abort(409, "Já há uma produção a correr. Espera que termine.")
    jid = uuid.uuid4().hex[:10]
    db.job_create(jid, kind, n)

    def log(msg):
        db.job_update(jid, log_line=str(msg))

    def prog(p, m=None):
        db.job_update(jid, progress=float(p), message=m)

    def run():
        try:
            res = fn(log, prog)
            db.job_update(jid, status="concluído", progress=1.0, message="Concluído", result=res)
        except Exception as e:  # noqa: BLE001
            log(traceback.format_exc())
            db.job_update(jid, status="erro", message=str(e))
        finally:
            _running.release()
    threading.Thread(target=run, daemon=True).start()
    return jid


@app.get("/api/job/<jid>")
def job(jid):
    j = db.job(jid)
    return ok(job=j) if j else err("Job não existe", 404)


@app.errorhandler(409)
def busy(e):
    return err(e.description, 409)


# ------------------------------------------------------------------------------ bibliotecas
@app.get("/api/characters")
def characters():
    return ok(characters=db.characters(), relationships=db.relationships())


@app.put("/api/characters/<cid>")
def update_character(cid):
    c = db.character(cid)
    if not c:
        return err("Não existe", 404)
    c.update({k: v for k, v in request.json.items() if k in ("name", "age", "role", "personality", "voice_style",
                                                              "backstory", "appearance", "active")})
    db.upsert_character(c)
    for p in PREVIEWS_DIR.glob(f"char_{cid}*"):
        p.unlink()
    return ok(character=db.character(cid))


@app.get("/api/locations")
def locations():
    return ok(locations=db.locations())


@app.get("/api/memory")
def mem():
    return ok(events=db.events(), relationships=db.relationships(), items=db.items(),
              choices=db.q("SELECT * FROM choices ORDER BY episode"), state=db.all_state(),
              context=memory.context_for(9999))


@app.get("/img/character/<cid>.png")
def char_img(cid):
    expr = request.args.get("expr", "neutral")
    p = PREVIEWS_DIR / f"char_{cid}_{expr}.png"
    if not p.exists():
        c = db.character(cid)
        if not c:
            abort(404)
        from ccs.render.characters import Rig
        from ccs.render.gfx import vgrad
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 420, 560)
        ctx = cairo.Context(s)
        vgrad(ctx, 0, 0, 420, 560, [(0, "#2b3350"), (1, "#151a2c")])
        Rig(c["appearance"]).draw(ctx, 210, 560 + 150, 760, {"expression": expr, "turn": 0.15})
        s.write_to_png(str(p))
    return send_file(p, mimetype="image/png", max_age=3600)


@app.get("/img/location/<lid>.png")
def loc_img(lid):
    t = request.args.get("time", "day")
    p = PREVIEWS_DIR / f"loc_{lid}_{t}.png"
    if not p.exists():
        l = db.location(lid)
        if not l:
            abort(404)
        from ccs.render.scenery import Painter
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, 270, 480)
        ctx = cairo.Context(s)
        ctx.scale(0.25, 0.25)
        Painter(ctx, l["layout"], t).paint()
        s.write_to_png(str(p))
    return send_file(p, mimetype="image/png", max_age=3600)


@app.get("/img/subtitles.png")
def sub_preview():
    """Pré-visualização das legendas sobre um frame real (usa as definições enviadas na query)."""
    from ccs.render.engine import SUB_DEFAULTS, Engine
    S = dict(SUB_DEFAULTS)
    S.update(db.get_state("subtitle_settings", {}) or {})
    for k in ("size", "y", "max_words"):
        if k in request.args:
            S[k] = int(request.args[k])
    for k in ("color", "highlight", "font"):
        if k in request.args:
            S[k] = request.args[k]
    if "uppercase" in request.args:
        S["uppercase"] = request.args["uppercase"] == "1"
    chars = {k: {"appearance": v["appearance"]} for k, v in memory.characters_map().items()}
    locs = {k: {"layout": v["layout"]} for k, v in memory.locations_map().items()}
    hero = db.get_state("protagonist") if db.get_state("protagonist") in chars else next(iter(chars))
    other = next((k for k in chars if k != hero), hero)
    loc = "rua_glicinias" if "rua_glicinias" in locs else next(iter(locs))
    tl = [{"start": 0, "dur": 3, "location": loc, "time": "sunset", "mood": "warm",
           "camera": {"type": "two_shot", "move": "static"},
           "cast": [{"id": hero, "x": 0.33, "facing": "right"}, {"id": other, "x": 0.68, "facing": "left",
                                                                 "expression": "happy"}]}]
    words = [{"text": "Você", "t0": 0.1, "t1": 0.4}, {"text": "é", "t0": 0.4, "t1": 0.55},
             {"text": "a", "t0": 0.55, "t1": 0.65}, {"text": "cara", "t0": 0.65, "t1": 1.0, "emph": True},
             {"text": "de", "t0": 1.0, "t1": 1.1}]
    eng = Engine(tl, chars, locs, None, words, S, {})
    surf = eng.render(1.05)
    small = cairo.ImageSurface(cairo.FORMAT_RGB24, 360, 640)
    c = cairo.Context(small)
    c.scale(1 / 3, 1 / 3)
    c.set_source_surface(surf, 0, 0)
    c.paint()
    buf = io.BytesIO()
    small.write_to_png(buf)
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


# ------------------------------------------------------------------------------ definições
@app.post("/api/settings/<kind>")
def settings(kind):
    keys = {"voice": "voice_settings", "subtitles": "subtitle_settings", "audio": "audio_settings"}
    if kind not in keys:
        return err("Tipo inválido")
    cur = db.get_state(keys[kind], {}) or {}
    cur.update(request.json or {})
    db.set_state(keys[kind], cur)
    return ok(saved=cur)


@app.post("/api/voice/find")
def voice_find():
    from ccs.audio import tts
    try:
        cands = tts.find_will()
    except Exception as e:  # noqa: BLE001
        return err(str(e))
    if cands:
        db.set_state("will_voice_id", cands[0]["voice_id"])
        db.set_state("will_voice_name", cands[0]["name"])
    return ok(candidates=cands, chosen=cands[0] if cands else None,
              message=None if cands else "A voz Will não foi encontrada na conta. Não vou usar outra voz.")


@app.post("/api/voice/select")
def voice_select():
    j = request.json
    db.set_state("will_voice_id", j["voice_id"])
    db.set_state("will_voice_name", j.get("name"))
    return ok()


@app.get("/api/voice/subscription")
def voice_sub():
    from ccs.audio import tts
    try:
        return ok(subscription=tts.subscription())
    except Exception as e:  # noqa: BLE001
        return err(str(e))


@app.post("/api/voice/test")
def voice_test():
    """Teste curto da voz (gasta ~os caracteres da frase; pede confirmação)."""
    from ccs.audio import tts
    j = request.json
    text = (j.get("text") or "Cheguei a uma cidade onde ninguém me conhecia.")[:200]
    engine = j.get("engine", "eleven")
    if engine == "eleven" and not j.get("confirm"):
        return err(f"Confirma: este teste gasta cerca de {len(text)} créditos ElevenLabs.", 402)
    try:
        wav, words, cached = tts.synth(engine, text, j.get("delivery", "mystery"))
    except Exception as e:  # noqa: BLE001
        return err(str(e))
    rel = wav.relative_to(DATA).as_posix()
    return ok(url=f"/media/{rel}", cached=cached, words=words)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    memory.seed()
    port = int(env("PORT", "5050"))
    print(f"Cartoon City Stories → http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
