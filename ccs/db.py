"""Base de dados SQLite: memória e continuidade da série."""
import json
import sqlite3
import threading
import time

from .config import DB_PATH

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS series_state (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS characters (
  id TEXT PRIMARY KEY, name TEXT, age INTEGER, role TEXT, personality TEXT,
  voice_style TEXT, backstory TEXT, appearance TEXT, first_episode INTEGER DEFAULT 0, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS relationships (
  a TEXT, b TEXT, kind TEXT, strength INTEGER, notes TEXT, updated_episode INTEGER DEFAULT 0,
  PRIMARY KEY (a, b));
CREATE TABLE IF NOT EXISTS locations (
  id TEXT PRIMARY KEY, name TEXT, kind TEXT, district TEXT, description TEXT, layout TEXT,
  secret INTEGER DEFAULT 0, discovered_episode INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS episodes (
  number INTEGER PRIMARY KEY, title TEXT, idea TEXT, duration INTEGER, status TEXT,
  script TEXT, summary TEXT, video_path TEXT, meta TEXT, canon INTEGER DEFAULT 0,
  created_at REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, episode INTEGER, description TEXT,
  characters TEXT, location TEXT, importance INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, name TEXT, description TEXT, owner TEXT, status TEXT, first_episode INTEGER);
CREATE TABLE IF NOT EXISTS choices (
  episode INTEGER PRIMARY KEY, question TEXT, options TEXT, chosen TEXT);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, kind TEXT, episode INTEGER, status TEXT, progress REAL,
  message TEXT, log TEXT, result TEXT, created_at REAL, updated_at REAL);
"""

JSON_COLS = {"appearance", "layout", "script", "meta", "characters", "options", "result"}


def connect():
    con = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def init():
    with _lock, connect() as con:
        con.executescript(SCHEMA)


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for k in JSON_COLS & d.keys():
        if isinstance(d[k], str) and d[k]:
            try:
                d[k] = json.loads(d[k])
            except json.JSONDecodeError:
                pass
    return d


def q(sql, args=(), one=False):
    with _lock, connect() as con:
        cur = con.execute(sql, args)
        rows = [_row(r) for r in cur.fetchall()]
    return (rows[0] if rows else None) if one else rows


def x(sql, args=()):
    with _lock, connect() as con:
        cur = con.execute(sql, args)
        con.commit()
        return cur.lastrowid


def j(v):
    return json.dumps(v, ensure_ascii=False)


# ---------- estado da série ----------
def get_state(key, default=None):
    r = q("SELECT value FROM series_state WHERE key=?", (key,), one=True)
    if not r:
        return default
    try:
        return json.loads(r["value"])
    except (json.JSONDecodeError, TypeError):
        return r["value"]


def set_state(key, value):
    x("INSERT INTO series_state(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
      (key, j(value)))


def all_state():
    return {r["key"]: json.loads(r["value"]) for r in q("SELECT key,value FROM series_state")}


# ---------- entidades ----------
def characters(active_only=False):
    sql = "SELECT * FROM characters" + (" WHERE active=1" if active_only else "") + " ORDER BY first_episode, name"
    return q(sql)


def character(cid):
    return q("SELECT * FROM characters WHERE id=?", (cid,), one=True)


def upsert_character(c):
    x("""INSERT INTO characters(id,name,age,role,personality,voice_style,backstory,appearance,first_episode,active)
         VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name, age=excluded.age,
         role=excluded.role, personality=excluded.personality, voice_style=excluded.voice_style,
         backstory=excluded.backstory, appearance=excluded.appearance, active=excluded.active""",
      (c["id"], c["name"], c.get("age"), c.get("role"), c.get("personality"), c.get("voice_style"),
       c.get("backstory"), j(c.get("appearance", {})), c.get("first_episode", 0), c.get("active", 1)))


def locations():
    return q("SELECT * FROM locations ORDER BY secret, district, name")


def location(lid):
    return q("SELECT * FROM locations WHERE id=?", (lid,), one=True)


def upsert_location(l):
    x("""INSERT INTO locations(id,name,kind,district,description,layout,secret,discovered_episode)
         VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name, kind=excluded.kind,
         district=excluded.district, description=excluded.description, layout=excluded.layout,
         secret=excluded.secret""",
      (l["id"], l["name"], l.get("kind"), l.get("district"), l.get("description"), j(l.get("layout", {})),
       int(l.get("secret", 0)), l.get("discovered_episode", 0)))


def relationships():
    return q("SELECT * FROM relationships ORDER BY a, b")


def set_relationship(a, b, kind, strength, notes, ep):
    a, b = sorted([a, b])
    x("""INSERT INTO relationships(a,b,kind,strength,notes,updated_episode) VALUES(?,?,?,?,?,?)
         ON CONFLICT(a,b) DO UPDATE SET kind=excluded.kind, strength=excluded.strength,
         notes=excluded.notes, updated_episode=excluded.updated_episode""", (a, b, kind, strength, notes, ep))


def events(limit=200):
    return q("SELECT * FROM events ORDER BY episode, id LIMIT ?", (limit,))


def items():
    return q("SELECT * FROM items ORDER BY first_episode, name")


def episodes():
    return q("SELECT number,title,idea,duration,status,summary,video_path,meta,canon,created_at,updated_at "
             "FROM episodes ORDER BY number")


def episode(n):
    return q("SELECT * FROM episodes WHERE number=?", (n,), one=True)


def save_episode(n, **fields):
    now = time.time()
    ex = episode(n)
    if not ex:
        x("INSERT INTO episodes(number,status,created_at,updated_at) VALUES(?,?,?,?)", (n, "rascunho", now, now))
    for k, v in fields.items():
        if k in JSON_COLS:
            v = j(v)
        x(f"UPDATE episodes SET {k}=?, updated_at=? WHERE number=?", (v, now, n))


# ---------- jobs ----------
def job_create(jid, kind, ep):
    now = time.time()
    x("INSERT INTO jobs(id,kind,episode,status,progress,message,log,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
      (jid, kind, ep, "a correr", 0.0, "A iniciar…", "", now, now))


def job_update(jid, progress=None, message=None, status=None, result=None, log_line=None):
    cur = q("SELECT * FROM jobs WHERE id=?", (jid,), one=True)
    if not cur:
        return
    log = cur["log"] or ""
    if log_line:
        log += time.strftime("%H:%M:%S ") + log_line + "\n"
    x("UPDATE jobs SET progress=?, message=?, status=?, result=?, log=?, updated_at=? WHERE id=?",
      (cur["progress"] if progress is None else progress, message or cur["message"], status or cur["status"],
       j(result) if result is not None else (j(cur["result"]) if cur["result"] is not None else None),
       log, time.time(), jid))


def job(jid):
    return q("SELECT * FROM jobs WHERE id=?", (jid,), one=True)
