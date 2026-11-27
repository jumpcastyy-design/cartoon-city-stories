"""Geradores de episódios.

- ClaudeGenerator: usa a API da Anthropic (pago — só corre com autorização explícita na interface).
- OfflineGenerator: gera um roteiro estruturado a partir de modelos narrativos + memória (grátis, mais simples).
"""
import json
import random
import re

from ..config import env
from . import memory
from .schema import SCHEMA_DOC, normalize

# Preços por 1M tokens (USD) — tabela da Anthropic (nov/2026). Usados só para a estimativa mostrada ao utilizador.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50),
          "claude-fable-5-2": (8.0, 40.0)}

SYSTEM = """És o argumentista principal de "Cartoon City Stories", uma série de animação cartoon vertical (TikTok/Shorts/Reels).
Escreves episódios curtos com narração em primeira pessoa pelo protagonista Teo (voz grave, lenta, confiante, misteriosa).
Língua da narração: português do Brasil, frases curtas e naturais para serem faladas, com pausas ("...") onde fizer sentido.

Regras de escrita:
1. Gancho fortíssimo no 1.º beat (lido em menos de 3 segundos), com camera "zoom_punch".
2. Estrutura: gancho → apresentação → desenvolvimento → problema/acontecimento inesperado → suspense/surpresa → final com gancho para o próximo episódio.
3. Continuidade: respeita TODOS os acontecimentos, relações e objetos da memória. Nunca reinicies a história. Faz consequências das escolhas anteriores.
4. Usa só os ids de personagens e locais fornecidos. Mantém personalidades. Personagens novos não são permitidos (podes referir figurantes na narração, sem os pôr no elenco).
5. Visual: alterna planos (wide, two_shot, medium, close, extreme_close) e planos de detalhe de objetos (prop) a cada 1–3 beats. Um beat = uma frase curta (máx. ~110 caracteres).
6. As falas de outros personagens são narradas pelo Teo ("ela disse: ...") e o campo "speaker" do beat indica quem mexe a boca.
7. Escolhe "delivery" para guiar a voz: hook, mystery (mais pausada), suspense (pausas estratégicas), dialog (natural), serious (firme), funny (ligeiramente mais leve).
8. Marca 1–2 palavras importantes por beat em "emphasis" (serão destacadas nas legendas).
9. Responde APENAS com um objeto JSON válido no formato pedido, sem texto antes ou depois."""


def _beats_for(duration):
    return max(10, min(34, round(duration / 3.6)))


