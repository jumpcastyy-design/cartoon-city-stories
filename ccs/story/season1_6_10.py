"""Roteiros dos episódios 6–10 da 1.ª temporada (Valmira). Executar: python -m ccs.story.season1_6_10

Gera ccs/story/episodes/ep06.json … ep10.json. Atalhos:
  C(cam, move, focus) = câmara · P(id, x, **kw) = personagem · N(texto, delivery, [ênfase], speaker)
"""
import json
from pathlib import Path

OUT = Path(__file__).parent / "episodes"
TAGS = ["#cartooncitystories", "#animação", "#historias", "#misterio", "#storytime", "#desenhoanimado", "#serie",
        "#fyp", "#shorts"]


def C(t="wide", m="push_in", f=None):
    return {"type": t, "move": m, **({"focus": f} if f else {})}


def P(cid, x=0.5, **kw):
    return {"id": cid, "x": x, **kw}


def N(text, d="serious", emph=(), spk="teo"):
    return {"speaker": spk, "text": text, "delivery": d, "emphasis": list(emph)}


def shot(loc, time, mood, cam, cast, nar, sfx=(), tr="cut", speaker=None, **kw):
    b = {"location": loc, "time": time, "mood": mood, "camera": cam, "cast": cast, "narration": nar,
         "sfx": list(sfx), "transition": tr}
    if speaker:
        b["speaker"] = speaker
    b.update(kw)
    return b


def prop(loc, time, mood, name, nar, text=None, sfx=(), tr="cut"):
    b = {"location": loc, "time": time, "mood": mood, "prop": name, "narration": nar, "sfx": list(sfx),
         "transition": tr}
    if text:
        b["prop_text"] = text
    return b


def episode(n, title, logline, beats, music, end_sub, cont, desc, end_text="CONTINUA…"):
    for i, b in enumerate(beats):
        b["id"] = f"b{i + 1:02d}"
    beats[-1]["end_hold"] = 2.4
    return {"number": n, "title": title, "logline": logline, "target_duration": 100, "beats": beats,
            "music": [{"from": f"b{k:02d}", "track": t} for k, t in music],
            "end_card": {"text": end_text, "sub": end_sub}, "continuity": cont,
            "publish": {"title": f"{title} | Cartoon City Stories Ep.{n}", "description": desc, "hashtags": TAGS}}


def ev(desc, chars, loc, imp=2):
    return {"description": desc, "characters": chars, "location": loc, "importance": imp}


def rel(a, b, kind, s, notes):
    return {"a": a, "b": b, "kind": kind, "strength": s, "notes": notes}


