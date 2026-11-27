"""Memória e continuidade da série: semente da base de dados, contexto para novos episódios e canonização."""
import json
from pathlib import Path

from .. import db
from ..world_characters import CHARACTERS, ITEMS, RELATIONSHIPS, SERIES
from ..world_locations import LOCATIONS

EP_DIR = Path(__file__).parent / "episodes"


def seed(force=False):
    db.init()
    if db.get_state("seeded") and not force:
        return False
    for c in CHARACTERS:
        db.upsert_character(c)
    for l in LOCATIONS:
        db.upsert_location(l)
    for a, b, kind, strength, notes in RELATIONSHIPS:
        db.set_relationship(a, b, kind, strength, notes, 0)
    for it in ITEMS:
        db.x("INSERT OR REPLACE INTO items(id,name,description,owner,status,first_episode) VALUES(?,?,?,?,?,?)",
             (it["id"], it["name"], it["description"], it["owner"], it["status"], it["first_episode"]))
    for k, v in SERIES.items():
        db.set_state(k, v)
    db.set_state("seeded", True)
    # roteiro do episódio 1 incluído no sistema
    ep1 = json.loads((EP_DIR / "ep01.json").read_text(encoding="utf-8"))
    if not db.episode(1):
        db.save_episode(1, title=ep1["title"], idea="Episódio piloto incluído no sistema", duration=90,
                        status="roteiro", script=ep1, summary=ep1["continuity"]["summary"])
    return True


def characters_map():
    return {c["id"]: c for c in db.characters()}


def locations_map():
    return {l["id"]: l for l in db.locations()}


def context_for(next_number):
    """Bíblia + memória compacta para o gerador do episódio `next_number` (só usa episódios canónicos anteriores)."""
    st = db.all_state()
    chars = db.characters()
    locs = db.locations()
    prev = [e for e in db.episodes() if e["number"] < next_number and e["canon"]]
    evs = [e for e in db.events() if e["episode"] < next_number]
    rels = db.relationships()
    items = db.items()
    choices = db.q("SELECT * FROM choices WHERE episode < ? ORDER BY episode", (next_number,))
    lines = [f"SÉRIE: {st.get('series_title')} — cidade fictícia de {st.get('city_name')}.",
             f"PREMISSA: {st.get('premise')}",
             f"ESTADO ATUAL: {st.get('current_status')}",
             f"Casa do Teo: {st.get('teo_home')}; emprego: {st.get('teo_job')}; dinheiro: {st.get('teo_money')}",
             "MISTÉRIOS DA TEMPORADA: " + " | ".join(st.get("season_mysteries", [])),
             "", "PERSONAGENS (ids fixos — usa só estes):"]
    for c in chars:
        lines.append(f"- {c['id']}: {c['name']} ({c['age'] or '?'} anos), {c['role']}. {c['personality']} "
                     f"Voz: {c['voice_style']} História: {c['backstory']}")
    lines += ["", "LOCAIS (ids fixos — usa só estes):"]
    for l in locs:
        lines.append(f"- {l['id']}: {l['name']} — {l['description']}" + (" [SECRETO]" if l["secret"] else ""))
    lines += ["", "EPISÓDIOS ANTERIORES:"]
    for e in prev:
        lines.append(f"- Ep.{e['number']} '{e['title']}': {e['summary']}")
    if not prev:
        lines.append("- (nenhum ainda)")
    lines += ["", "ACONTECIMENTOS IMPORTANTES:"]
    for e in evs[-40:]:
        lines.append(f"- [Ep.{e['episode']}] {e['description']}")
    lines += ["", "RELAÇÕES:"]
    for r in rels:
        lines.append(f"- {r['a']} ↔ {r['b']}: {r['kind']} ({r['strength']}/100). {r['notes'] or ''}")
    lines += ["", "OBJETOS IMPORTANTES:"]
    for it in items:
        lines.append(f"- {it['name']} — {it['description']} (dono: {it['owner']}, {it['status']})")
    for ch in choices:
        lines.append(f"ESCOLHA DO PÚBLICO no Ep.{ch['episode']}: {ch['question']} → {ch['chosen'] or 'por decidir'}")
    return "\n".join(lines)


def canonize(number):
    """Torna o episódio oficial: aplica eventos, relações, objetos e estado à memória da série."""
    ep = db.episode(number)
    if not ep or not ep.get("script"):
        raise ValueError("Episódio sem roteiro.")
    if ep["canon"]:
        return False
    cont = ep["script"].get("continuity", {})
    db.x("DELETE FROM events WHERE episode=?", (number,))
    for e in cont.get("events", []):
        db.x("INSERT INTO events(episode,description,characters,location,importance) VALUES(?,?,?,?,?)",
             (number, e.get("description", ""), db.j(e.get("characters", [])), e.get("location"),
              int(e.get("importance", 1))))
    for r in cont.get("relationships", []):
        if r.get("a") and r.get("b"):
            db.set_relationship(r["a"], r["b"], r.get("kind", ""), int(r.get("strength", 50)), r.get("notes", ""),
                                number)
    for it in cont.get("items", []):
        if it.get("id"):
            db.x("INSERT OR REPLACE INTO items(id,name,description,owner,status,first_episode) VALUES(?,?,?,?,?,"
                 "COALESCE((SELECT first_episode FROM items WHERE id=?),?))",
                 (it["id"], it.get("name", it["id"]), it.get("description", ""), it.get("owner"),
                  it.get("status", ""), it["id"], number))
    for k, v in (cont.get("state") or {}).items():
        db.set_state(k, v)
    ch = cont.get("choice")
    if ch:
        db.x("INSERT OR REPLACE INTO choices(episode,question,options,chosen) VALUES(?,?,?,NULL)",
             (number, ch.get("question", ""), db.j(ch.get("options", []))))
    # personagens que entram pela primeira vez
    for b in ep["script"].get("beats", []):
        for c in b.get("cast", []):
            db.x("UPDATE characters SET first_episode=? WHERE id=? AND (first_episode IS NULL OR first_episode=0 "
                 "OR first_episode>?)", (number, c["id"], number))
    db.save_episode(number, canon=1, summary=cont.get("summary", ep.get("summary")))
    db.set_state("last_canon_episode", number)
    return True


def set_choice(number, chosen):
    db.x("UPDATE choices SET chosen=? WHERE episode=?", (chosen, number))