class ClaudeGenerator:
    name = "claude"

    def __init__(self):
        self.model = env("ANTHROPIC_MODEL", "claude-opus-5-5")

    @staticmethod
    def available():
        return bool(env("ANTHROPIC_API_KEY"))

    def build_prompt(self, number, idea, duration):
        ctx = memory.context_for(number)
        return (f"{ctx}\n\n{SCHEMA_DOC}\n\nESCREVE AGORA O EPISÓDIO {number}.\n"
                f"Duração alvo: {duration} segundos (≈{_beats_for(duration)} beats).\n"
                f"Ideia do utilizador para este episódio: {idea or '(livre — continua a história de forma natural)'}\n")

    def estimate(self, number, idea, duration):
        prompt = self.build_prompt(number, idea, duration)
        in_tok = int((len(SYSTEM) + len(prompt)) / 3.2)
        out_tok = 9000  # roteiro (~5–7k) + raciocínio
        pin, pout = PRICES.get(self.model, PRICES["claude-opus-5-5"])
        cost = in_tok / 1e6 * pin + out_tok / 1e6 * pout
        return {"service": "Anthropic (Claude)", "model": self.model, "input_tokens": in_tok,
                "output_tokens_max_est": out_tok, "usd_est": round(cost, 3)}

    def generate(self, number, idea, duration, log=print):
        import anthropic
        client = anthropic.Anthropic()
        prompt = self.build_prompt(number, idea, duration)
        log(f"A pedir o roteiro ao modelo {self.model}…")
        with client.beta.messages.stream(
            model=self.model,
            max_tokens=32000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            system=SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            msg = stream.get_final_message()
        if msg.stop_reason == "refusal":
            raise RuntimeError("O modelo recusou o pedido. Reformula a ideia.")
        if msg.stop_reason == "max_tokens":
            raise RuntimeError("Resposta cortada (max_tokens). Tenta uma duração menor.")
        text = "".join(b.text for b in msg.content if b.type == "text")
        u = msg.usage
        log(f"Tokens usados: entrada {u.input_tokens}, saída {u.output_tokens}")
        ep = _extract_json(text)
        ep["number"] = number
        return ep


def _extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("A resposta não contém JSON.")
    return json.loads(m.group(0))


# ======================================================================================
class OfflineGenerator:
    """Gerador sem IA: monta um episódio coerente com a memória usando modelos de cena.

    Não substitui um argumentista, mas produz roteiros válidos, com continuidade e estrutura correta."""
    name = "offline"

    TOPICS = [
        (("emprego", "trabalho", "trabalhar", "job"), "emprego"),
        (("supermercado", "mercado", "compras", "comprar"), "compras"),
        (("escola", "aula", "professor"), "escola"),
        (("parque", "passeio"), "parque"),
        (("hospital", "médic", "doente"), "hospital"),
        (("polícia", "policia", "delegacia", "roubo"), "policia"),
        (("café", "cafe", "amig"), "amigos"),
        (("segredo", "túnel", "tunel", "mistério", "misterio", "chapéu", "chapeu", "estufa"), "misterio"),
    ]

    PLANS = {
        "emprego": ("lumen", "Edifício Lúmen", "nina", "cafe_lua", "cup",
                    "Eu precisava de um emprego. Dinheiro não cai do céu... nem em Valmira."),
        "compras": ("supermercado", "Supermercado Bom Preço", "bruno", "avenida_principal", "bag",
                    "A geladeira estava vazia. Hora de enfrentar o supermercado."),
        "escola": ("escola", "Escola Municipal", "pipo", "parque_ipes", None,
                   "O Pipo jurou que a escola guardava um segredo sobre a casa dezessete."),
        "parque": ("parque_ipes", "Parque dos Ipês", "celeste", "rua_glicinias", None,
                   "Domingo. Pela primeira vez, decidi só caminhar pela cidade."),
        "hospital": ("hospital", "Hospital São Lucas", "helena", "avenida_principal", None,
                     "Acordei com uma dor de cabeça estranha. E com uma lembrança que não era minha."),
        "policia": ("delegacia", "Delegacia Central", "matias", "avenida_principal", None,
                    "Se alguém sabia da casa dezessete, era a polícia."),
        "amigos": ("cafe_lua", "Café Lua", "nina", "avenida_principal", "cup",
                   "Numa cidade onde ninguém te conhece, um café pode mudar tudo."),
        "misterio": ("tunel_relogio", "a passagem debaixo da torre", "pipo", "praca_central", "flashlight",
                     "O relógio da praça está parado nas três. Sempre esteve."),
    }

    @staticmethod
    def available():
        return True

    def estimate(self, number, idea, duration):
        return {"service": "Gerador offline", "usd_est": 0.0}

    def generate(self, number, idea, duration, log=print):
        rnd = random.Random(f"{number}-{idea}")
        idea_l = (idea or "").lower()
        topic = next((t for keys, t in self.TOPICS if any(k in idea_l for k in keys)), None)
        if topic is None:
            topic = rnd.choice(list(self.PLANS))
        loc, loc_name, friend, loc2, hold, opener = self.PLANS[topic]
        chars = memory.characters_map()
        fname = chars[friend]["name"].split()[0] if friend in chars else "alguém"
        idea_txt = (idea or "").strip().rstrip(".")
        hook = (idea_txt[:1].upper() + idea_txt[1:] + "...") if idea_txt else opener
        if len(hook) > 90:
            hook = hook[:87].rsplit(" ", 1)[0] + "..."
        log(f"Gerador offline: tema '{topic}', local principal '{loc}'.")

        def B(**k):
            return k

        beats = [
            B(location=loc2, time="day", mood="mystery", camera={"type": "close", "move": "zoom_punch", "focus": "teo"},
              cast=[{"id": "teo", "x": 0.5, "expression": "determined"}],
              narration={"speaker": "teo", "text": hook, "delivery": "hook", "emphasis": []}, sfx=["impact"]),
            B(location=loc2, time="day", mood="neutral", camera={"type": "wide", "move": "pan_right"},
              cast=[{"id": "teo", "x": 0.5, "action": "walk", "to": "right", "hold": hold}],
              narration={"speaker": "teo", "text": opener, "delivery": "serious", "emphasis": []}, sfx=["city"],
              transition="whip"),
            B(location=loc, time="day", mood="neutral", camera={"type": "wide", "move": "tilt_up"},
              cast=[{"id": "teo", "x": 0.4, "action": "walk_in", "from": "left", "expression": "neutral"}],
              narration={"speaker": "teo", "text": f"Então fui até {loc_name}.", "delivery": "serious",
                         "emphasis": [loc_name.split()[-1]]}, transition="dip"),
            B(location=loc, time="day", mood="happy", camera={"type": "two_shot", "move": "push_in"},
              cast=[{"id": "teo", "x": 0.32, "facing": "right"},
                    {"id": friend, "x": 0.68, "action": "wave", "facing": "left", "expression": "happy"}],
              speaker=friend,
              narration={"speaker": friend, "text": f"{fname} me reconheceu na hora. Disse: você é o novo do dezessete, né?",
                         "delivery": "dialog", "emphasis": ["dezessete"]}),
            B(location=loc, time="day", mood="funny", camera={"type": "close", "move": "push_in", "focus": "teo"},
              cast=[{"id": "teo", "x": 0.5, "action": "shrug", "expression": "smug"}],
              narration={"speaker": "teo", "text": "Pelo visto, em Valmira as notícias correm mais rápido que eu.",
                         "delivery": "funny", "emphasis": ["notícias"]}, sfx=["pop"]),
            B(location=loc, time="day", mood="tense", camera={"type": "medium", "move": "zoom_punch", "focus": friend},
              cast=[{"id": friend, "x": 0.5, "expression": "worried", "action": "look_around"}], speaker=friend,
              narration={"speaker": friend, "text": "Mas aí o sorriso sumiu. E a voz baixou.", "delivery": "suspense",
                         "emphasis": ["sumiu"]}, sfx=["sting"]),
            B(location=loc, time="day", mood="suspense", camera={"type": "close", "move": "push_in", "focus": friend},
              cast=[{"id": friend, "x": 0.5, "expression": "scared"}], speaker=friend,
              narration={"speaker": friend, "text": "Não conta pra ninguém... mas o homem do chapéu perguntou por você.",
                         "delivery": "suspense", "emphasis": ["chapéu"]}, sfx=["heartbeat"]),
            B(location=loc, time="day", mood="mystery", camera={"type": "extreme_close", "move": "slow_zoom",
                                                                 "focus": "teo"},
              cast=[{"id": "teo", "x": 0.5, "expression": "surprised"}],
              narration={"speaker": "teo", "text": "Por mim. Pelo nome.", "delivery": "mystery", "emphasis": ["nome"]},
              sfx=["low_sting"]),
            B(location="rua_glicinias", time="sunset", mood="mystery", camera={"type": "wide", "move": "push_in"},
              cast=[{"id": "teo", "x": 0.45, "action": "walk_in", "from": "left"}],
              narration={"speaker": "teo", "text": "Voltei pra casa mais rápido do que gostaria de admitir.",
                         "delivery": "serious", "emphasis": ["casa"]}, transition="dip", sfx=["footsteps"]),
            B(location="rua_glicinias", time="sunset", mood="suspense", prop="hat",
              narration={"speaker": "teo", "text": "Na porta do dezessete, alguém tinha deixado um chapéu cinzento.",
                         "delivery": "suspense", "emphasis": ["chapéu", "cinzento"]}, sfx=["sting"],
              transition="flash"),
            B(location="rua_glicinias", time="night", mood="suspense", prop="note",
              prop_text="Amanhã. Três horas. Debaixo do relógio.",
              narration={"speaker": "teo", "text": "Dentro dele, um bilhete: amanhã, três horas, debaixo do relógio.",
                         "delivery": "suspense", "emphasis": ["relógio"]}, sfx=["paper", "clock_tick"]),
            B(location="rua_glicinias", time="night", mood="mystery",
              camera={"type": "close", "move": "slow_zoom", "focus": "teo"},
              cast=[{"id": "teo", "x": 0.5, "expression": "determined", "hold": "note"}],
              narration={"speaker": "teo", "text": "O relógio da praça está parado nas três há vinte anos. Eu vou estar lá.",
                         "delivery": "serious", "emphasis": ["três"]}, sfx=["riser"]),
        ]
        # ajustar ao tamanho pedido: repetir beats de desenvolvimento se for longo, cortar se for curto
        target = _beats_for(duration)
        if len(beats) > target:
            keep = [0, 1, 3, 5, 6, 7, 9, 10, 11]
            beats = [beats[i] for i in keep[:max(6, target)]]
        for i, b in enumerate(beats):
            b["id"] = f"b{i + 1:02d}"
        ids = [b["id"] for b in beats]
        ep = {
            "number": number,
            "title": (idea_txt.upper()[:70] + "!") if idea_txt else f"O RECADO DO CHAPÉU CINZENTO",
            "logline": f"Teo vai a {loc_name} e descobre que o Homem do Chapéu Cinzento sabe o nome dele.",
            "target_duration": duration,
            "beats": beats,
            "music": [{"from": ids[0], "track": "mystery"}, {"from": ids[min(3, len(ids) - 1)], "track": "warm"},
                      {"from": ids[min(5, len(ids) - 1)], "track": "tension"}],
            "end_card": {"text": "CONTINUA…", "sub": "O que espera o Teo debaixo do relógio?"},
            "continuity": {
                "summary": f"Teo foi a {loc_name}, onde {fname} lhe contou que o Homem do Chapéu Cinzento perguntou "
                           f"por ele pelo nome. Em casa, encontrou um chapéu cinzento à porta com um bilhete marcando "
                           f"um encontro às três horas debaixo da Torre do Relógio.",
                "events": [
                    {"description": f"{fname} contou que o Homem do Chapéu perguntou pelo Teo pelo nome.",
                     "characters": [friend, "teo", "chapeu"], "location": loc, "importance": 2},
                    {"description": "Um chapéu cinzento com um bilhete apareceu à porta da casa 17: encontro às 3h "
                                    "debaixo do relógio.", "characters": ["teo", "chapeu"],
                     "location": "rua_glicinias", "importance": 3}],
                "relationships": [{"a": "teo", "b": friend, "kind": "conhecidos", "strength": 45,
                                   "notes": "Partilhou um segredo com o Teo."}],
                "items": [{"id": f"bilhete_relogio_{number}", "name": "Bilhete do relógio", "owner": "teo",
                           "status": "com o Teo", "description": "Amanhã. Três horas. Debaixo do relógio."}],
                "state": {"current_status": "Teo tem um encontro marcado debaixo da Torre do Relógio."},
                "choice": {"question": "O Teo deve ir sozinho ao encontro?",
                           "options": ["Ir sozinho", f"Levar {fname}", "Avisar a polícia"]},
            },
            "publish": {},
        }
        return ep


def get_generator(kind):
    if kind == "claude":
        return ClaudeGenerator()
    return OfflineGenerator()


def finalize(ep, number):
    chars = memory.characters_map()
    locs = memory.locations_map()
    ep["number"] = number
    ep, warns = normalize(ep, chars, locs)
    from ..publish import ensure_publish_meta
    ensure_publish_meta(ep)
    return ep, warns