# =====================================================================================================  EP 6
ep6 = episode(
    6, "O HOMEM DO CHAPÉU FUGIU… E DEIXOU CAIR ISTO!",
    "Teo persegue o Homem do Chapéu, encontra uma segunda chave com um crachá da Lúmen e o Ernesto confessa que foi pago para fechar a casa 17.",
    [
        shot("parque_ipes", "sunset", "suspense", C("close", "zoom_punch", "teo"), [P("teo", expression="determined")],
             N("Dessa vez, eu não deixei o homem do chapéu sumir. Eu corri.", "hook", ["corri"]), ["impact"]),
        shot("parque_ipes", "sunset", "tense", C("wide", "pan_right"),
             [P("chapeu", 0.62, action="run_out", to="right", delay=0.2), P("teo", 0.3, action="run_in", **{"from": "left"}, expression="determined")],
             N("Ele atravessou o parque como quem conhece cada pedra do caminho.", "suspense", ["pedra"]), ["footsteps"]),
        shot("avenida_principal", "sunset", "tense", C("wide", "pan_left"),
             [P("teo", 0.5, action="run_in", **{"from": "right"}, expression="determined")],
             N("Avenida Principal. Rua das Glicínias. Ele sempre um passo na minha frente.", "suspense", ["passo"]), ["footsteps", "city"], "whip"),
        shot("rua_glicinias", "sunset", "mystery", C("medium", "push_in", "chapeu"),
             [P("chapeu", 0.5, action="walk_out", to="right", delay=0.6)],
             N("Até que, na esquina da minha própria rua... ele simplesmente não estava mais lá.", "mystery", ["esquina"]), ["wind"]),
        prop("rua_glicinias", "sunset", "suspense", "key",
             N("No chão, ele tinha deixado cair uma chave. Igual à minha.", "suspense", ["Igual"]), sfx=["keys"], tr="flash"),
        shot("rua_glicinias", "sunset", "suspense", C("close", "push_in", "teo"), [P("teo", expression="shocked")],
             N("Então foi ele quem entrou na casa dezessete antes de mim.", "suspense", ["ele"])),
        prop("rua_glicinias", "sunset", "mystery", "note",
             N("Presa na chave, um crachá antigo da Lúmen. Com um nome quase apagado.", "mystery", ["Lúmen"]),
             text="LÚMEN — Eng. R. Vargas", sfx=["paper"]),
        shot("rua_glicinias", "sunset", "suspense", C("extreme_close", "slow_zoom", "teo"), [P("teo", expression="surprised")],
             N("R. Vargas.", "suspense", ["Vargas"]), ["heartbeat"], "dip"),
        shot("rua_glicinias", "night", "suspense", C("wide", "push_in"),
             [P("ernesto", 0.42, action="look_around", hold="flashlight", expression="worried"),
              P("teo", 0.78, action="walk_in", **{"from": "right"}, facing="left")],
             N("Quando cheguei em casa, alguém estava mexendo na minha porta.", "suspense", ["porta"]), ["door_creak"]),
        shot("rua_glicinias", "night", "funny", C("two_shot", "zoom_punch"),
             [P("ernesto", 0.32, facing="right", expression="shocked", sweat=True, hold="flashlight"),
              P("teo", 0.68, facing="left", action="cross_arms", expression="suspicious")],
             N("Era o seu Ernesto. Com uma lanterna e cara de quem foi pego no flagra.", "funny", ["flagra"]), ["pop"]),
        shot("rua_glicinias", "night", "funny", C("medium", "push_in", "ernesto"),
             [P("ernesto", action="shake_head", expression="worried", sweat=True)],
             N("Ele gaguejou: eu só vim ver se estava tudo bem.", "dialog", ["bem"], "ernesto"), speaker="ernesto"),
        shot("rua_glicinias", "night", "tense", C("close", "push_in", "teo"),
             [P("teo", action="give", hold="key", expression="determined")],
             N("Mostrei a chave. E o crachá. E esperei.", "serious", ["esperei"])),
        shot("rua_glicinias", "night", "sad", C("medium", "slow_zoom", "ernesto"),
             [P("ernesto", action="sigh", expression="sad")],
             N("Ele sentou no degrau e, pela primeira vez, falou a verdade.", "serious", ["verdade"]), tr="dip"),
        shot("rua_glicinias", "night", "tense", C("close", "push_in", "ernesto"), [P("ernesto", expression="worried")],
             N("Em dois mil e seis, homens da Lúmen me pagaram pra trancar esta casa. E esquecer quem morava aqui.", "dialog", ["Lúmen"], "ernesto"),
             ["low_sting"], speaker="ernesto"),
        shot("rua_glicinias", "night", "suspense", C("extreme_close", "slow_zoom", "ernesto"), [P("ernesto", expression="scared", sweat=True)],
             N("E pra dizer a todo mundo que eu tinha jogado a chave fora.", "dialog", ["chave"], "ernesto"), speaker="ernesto"),
        shot("rua_glicinias", "night", "tense", C("close", "push_in", "teo"), [P("teo", expression="angry")],
             N("Vinte anos de silêncio. Comprados com dinheiro.", "serious", ["dinheiro"])),
        shot("rua_glicinias", "night", "sad", C("close", "slow_zoom", "ernesto"), [P("ernesto", expression="sad", tear=True)],
             N("Ele disse: eu me arrependo todo dia, menino. O seu pai era um homem bom.", "dialog", ["pai"], "ernesto"), speaker="ernesto"),
        shot("rua_glicinias", "night", "suspense", C("extreme_close", "zoom_punch", "teo"), [P("teo", expression="surprised")],
             N("Era. Ele disse era.", "suspense", ["era"]), ["sting"]),
        prop("casa17_int", "night", "mystery", "photo",
             N("Olhei de novo a foto. O homem ao meu lado usava um crachá. Da Lúmen.", "mystery", ["crachá"]),
             text="Valmira, 2006", tr="flash"),
        shot("casa17_int", "night", "mystery", C("close", "push_in", "teo"), [P("teo", expression="determined")],
             N("O meu pai trabalhava na empresa mais poderosa da cidade.", "serious", ["poderosa"])),
        shot("lumen", "night", "suspense", C("wide", "tilt_up"), [P("teo", 0.5, facing="front", expression="determined")],
             N("E alguma coisa me dizia que a resposta estava lá dentro.", "suspense", ["dentro"]), ["wind"], "dip"),
        shot("lumen", "night", "mystery", C("close", "slow_zoom", "teo"), [P("teo", expression="smug")],
             N("Só faltava descobrir como entrar.", "serious", ["entrar"]), ["riser"]),
    ],
    [(1, "tension"), (5, "mystery"), (9, "tension"), (10, "funny"), (13, "sad"), (14, "tension"), (17, "sad"),
     (19, "mystery"), (21, "tension")],
    "Como o Teo vai entrar na Lúmen?",
    {
        "summary": "Teo perseguiu o Homem do Chapéu pela cidade até à Rua das Glicínias, onde o homem desapareceu e deixou cair uma chave igual à do Teo, presa a um crachá antigo da Lúmen com o nome 'Eng. R. Vargas'. À noite, Teo apanhou o Ernesto a mexer na porta da casa 17. O Ernesto confessou que em 2006 homens da Lúmen lhe pagaram para trancar a casa, esquecer a família e dizer que tinha deitado a chave fora; disse que o pai do Teo 'era' um homem bom. Na fotografia de 2006, o pai usa um crachá da Lúmen.",
        "events": [
            ev("O Homem do Chapéu deixou cair uma segunda chave da casa 17, com um crachá da Lúmen: 'Eng. R. Vargas'.", ["chapeu", "teo"], "rua_glicinias", 3),
            ev("O Ernesto confessou que em 2006 a Lúmen lhe pagou para trancar a casa 17 e mentir sobre a chave.", ["ernesto", "teo"], "rua_glicinias", 3),
            ev("O pai do Teo (R. Vargas) era engenheiro da Lúmen.", ["teo"], "casa17_int", 3),
        ],
        "relationships": [rel("teo", "ernesto", "senhorio arrependido", 35, "Confessou que foi pago pela Lúmen.")],
        "items": [{"id": "segunda_chave", "name": "Segunda chave da casa 17 + crachá da Lúmen", "owner": "teo",
                   "status": "com o Teo", "description": "Caiu ao Homem do Chapéu. Crachá: 'LÚMEN — Eng. R. Vargas'."}],
        "state": {"current_status": "O Teo sabe que o pai trabalhava na Lúmen e que a empresa pagou para fechar a casa 17. Quer entrar na Lúmen."},
        "choice": {"question": "Como o Teo deve entrar na Lúmen?", "options": ["Pedir ajuda à Nina", "Pelo túnel da torre", "Fingir que vai a uma entrevista"]},
    },
    "Persegui o homem do chapéu… e ele deixou cair uma chave da minha casa, com um crachá da Lúmen e o nome do meu pai. E o senhorio confessou tudo. Episódio 6 de Cartoon City Stories.",
)

