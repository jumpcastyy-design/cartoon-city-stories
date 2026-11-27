"""Linha de comandos: python cli.py produzir 1 --voz draft --qualidade preview"""
import argparse
import json
import sys

from ccs import db
from ccs.story import memory
from ccs.story.generator import finalize, get_generator


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cartoon City Stories — fábrica de episódios")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("iniciar", help="cria a base de dados com a cidade e o elenco")
    p = sub.add_parser("produzir")
    p.add_argument("ep", type=int)
    p.add_argument("--voz", choices=["eleven", "import", "draft", "mute"], default="draft")
    p.add_argument("--qualidade", choices=["final", "preview"], default="preview")
    p.add_argument("--autorizo-custos", action="store_true", help="autoriza gastar créditos ElevenLabs")
    g = sub.add_parser("gerar")
    g.add_argument("ep", type=int)
    g.add_argument("--ideia", default="")
    g.add_argument("--duracao", type=int, default=75)
    g.add_argument("--motor", choices=["claude", "offline"], default="offline")
    g.add_argument("--autorizo-custos", action="store_true")
    sub.add_parser("will", help="procura a voz Will na conta ElevenLabs (grátis)")
    c = sub.add_parser("canonizar")
    c.add_argument("ep", type=int)
    sub.add_parser("memoria")
    a = ap.parse_args()

    memory.seed()
    if a.cmd == "iniciar":
        print("Base de dados pronta.")
    elif a.cmd == "produzir":
        from ccs import pipeline
        epr = db.episode(a.ep)
        ep, warns = finalize(epr["script"], a.ep)
        for w in warns:
            print("AVISO:", w)
        db.save_episode(a.ep, script=ep)
        res = pipeline.produce(a.ep, engine=a.voz, quality=a.qualidade, confirm_paid=a.autorizo_custos,
                               progress=lambda p, m=None: print(f"[{p * 100:5.1f}%] {m or ''}"))
        print(json.dumps(res, ensure_ascii=False, indent=1))
    elif a.cmd == "gerar":
        gen = get_generator(a.motor)
        est = gen.estimate(a.ep, a.ideia, a.duracao)
        print("Estimativa:", est)
        if a.motor == "claude" and not a.autorizo_custos:
            sys.exit("Usa --autorizo-custos para confirmar o gasto.")
        ep = gen.generate(a.ep, a.ideia, a.duracao)
        ep, warns = finalize(ep, a.ep)
        for w in warns:
            print("AVISO:", w)
        db.save_episode(a.ep, title=ep["title"], idea=a.ideia, duration=a.duracao, status="roteiro", script=ep,
                        summary=ep.get("continuity", {}).get("summary"))
        print(f"Roteiro do episódio {a.ep} guardado: {ep['title']} ({len(ep['beats'])} beats)")
    elif a.cmd == "will":
        from ccs.audio import tts
        print(json.dumps(tts.find_will(), ensure_ascii=False, indent=1))
    elif a.cmd == "canonizar":
        print("Canonizado." if memory.canonize(a.ep) else "Já era canónico.")
    elif a.cmd == "memoria":
        print(memory.context_for(99))


if __name__ == "__main__":
    main()
