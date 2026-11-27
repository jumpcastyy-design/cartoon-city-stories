"""Configuração central. As chaves vêm SEMPRE de variáveis de ambiente / ficheiro .env."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Modo "projeto": a Fábrica de Ideias arranca o estúdio com CCS_DATA (pasta de dados do projeto) e
# CCS_WORLD (world.json com o mundo inventado a partir da ideia). Sem estas variáveis = série de Valmira.
DATA = Path(os.environ["CCS_DATA"]) if os.environ.get("CCS_DATA") else ROOT / "data"
WORLD_FILE = Path(os.environ["CCS_WORLD"]) if os.environ.get("CCS_WORLD") else None
EPISODES_DIR = DATA / "episodes"
CACHE_DIR = DATA / "cache"
PREVIEWS_DIR = DATA / "previews"
DB_PATH = DATA / "ccs.db"

for _d in (DATA, EPISODES_DIR, CACHE_DIR / "tts", PREVIEWS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def _load_dotenv():
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


_load_dotenv()


def env(name, default=None):
    v = os.environ.get(name)
    return v if v not in (None, "") else default


W, H, FPS = 1080, 1920, 30
FONT_SUB = "Arial Black"
FONT_UI = "Segoe UI"
SAMPLE_RATE = 44100