# =====================================================================================================  EP 7
ep7 = episode(
    7, "A JORNALISTA DO CAFÉ DESCOBRIU O SEGREDO DA LÚMEN!",
    "O caderno da Nina liga os nomes do túnel aos funcionários da Lúmen. O Pipo leva-os pelo túnel até uma porta da Lúmen que abre com o relógio. Ao voltarem, a casa 17 foi assaltada.",
    [
        shot("cafe_lua", "dawn", "funny", C("close", "zoom_punch", "teo"), [P("teo", expression="smug", hold="cup")],
             N("Pra entrar na Lúmen, eu precisava de um plano. A Nina tinha três.", "hook", ["três"]), ["impact"]),
        shot("cafe_lua", "dawn", "funny", C("two_shot", "push_in"),
             [P("teo", 0.3, facing="right", expression="worried"), P("nina", 0.7, facing="left", action="laugh", hold="cup")],
             N("O primeiro era fingir que a gente ia entregar café. O segundo envolvia uma peruca.", "funny", ["peruca"], "nina"),
             ["pop"], speaker="nina"),
        shot("cafe_lua", "dawn", "funny", C("close", "push_in", "teo"), [P("teo", action="sigh", expression="tired")],
             N("O terceiro, felizmente, era só abrir o caderno dela.", "funny", ["caderno"])),
        prop("cafe_lua", "dawn", "mystery", "note",
             N("Ela anotava todos os mistérios da cidade. E um deles tinha a data de dois mil e seis.", "mystery", ["mistérios"]),
             text="2006 — 14 funcionários da Lúmen sumiram", sfx=["paper"], tr="flash"),
        shot("cafe_lua", "dawn", "tense", C("medium", "push_in", "nina"), [P("nina", action="think", expression="thinking")],
             N("Catorze funcionários da Lúmen deixaram Valmira na mesma semana. Sem se despedir.", "dialog", ["Catorze"], "nina"),
             speaker="nina"),
        shot("cafe_lua", "dawn", "suspense", C("extreme_close", "zoom_punch", "teo"), [P("teo", expression="shocked")],
             N("Os nomes do túnel. Eram eles.", "suspense", ["eles"]), ["sting"]),
        shot("cafe_lua", "dawn", "suspense", C("close", "push_in", "nina"), [P("nina", action="look_around", expression="worried")],
             N("E todos trabalhavam no mesmo setor do seu pai: o laboratório de águas.", "dialog", ["águas"], "nina"),
             speaker="nina", tr="whip"),
        shot("escola", "day", "funny", C("wide", "push_in"),
             [P("teo", 0.3, facing="right"), P("pipo", 0.7, action="run_in", **{"from": "right"}, facing="left", expression="joy")],
             N("Quem sabia o caminho até a Lúmen era o garoto mais curioso da cidade.", "funny", ["curioso"]), ["laugh_kid"]),
        shot("escola", "day", "funny", C("medium", "zoom_punch", "pipo"), [P("pipo", action="jump", expression="joy")],
             N("O Pipo jurou: o túnel da torre vai até o porão da Lúmen!", "dialog", ["porão"], "pipo"), ["boing"], speaker="pipo"),
        shot("escola", "day", "funny", C("close", "push_in", "pipo"), [P("pipo", action="hands_hips", expression="smug")],
             N("Ele disse que já tinha ido até lá. Duas vezes. Uma delas sem chorar.", "funny", ["chorar"], "pipo"),
             speaker="pipo", tr="dip"),
        shot("tunel_relogio", "night", "suspense", C("wide", "push_in"),
             [P("teo", 0.3, hold="flashlight", expression="determined"), P("nina", 0.52, expression="worried"),
              P("pipo", 0.74, action="shiver", expression="scared")],
             N("Naquela noite, nós três entramos no túnel.", "suspense", ["três"]), ["footsteps", "room_tone"]),
        shot("tunel_relogio", "night", "mystery", C("medium", "push_in", "pipo"), [P("pipo", action="point", expression="surprised")],
             N("No fim do túnel, tinha uma porta de metal com o símbolo da Lúmen.", "mystery", ["Lúmen"])),
        prop("tunel_relogio", "night", "funny", "door", N("Trancada. Claro.", "funny", ["Claro"])),
        shot("tunel_relogio", "night", "mystery", C("close", "push_in", "teo"), [P("teo", action="think", hold="flashlight", expression="thinking")],
             N("Mas a fechadura tinha uma forma estranha. Redonda. Do tamanho de um relógio.", "mystery", ["relógio"])),
        prop("tunel_relogio", "night", "suspense", "clock",
             N("O relógio do meu pai encaixou perfeitamente.", "suspense", ["perfeitamente"]), sfx=["unlock"], tr="flash"),
        shot("tunel_relogio", "night", "suspense", C("wide", "shake"),
             [P("teo", 0.3, expression="shocked"), P("nina", 0.52, expression="scared"), P("pipo", 0.74, action="jump", expression="shocked")],
             N("E aí, de algum lugar acima da gente, um alarme começou a tocar.", "suspense", ["alarme"]), ["phone_buzz", "sting"]),
        shot("tunel_relogio", "night", "suspense", C("close", "zoom_punch", "nina"), [P("nina", action="point", expression="scared")],
             N("A Nina gritou: corre!", "dialog", ["corre"], "nina"), speaker="nina"),
        shot("tunel_relogio", "night", "tense", C("wide", "pan_left"),
             [P("teo", 0.45, action="run_out", to="left", delay=0.1), P("nina", 0.6, action="run_out", to="left", delay=0.3),
              P("pipo", 0.75, action="run_out", to="left", delay=0.5)],
             N("A gente correu pela escuridão, sem olhar pra trás.", "suspense", ["correu"]), ["footsteps"], "whip"),
        shot("rua_glicinias", "night", "hope", C("wide", "push_in"),
             [P("teo", 0.3, action="sigh", expression="tired"), P("nina", 0.52, expression="tired"), P("pipo", 0.74, action="laugh")],
             N("Só paramos na Rua das Glicínias. Sem fôlego. Mas inteiros.", "serious", ["inteiros"])),
        prop("rua_glicinias", "night", "suspense", "door",
             N("Até eu ver a porta da minha casa. Aberta.", "suspense", ["Aberta"]), sfx=["door_creak", "sting"], tr="dip"),
        shot("casa17_int", "night", "suspense", C("wide", "slow_zoom"), [P("teo", 0.5, action="look_around", expression="shocked")],
             N("Lá dentro, tudo revirado. E a fotografia de dois mil e seis tinha sumido.", "suspense", ["sumido"]), ["low_sting"]),
        shot("casa17_int", "night", "mystery", C("close", "slow_zoom", "teo"), [P("teo", expression="determined")],
             N("Alguém da Lúmen já sabia exatamente quem eu era.", "serious", ["Lúmen"]), ["riser"]),
    ],
    [(1, "funny"), (4, "mystery"), (6, "tension"), (8, "funny"), (11, "mystery"), (16, "tension"), (19, "hope"),
     (20, "tension"), (22, "mystery")],
    "Quem levou a fotografia?",
    {
        "summary": "O caderno da Nina mostrou que em 2006 catorze funcionários do laboratório de águas da Lúmen — o setor do pai do Teo — deixaram Valmira na mesma semana: são os nomes riscados no túnel. O Pipo garantiu que o túnel da torre vai até ao porão da Lúmen e os três foram lá de noite. No fim do túnel havia uma porta de metal da Lúmen com uma fechadura redonda; o relógio do pai encaixou, mas disparou um alarme e eles fugiram. Ao chegar a casa, o Teo encontrou a porta aberta, tudo revirado e a fotografia de 2006 roubada.",
        "events": [
            ev("Em 2006, catorze funcionários do laboratório de águas da Lúmen deixaram Valmira na mesma semana; são os nomes do túnel.", ["nina", "teo"], "cafe_lua", 3),
            ev("O túnel da torre liga a uma porta de metal da Lúmen; o relógio do pai encaixa na fechadura, mas disparou um alarme.", ["teo", "nina", "pipo"], "tunel_relogio", 3),
            ev("A casa 17 foi assaltada e a fotografia de 2006 foi roubada.", ["teo"], "casa17_int", 3),
        ],
        "relationships": [rel("teo", "pipo", "amigos", 45, "Guiou-os pelo túnel."),
                          rel("teo", "nina", "amigos", 68, "Investiga com ele.")],
        "items": [{"id": "foto_2006", "name": "Fotografia de 2006", "owner": None, "status": "roubada",
                   "description": "Roubada da casa 17 depois do alarme na Lúmen."}],
        "state": {"current_status": "A Lúmen sabe que o Teo anda a investigar. A fotografia de 2006 foi roubada da casa 17."},
        "choice": {"question": "O que o Teo deve fazer agora?", "options": ["Ir à polícia", "Esconder o relógio", "Voltar ao túnel"]},
    },
    "O caderno da barista ligou os nomes do túnel à Lúmen… e o relógio do meu pai abriu uma porta secreta. Mas quando voltei a casa, alguém tinha levado a única foto que eu tinha. Episódio 7 de Cartoon City Stories.",
)

# =====================================================================================================  EP 8
ep8 = episode(
    8, "O POLICIAL ME CONTOU QUEM MANDOU ENCERRAR O CASO!",
    "O Matias revela que a ordem para encerrar o caso veio da prefeitura a pedido do diretor da Lúmen. Com a ajuda do Bruno, o Teo destrava o relógio da torre — mas a gaveta secreta está vazia.",
    [
        shot("delegacia_int", "day", "tense", C("close", "zoom_punch", "teo"), [P("teo", expression="angry")],
             N("Roubaram a única foto que eu tinha do meu pai. Então fui direto à polícia.", "hook", ["Roubaram"]), ["impact"]),
        shot("delegacia_int", "day", "tense", C("two_shot", "push_in"),
             [P("teo", 0.3, facing="right", expression="worried"), P("matias", 0.7, facing="left", action="cross_arms", expression="thinking")],
             N("O Agente Matias ouviu tudo calado. Depois fechou a porta do gabinete.", "serious", ["porta"]), ["door_creak"]),
        shot("delegacia_int", "day", "suspense", C("close", "push_in", "matias"), [P("matias", action="look_around", expression="worried")],
             N("Ele disse: a ordem pra encerrar o seu caso veio da prefeitura.", "dialog", ["prefeitura"], "matias"), speaker="matias"),
        shot("delegacia_int", "day", "suspense", C("extreme_close", "zoom_punch", "matias"), [P("matias", expression="determined")],
             N("A pedido do diretor da Lúmen.", "suspense", ["diretor"], "matias"), ["sting"], speaker="matias"),
        prop("delegacia_int", "day", "mystery", "note",
             N("Então tirou uma pasta escondida atrás do arquivo. Uma cópia que ele guardou por vinte anos.", "mystery", ["vinte"]),
             text="Cópia — Processo 17/2006", sfx=["paper"]),
        shot("delegacia_int", "day", "hope", C("close", "push_in", "teo"), [P("teo", expression="surprised")],
             N("Ele também nunca tinha desistido.", "serious", ["desistido"])),
        shot("delegacia_int", "day", "warm", C("wide", "push_in"),
             [P("teo", 0.25, facing="right"), P("matias", 0.5, facing="right", expression="happy"),
              P("helena", 0.76, action="walk_in", **{"from": "right"}, facing="left", expression="worried")],
             N("Foi aí que a Doutora Helena entrou. Os dois se conheciam desde a escola.", "mystery", ["escola"]), ["footsteps"]),
        shot("delegacia_int", "day", "sad", C("medium", "push_in", "helena"), [P("helena", action="sigh", expression="sad")],
             N("Ela contou tudo o que sabia. Da noite da chuva até a carta.", "dialog", ["carta"], "helena"), speaker="helena"),
        shot("delegacia_int", "day", "tense", C("close", "push_in", "matias"), [P("matias", action="nod", expression="determined")],
             N("O Matias disse: com o seu depoimento, eu reabro o caso. Mas preciso de provas.", "dialog", ["provas"], "matias"),
             speaker="matias"),
        shot("delegacia_int", "day", "mystery", C("medium", "pan_left", "teo"), [P("teo", action="think", expression="thinking")],
             N("Provas. O meu pai deve ter escondido alguma coisa. Mas onde?", "serious", ["onde"]), tr="whip"),
        prop("praca_central", "day", "mystery", "clock",
             N("O relógio dele estava parado nas três. A torre também. Não podia ser coincidência.", "mystery", ["coincidência"]),
             sfx=["clock_tick"]),
        shot("praca_central", "day", "neutral", C("wide", "push_in"),
             [P("teo", 0.3, action="walk_in", **{"from": "left"}, facing="right"), P("bruno", 0.7, action="cross_arms", facing="left", expression="suspicious")],
             N("Pra mexer na torre, eu precisava de alguém que entendesse de engrenagens.", "serious", ["engrenagens"])),
        shot("praca_central", "day", "tense", C("medium", "zoom_punch", "bruno"), [P("bruno", action="cross_arms", expression="angry")],
             N("O Bruno cruzou os braços: aqui a gente não ajuda estranho.", "dialog", ["estranho"], "bruno"), speaker="bruno"),
        shot("praca_central", "day", "funny", C("two_shot", "push_in"),
             [P("bruno", 0.3, facing="right", expression="surprised"),
              P("celeste", 0.7, action="hands_hips", facing="left", expression="angry")],
             N("Até a Dona Celeste aparecer com as mãos na cintura: ele não é estranho. É vizinho.", "funny", ["vizinho"], "celeste"),
             ["pop"], speaker="celeste"),
        shot("praca_central", "day", "funny", C("close", "push_in", "bruno"), [P("bruno", action="shrug", expression="tired")],
             N("O Bruno suspirou e foi buscar a caixa de ferramentas.", "funny", ["ferramentas"]), tr="dip"),
        shot("praca_central", "night", "suspense", C("wide", "tilt_up"),
             [P("teo", 0.3, hold="flashlight", expression="determined"), P("bruno", 0.7, expression="neutral")],
             N("À meia-noite, subimos na torre do relógio.", "suspense", ["meia-noite"]), ["wind", "clock_tick"]),
        shot("praca_central", "night", "suspense", C("medium", "push_in", "bruno"), [P("bruno", action="knock", expression="determined")],
             N("O Bruno destravou a engrenagem. E o ponteiro se mexeu pela primeira vez em vinte anos.", "suspense", ["mexeu"])),
        prop("praca_central", "night", "suspense", "clock",
             N("Quando ele parou de novo nas três... ouvimos um clique.", "suspense", ["clique"]), sfx=["unlock"], tr="flash"),
        shot("praca_central", "night", "mystery", C("close", "push_in", "teo"), [P("teo", expression="surprised", hold="flashlight")],
             N("Atrás do mostrador, uma gaveta escondida se abriu.", "mystery", ["gaveta"])),
        shot("praca_central", "night", "suspense", C("extreme_close", "zoom_punch", "teo"), [P("teo", expression="shocked")],
             N("Estava vazia.", "suspense", ["vazia"]), ["low_sting"]),
        shot("praca_central", "night", "suspense", C("wide", "slow_zoom"),
             [P("chapeu", 0.75, action="walk_out", to="right", delay=1.2)],
             N("Alguém tinha chegado antes. E lá embaixo, na praça, uma sombra de chapéu ia embora.", "suspense", ["chapéu"]),
             ["wind"], "dip"),
        shot("praca_central", "night", "mystery", C("close", "slow_zoom", "teo"), [P("teo", expression="determined")],
             N("Ele tinha as provas. Agora eu precisava dele.", "serious", ["provas"]), ["riser"]),
    ],
    [(1, "tension"), (5, "mystery"), (7, "warm"), (9, "tension"), (12, "city"), (14, "funny"), (16, "tension"),
     (19, "mystery"), (20, "tension")],
    "O homem do chapéu vai devolver as provas?",
    {
        "summary": "O Agente Matias revelou que a ordem para encerrar o caso Vargas veio da prefeitura, a pedido do diretor da Lúmen, e mostrou uma cópia do processo que guardou durante vinte anos. A Dra. Helena chegou e deu o seu depoimento; o Matias pode reabrir o caso, mas precisa de provas. O Teo percebeu que o relógio parado nas três e a torre parada nas três estão ligados. O Bruno recusou ajudar um 'estranho' até a Dona Celeste dizer que o Teo é vizinho. À meia-noite, o Bruno destravou o relógio da torre; ao voltar às três, abriu-se uma gaveta secreta — vazia. Na praça, o Homem do Chapéu afastava-se: ele tem as provas.",
        "events": [
            ev("A ordem para encerrar o caso Vargas veio da prefeitura, a pedido do diretor da Lúmen.", ["matias", "teo"], "delegacia_int", 3),
            ev("O Matias guardou uma cópia do processo 17/2006; com o depoimento da Helena pode reabrir o caso, se houver provas.", ["matias", "helena", "teo"], "delegacia_int", 3),
            ev("O Bruno ajudou o Teo depois de a Dona Celeste dizer que ele é vizinho.", ["bruno", "celeste", "teo"], "praca_central", 2),
            ev("Pôr o relógio da torre nas três abre uma gaveta secreta; estava vazia. O Homem do Chapéu levou as provas.", ["teo", "bruno", "chapeu"], "praca_central", 3),
        ],
        "relationships": [rel("teo", "matias", "aliados", 60, "Vai reabrir o caso."),
                          rel("teo", "bruno", "vizinhos", 45, "Ajudou na torre."),
                          rel("matias", "helena", "amigos", 70, "Trabalham juntos no caso.")],
        "items": [{"id": "copia_processo", "name": "Cópia do processo 17/2006", "owner": "matias", "status": "na delegacia",
                   "description": "Guardada pelo Matias durante vinte anos."}],
        "state": {"current_status": "O caso pode ser reaberto com provas. As provas estavam na torre e foram levadas pelo Homem do Chapéu."},
        "choice": {"question": "Como o Teo deve encontrar o homem do chapéu?", "options": ["Esperar na torre", "Voltar ao túnel", "Pedir ajuda ao Pipo"]},
    },
    "O policial contou-me quem mandou encerrar o caso do meu pai… e o relógio da torre escondia uma gaveta secreta. Só que alguém chegou primeiro. Episódio 8 de Cartoon City Stories.",
)

# =====================================================================================================  EP 9
ep9 = episode(
    9, "O HOMEM DO CHAPÉU FALOU COMIGO PELA PRIMEIRA VEZ!",
    "No túnel, o Homem do Chapéu entrega ao Teo as provas contra a Lúmen. Fogem da segurança da empresa até à estufa abandonada onde ele vive — e ele tira o chapéu.",
    [
        shot("praca_central", "night", "suspense", C("close", "zoom_punch", "teo"), [P("teo", expression="determined")],
             N("Vinte anos de silêncio. E o homem do chapéu finalmente ia ter que falar comigo.", "hook", ["falar"]), ["impact"]),
        shot("tunel_relogio", "night", "suspense", C("wide", "push_in"),
             [P("teo", 0.5, action="walk_in", **{"from": "left"}, hold="flashlight", expression="determined")],
             N("Segui a sombra dele de novo pro túnel debaixo da torre.", "suspense", ["túnel"]), ["footsteps", "room_tone"], "dip"),
        shot("tunel_relogio", "night", "mystery", C("medium", "slow_zoom", "chapeu"), [P("chapeu", facing="front")],
             N("Dessa vez, ele não fugiu. Ficou parado, me esperando.", "mystery", ["esperando"])),
        shot("tunel_relogio", "night", "tense", C("two_shot", "push_in"),
             [P("teo", 0.3, facing="right", hold="flashlight", expression="angry"), P("chapeu", 0.7, facing="left")],
             N("Eu disse: eu sei que foi você. A chave, o relógio, a casa.", "serious", ["você"])),
        shot("tunel_relogio", "night", "mystery", C("close", "push_in", "chapeu"), [P("chapeu", action="give", hold="letter")],
             N("Ele levantou a mão devagar e me entregou uma caixa de metal.", "mystery", ["caixa"])),
        prop("tunel_relogio", "night", "mystery", "letter",
             N("Dentro, relatórios do laboratório de águas da Lúmen. Assinados pelo meu pai.", "mystery", ["pai"]),
             text="Relatório — Laboratório de Águas — Lúmen, 2006", sfx=["paper"], tr="flash"),
        shot("tunel_relogio", "night", "suspense", C("extreme_close", "zoom_punch", "teo"), [P("teo", expression="shocked")],
             N("A Lúmen enterrava lixo tóxico debaixo do Parque dos Ipês. E o meu pai descobriu.", "suspense", ["tóxico"]), ["sting"]),
        shot("tunel_relogio", "night", "suspense", C("wide", "shake"),
             [P("teo", 0.3, expression="scared", hold="flashlight"), P("chapeu", 0.65, facing="left")],
             N("Foi aí que lanternas acenderam no fim do túnel. Muitas.", "suspense", ["lanternas"]), ["footsteps", "low_sting"]),
        shot("tunel_relogio", "night", "tense", C("medium", "zoom_punch", "chapeu"), [P("chapeu", action="point")],
             N("O homem do chapéu agarrou o meu braço e apontou pra uma passagem escondida.", "suspense", ["passagem"])),
        shot("tunel_relogio", "night", "tense", C("wide", "pan_left"),
             [P("chapeu", 0.45, action="run_out", to="left", delay=0.1), P("teo", 0.65, action="run_out", to="left", delay=0.3)],
             N("Corremos por um corredor que nem o Pipo conhecia.", "suspense", ["Pipo"]), ["footsteps"], "whip"),
        shot("estufa", "night", "mystery", C("wide", "push_in"),
             [P("chapeu", 0.38, action="walk_in", **{"from": "left"}, facing="right"),
              P("teo", 0.66, action="walk_in", **{"from": "left"}, facing="left", expression="tired")],
             N("Saímos dentro de uma estufa abandonada, atrás do parque.", "mystery", ["estufa"]), ["wind"], "dip"),
        shot("estufa", "night", "mystery", C("medium", "pan_right", "teo"), [P("teo", action="look_around", expression="surprised")],
             N("Era ali que ele vivia. Escondido, há vinte anos.", "mystery", ["vinte"])),
        prop("estufa", "night", "sad", "photo",
             N("Nas paredes, fotos minhas. Na escola, no orfanato, na formatura.", "suspense", ["fotos"]), text="Teo — 15 anos"),
        shot("estufa", "night", "sad", C("close", "slow_zoom", "teo"), [P("teo", expression="sad")],
             N("Alguém tinha acompanhado a minha vida inteira. De longe.", "serious", ["longe"])),
        shot("estufa", "night", "mystery", C("close", "push_in", "chapeu"), [P("chapeu", facing="front")],
             N("E então, pela primeira vez, ouvi a voz dele.", "mystery", ["voz"])),
        shot("estufa", "night", "sad", C("extreme_close", "slow_zoom", "chapeu"), [P("chapeu", facing="front")],
             N("Você tem os olhos da sua mãe.", "dialog", ["mãe"], "chapeu"), ["heartbeat"], speaker="chapeu"),
        shot("estufa", "night", "sad", C("extreme_close", "slow_zoom", "teo"), [P("teo", expression="sad", tear=True)],
             N("A minha mãe. Ninguém nunca tinha falado da minha mãe.", "serious", ["mãe"])),
        shot("estufa", "night", "tense", C("medium", "push_in", "teo"), [P("teo", expression="determined")],
             N("Perguntei: quem é você?", "serious", ["quem"])),
        shot("estufa", "night", "mystery", C("close", "slow_zoom", "chapeu"), [P("chapeu", facing="front")],
             N("Ele ficou em silêncio por um longo tempo.", "mystery", ["silêncio"])),
        shot("estufa", "night", "suspense", C("medium", "push_in", "chapeu"), [P("chapeu", action="think")],
             N("Depois levou a mão até o chapéu.", "suspense", ["chapéu"])),
        prop("estufa", "night", "suspense", "hat", N("E tirou o chapéu.", "suspense", ["tirou"]), sfx=["riser"], tr="flash"),
        shot("estufa", "night", "suspense", C("extreme_close", "slow_zoom", "teo"), [P("teo", expression="shocked")],
             N("Eu conhecia aquele rosto. Eu via aquele rosto todo dia... no espelho.", "suspense", ["espelho"]), ["sting"]),
    ],
    [(1, "tension"), (3, "mystery"), (7, "tension"), (11, "mystery"), (13, "sad"), (18, "tension"), (21, "mystery")],
    "Quem é o homem do chapéu?",
    {
        "summary": "No túnel debaixo da torre, o Homem do Chapéu esperou o Teo e entregou-lhe uma caixa com relatórios do laboratório de águas da Lúmen, assinados pelo pai do Teo: a Lúmen enterrava lixo tóxico debaixo do Parque dos Ipês. Seguranças com lanternas apareceram e os dois fugiram por uma passagem escondida até à estufa abandonada atrás do parque, onde o homem vive há vinte anos, com fotografias do Teo em todas as idades nas paredes. Pela primeira vez falou: 'Você tem os olhos da sua mãe.' Quando o Teo perguntou quem ele era, tirou o chapéu — e o Teo reconheceu o próprio rosto.",
        "events": [
            ev("O Homem do Chapéu entregou ao Teo os relatórios assinados pelo pai: a Lúmen enterrava lixo tóxico sob o Parque dos Ipês.", ["chapeu", "teo"], "tunel_relogio", 3),
            ev("Seguranças da Lúmen apareceram no túnel; o Teo e o homem fugiram para a estufa abandonada.", ["chapeu", "teo"], "tunel_relogio", 2),
            ev("A estufa é o esconderijo do homem há vinte anos, com fotos do Teo em todas as idades.", ["chapeu", "teo"], "estufa", 3),
            ev("O homem falou pela primeira vez ('Você tem os olhos da sua mãe') e tirou o chapéu: tem o rosto do Teo.", ["chapeu", "teo"], "estufa", 3),
        ],
        "relationships": [rel("teo", "chapeu", "família?", 50, "Protegeu-o a vida toda. Tem o rosto do Teo.")],
        "items": [{"id": "relatorios_lumen", "name": "Relatórios do laboratório de águas (2006)", "owner": "teo",
                   "status": "com o Teo", "description": "Assinados pelo pai do Teo. Provam o lixo tóxico da Lúmen."}],
        "state": {"current_status": "O Teo tem as provas contra a Lúmen e está na estufa diante do homem que tirou o chapéu."},
        "choice": {"question": "Quem é o homem do chapéu?", "options": ["O pai do Teo", "Um irmão do pai", "Outra pessoa"]},
    },
    "Vinte anos de silêncio… e o homem do chapéu finalmente falou comigo. Deu-me as provas contra a Lúmen, levou-me ao esconderijo dele e tirou o chapéu. Episódio 9 de Cartoon City Stories.",
)

# =====================================================================================================  EP 10
ep10 = episode(
    10, "O HOMEM DO CHAPÉU ERA O MEU PAI!",
    "Final da temporada: o Homem do Chapéu é Rui Vargas, o pai do Teo. As provas derrubam a Lúmen, a torre volta a dar horas e Valmira torna-se a casa do Teo — até uma mensagem de outro país.",
    [
        shot("estufa", "night", "suspense", C("close", "zoom_punch", "rui"), [P("rui", expression="sad")],
             N("O homem do chapéu era o meu pai.", "hook", ["pai"]), ["impact"]),
        shot("estufa", "night", "sad", C("medium", "slow_zoom", "rui"), [P("rui", expression="sad", tear=True)],
             N("Rui Vargas. Mais velho, cansado... mas vivo.", "serious", ["vivo"])),
        shot("estufa", "night", "warm", C("two_shot", "push_in"),
             [P("teo", 0.33, facing="right", expression="joy", tear=True), P("rui", 0.67, facing="left", expression="happy", tear=True)],
             N("Eu não sabia se gritava, chorava ou abraçava. Fiz as três coisas.", "dialog", ["três"])),
        shot("estufa", "night", "sad", C("close", "push_in", "rui"), [P("rui", expression="worried")],
             N("Ele contou: naquela noite de chuva, homens da Lúmen vieram buscar os relatórios. E a gente.", "dialog", ["Lúmen"], "rui"),
             ["rain"], speaker="rui"),
        shot("estufa", "night", "mystery", C("medium", "push_in", "rui"), [P("rui", action="think", expression="thinking")],
             N("Ele parou o relógio da torre às três da manhã, pra marcar a hora em que fugimos.", "dialog", ["três"], "rui"),
             ["clock_tick"], speaker="rui"),
        shot("estufa", "night", "sad", C("close", "slow_zoom", "rui"), [P("rui", expression="sad")],
             N("Sua mãe atravessou a fronteira com outro nome. Eu fiquei. Pra vigiar você.", "dialog", ["vigiar"], "rui"),
             speaker="rui"),
        shot("estufa", "night", "mystery", C("close", "slow_zoom", "teo"), [P("teo", expression="thinking")],
             N("E de repente, uma lembrança voltou. A primeira de antes dos sete anos.", "mystery", ["lembrança"]), ["riser"], "flash"),
        prop("estufa", "dawn", "hope", "clock",
             N("O meu pai, me ensinando a ler as horas. Três horas, ele dizia. A hora do lanche.", "serious", ["lanche"])),
        shot("estufa", "dawn", "warm", C("close", "push_in", "teo"), [P("teo", expression="joy", tear=True)],
             N("Vinte anos sem memória. E a primeira que volta é ele.", "serious", ["ele"]), tr="dip"),
        shot("delegacia_int", "day", "hope", C("wide", "push_in"),
             [P("teo", 0.25, facing="right", hold="letter"), P("rui", 0.5, facing="right"), P("matias", 0.76, facing="left", expression="surprised")],
             N("Na manhã seguinte, levamos os relatórios ao Agente Matias.", "serious", ["relatórios"]), ["footsteps"]),
        shot("delegacia_int", "day", "hope", C("close", "zoom_punch", "matias"), [P("matias", action="nod", expression="determined")],
             N("Ele olhou as assinaturas e disse: agora eu tenho provas.", "dialog", ["provas"], "matias"), speaker="matias", tr="whip"),
        shot("cafe_lua", "day", "hope", C("medium", "push_in", "nina"), [P("nina", hold="phone", expression="determined")],
             N("E a Nina, que sempre quis ser jornalista, escreveu a reportagem da vida dela.", "serious", ["jornalista"])),
        prop("cafe_lua", "day", "hope", "newspaper",
             N("A manchete saiu no dia seguinte, na primeira página.", "serious", ["manchete"]),
             text="LÚMEN ENTERROU LIXO TÓXICO SOB O PARQUE", sfx=["paper"], tr="flash"),
        shot("lumen", "day", "hope", C("wide", "tilt_up"), [P("matias", 0.5, action="hands_hips", expression="smug")],
             N("O diretor da Lúmen foi preso. E o caso Vargas foi reaberto, vinte anos depois.", "serious", ["preso"])),
        shot("praca_central", "day", "happy", C("wide", "push_in"),
             [P("bruno", 0.3, action="nod", expression="happy"), P("pipo", 0.7, action="jump", expression="joy")],
             N("Naquela tarde, o Bruno consertou o relógio da torre.", "funny", ["relógio"])),
        prop("praca_central", "day", "hope", "clock",
             N("Pela primeira vez em vinte anos, Valmira voltou a ouvir as horas.", "serious", ["horas"]), sfx=["ding"], tr="dip"),
        shot("rua_glicinias", "sunset", "warm", C("wide", "push_in"),
             [P("celeste", 0.14, hold="cake", expression="joy"), P("ernesto", 0.32, expression="happy"),
              P("rui", 0.5, expression="happy"), P("teo", 0.68, expression="joy"), P("nina", 0.86, action="laugh")],
             N("Na Rua das Glicínias, a Dona Celeste fez o maior bolo da história da cidade.", "funny", ["bolo"]), ["laugh_kid"]),
        shot("rua_glicinias", "sunset", "warm", C("close", "push_in", "ernesto"), [P("ernesto", expression="sad", tear=True)],
             N("Até o seu Ernesto apareceu. E pediu desculpas.", "serious", ["desculpas"])),
        shot("rua_glicinias", "sunset", "hope", C("close", "slow_zoom", "teo"), [P("teo", expression="happy")],
             N("Cheguei a uma cidade onde ninguém me conhecia.", "serious", ["ninguém"])),
        shot("rua_glicinias", "sunset", "warm", C("two_shot", "push_in"),
             [P("teo", 0.33, facing="right", expression="joy"), P("rui", 0.67, facing="left", expression="happy")],
             N("Agora, ela é a minha casa.", "serious", ["casa"]), ["ding"], "dip"),
        prop("casa17_int", "night", "mystery", "phone",
             N("Naquela noite, o meu celular vibrou. Um número de outro país.", "suspense", ["país"]),
             text="Filho?", sfx=["phone_buzz"]),
        shot("casa17_int", "night", "mystery", C("close", "slow_zoom", "teo"),
             [P("teo", expression="surprised", expression_to="joy", at=0.6, hold="phone")],
             N("Uma única palavra: filho?", "suspense", ["filho"]), ["riser"]),
    ],
    [(1, "mystery"), (3, "warm"), (4, "sad"), (7, "mystery"), (8, "hope"), (10, "tension"), (12, "hope"),
     (15, "funny"), (16, "hope"), (17, "warm"), (21, "mystery")],
    "A mãe do Teo está viva…",
    {
        "summary": "O Homem do Chapéu era Rui Vargas, o pai do Teo, vivo. Contou que na noite de chuva de 2006 homens da Lúmen vieram buscar os relatórios e a família; parou o relógio da torre às três da manhã, a hora da fuga; a mãe do Teo atravessou a fronteira com outro nome e ele ficou escondido para vigiar o filho. O Teo recuperou a primeira memória de antes dos sete anos: o pai a ensiná-lo a ler as horas ('três horas, a hora do lanche'). Os relatórios chegaram ao Matias, a Nina publicou a reportagem, o diretor da Lúmen foi preso e o caso foi reaberto. O Bruno consertou o relógio da torre e a rua inteira festejou; o Ernesto pediu desculpa. Nessa noite, o Teo recebeu uma mensagem de um número de outro país: 'Filho?'",
        "events": [
            ev("O Homem do Chapéu é Rui Vargas, o pai do Teo, vivo e escondido na estufa há vinte anos.", ["rui", "chapeu", "teo"], "estufa", 3),
            ev("O pai parou o relógio da torre às 3h da manhã na noite da fuga; a mãe do Teo vive noutro país com outro nome.", ["rui", "teo"], "estufa", 3),
            ev("O Teo recuperou a primeira memória de antes dos sete anos: o pai a ensiná-lo a ler as horas.", ["teo", "rui"], "estufa", 3),
            ev("Com os relatórios e a reportagem da Nina, o diretor da Lúmen foi preso e o caso Vargas reaberto.", ["matias", "nina", "teo", "rui"], "lumen", 3),
            ev("O Bruno consertou o relógio da torre; a rua festejou e o Ernesto pediu desculpa.", ["bruno", "celeste", "ernesto", "teo", "rui", "nina"], "rua_glicinias", 2),
            ev("O Teo recebeu uma mensagem de um número de outro país: 'Filho?'.", ["teo"], "casa17_int", 3),
        ],
        "relationships": [rel("teo", "rui", "pai e filho", 95, "Reencontraram-se depois de vinte anos."),
                          rel("teo", "nina", "melhores amigos", 80, "Publicou a reportagem que fez justiça."),
                          rel("teo", "ernesto", "vizinhos", 50, "Pediu desculpa."),
                          rel("teo", "celeste", "família da rua", 85, "Fez o maior bolo da cidade.")],
        "items": [{"id": "relogio_bolso", "name": "Relógio de bolso do pai", "owner": "teo", "status": "com o Teo",
                   "description": "Voltou a funcionar. Marca as horas certas."}],
        "state": {"current_status": "Fim da 1.ª temporada: o Teo reencontrou o pai, a Lúmen caiu e Valmira é a casa dele. A mãe pode estar viva noutro país.",
                  "teo_home": "Rua das Glicínias, 17 (com o pai)"},
        "choice": {"question": "Na 2.ª temporada, o Teo deve…", "options": ["Procurar a mãe", "Ficar em Valmira com o pai", "Descobrir quem mais trabalhava com a Lúmen"]},
    },
    "O homem do chapéu era o meu pai. Vinte anos escondido para me proteger — e as provas que ele guardou derrubaram a empresa mais poderosa da cidade. Final da 1.ª temporada de Cartoon City Stories.",
    end_text="FIM.",
)
ep10["end_card"]["sub"] = "Temporada 2 em breve"


def main():
    for ep in (ep6, ep7, ep8, ep9, ep10):
        p = OUT / f"ep{ep['number']:02d}.json"
        p.write_text(json.dumps(ep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(p.name, len(ep["beats"]), "beats", sum(len(b["narration"]["text"]) for b in ep["beats"]), "caracteres")


if __name__ == "__main__":
    main()
