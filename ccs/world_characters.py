"""Elenco fixo da série Cartoon City Stories (cidade de Valmira)."""

CHARACTERS = [
    {
        "id": "teo", "name": "Teo Vargas", "age": 25, "role": "Protagonista e narrador",
        "personality": "Calmo, observador, humor seco, fala pouco mas repara em tudo. Desconfia de coincidências.",
        "voice_style": "Narra na primeira pessoa. Frases curtas, pausas, ironia leve. Nunca grita.",
        "backstory": "Cresceu num orfanato e não tem memórias de antes dos sete anos. Recebeu uma carta anónima com "
                     "uma chave antiga e uma morada em Valmira: Rua das Glicínias, 17.",
        "first_episode": 1,
        "appearance": {
            "body": "adult", "skin": "#d9a07a", "hair_style": "messy", "hair_color": "#2e1d14",
            "eye_color": "#a0662a", "top": {"style": "hoodie", "color": "#2a9d8f", "accent": "#e9c46a"},
            "bottom": {"style": "pants", "color": "#2f3e57"}, "shoes": "#f1f1f1", "extras": ["thick_brows"],
        },
    },
    {
        "id": "celeste", "name": "Dona Celeste Amaral", "age": 72, "role": "Vizinha do número 15",
        "personality": "Curiosa, carinhosa, fala muito e sabe a história de toda a gente. Faz bolos para quem chega.",
        "voice_style": "Calorosa, conta tudo com pormenores, diz 'meu filho'.",
        "backstory": "Vive na Rua das Glicínias há cinquenta anos. Conheceu a família que morava no 17 antes de "
                     "a casa ficar vazia. Tem um gato laranja chamado Biscoito.",
        "first_episode": 1,
        "appearance": {
            "body": "elder", "skin": "#f1c9a5", "hair_style": "bun", "hair_color": "#d5d8dc", "eye_color": "#5d7b9a",
            "top": {"style": "cardigan", "color": "#9b7ede", "accent": "#fdf6e3"},
            "bottom": {"style": "skirt", "color": "#5b8c5a"}, "shoes": "#6d4c41",
            "extras": ["glasses", "wrinkles", "floral"],
        },
    },
    {
        "id": "ernesto", "name": "Sr. Ernesto Bastos", "age": 58, "role": "Senhorio da Rua das Glicínias",
        "personality": "Resmungão, forreta, nervoso quando se fala da casa 17. No fundo é honesto.",
        "voice_style": "Seco, impaciente, suspira antes de responder.",
        "backstory": "Herdou várias casas da rua. A casa 17 está fechada há vinte anos e ele evita dizer porquê.",
        "first_episode": 1,
        "appearance": {
            "body": "large", "skin": "#e2a77f", "hair_style": "bald", "hair_color": "#8e8e8e", "eye_color": "#4b3621",
            "top": {"style": "vest", "color": "#7a4e2d", "accent": "#efe6d2"},
            "bottom": {"style": "pants", "color": "#3d3d3d"}, "shoes": "#3b2a20",
            "extras": ["mustache", "thick_brows"], "mustache_color": "#9a9a9a",
        },
    },
    {
        "id": "nina", "name": "Nina Rocha", "age": 23, "role": "Barista do Café Lua",
        "personality": "Energética, sarcástica, curiosa. Sonha ser jornalista e investiga tudo.",
        "voice_style": "Rápida, faz perguntas, piadas curtas.",
        "backstory": "Nasceu em Valmira e conhece todos os boatos da cidade. Guarda um caderno com mistérios por "
                     "resolver.",
        "first_episode": 2,
        "appearance": {
            "body": "adult", "height": 0.95, "skin": "#8d5a3b", "hair_style": "curly", "hair_color": "#1f1410",
            "eye_color": "#3b2416", "top": {"style": "tshirt", "color": "#f4c430"},
            "bottom": {"style": "pants", "color": "#3a4a6b"}, "shoes": "#c0392b",
            "extras": ["apron", "earrings", "lashes"], "apron_color": "#2d6a4f",
        },
    },
    {
        "id": "bruno", "name": "Bruno Tavares", "age": 31, "role": "Mecânico, vizinho do número 19",
        "personality": "Forte, desconfiado com quem chega, protetor da rua e muito leal quando confia.",
        "voice_style": "Grave, poucas palavras, diretas.",
        "backstory": "Tem a Oficina do Bruno na Avenida Principal. Ajuda a Dona Celeste com tudo.",
        "first_episode": 1,
        "appearance": {
            "body": "large", "skin": "#c68863", "hair_style": "short", "hair_color": "#1b1b1b", "eye_color": "#3e2a1e",
            "top": {"style": "overalls", "color": "#2d5d8a", "accent": "#e8e8e8"},
            "bottom": {"style": "pants", "color": "#2d5d8a"}, "shoes": "#222",
            "extras": ["beard", "thick_brows"], "beard_color": "#1b1b1b",
        },
    },
    {
        "id": "pipo", "name": "Pipo", "age": 10, "role": "Miúdo da bicicleta",
        "personality": "Traquina, rápido, coleciona boatos e conhece todos os atalhos da cidade.",
        "voice_style": "Entusiasmado, exagera tudo.",
        "backstory": "Primo da Nina. Diz que já viu o Homem do Chapéu Cinzento três vezes.",
        "first_episode": 1,
        "appearance": {
            "body": "kid", "skin": "#eab38c", "hair_style": "short", "hair_color": "#6b3e1e", "eye_color": "#3d6b35",
            "top": {"style": "tshirt", "color": "#f39c12", "accent": "#ffffff"},
            "bottom": {"style": "shorts", "color": "#34495e"}, "shoes": "#27ae60",
            "extras": ["cap", "freckles", "stripes"], "cap_color": "#d63031",
        },
    },
    {
        "id": "matias", "name": "Agente Matias Leal", "age": 42, "role": "Polícia da Esquadra Central",
        "personality": "Cumpridor das regras, simpático, mas não gosta de mistérios sem explicação.",
        "voice_style": "Formal, pausado.",
        "backstory": "Trabalha na delegacia há quinze anos. Há um processo antigo sobre a casa 17 na gaveta dele.",
        "first_episode": 3,
        "appearance": {
            "body": "adult", "height": 1.03, "skin": "#b97a56", "hair_style": "short", "hair_color": "#222",
            "eye_color": "#2b1d14", "top": {"style": "uniform", "color": "#3d5a80"},
            "bottom": {"style": "pants", "color": "#1d2d44"}, "shoes": "#111",
            "extras": ["police_cap", "mustache"], "mustache_color": "#222",
        },
    },
    {
        "id": "helena", "name": "Dra. Helena Sá", "age": 47, "role": "Médica do Hospital São Lucas",
        "personality": "Serena, inteligente, gentil. Guarda segredos profissionais.",
        "voice_style": "Calma, precisa, fala baixo.",
        "backstory": "Trabalhou no orfanato onde o Teo cresceu, mas ele ainda não sabe.",
        "first_episode": 4,
        "appearance": {
            "body": "adult", "height": 0.97, "skin": "#f0c3a0", "hair_style": "ponytail", "hair_color": "#3b2a20",
            "eye_color": "#4e6e58", "top": {"style": "labcoat", "color": "#f4f6f8", "accent": "#7fb3d5"},
            "bottom": {"style": "pants", "color": "#34495e"}, "shoes": "#2c3e50",
            "extras": ["stethoscope", "lashes"],
        },
    },
    {
        "id": "chapeu", "name": "O Homem do Chapéu Cinzento", "age": None, "role": "Figura misteriosa",
        "personality": "Ninguém sabe. Aparece à noite e desaparece quando alguém se aproxima.",
        "voice_style": "Nunca fala. Ou quase nunca.",
        "backstory": "Desconhecida. Os moradores dizem que ronda a casa 17 há anos.",
        "first_episode": 1,
        "appearance": {
            "body": "adult", "height": 1.08, "skin": "#c9b8a8", "hair_style": "short", "hair_color": "#333",
            "eye_color": "#000", "top": {"style": "coat", "color": "#5d6168", "accent": "#3d4045"},
            "bottom": {"style": "pants", "color": "#2d2f33"}, "shoes": "#1a1a1a",
            "extras": ["fedora", "shadow_face", "scarf"], "scarf_color": "#3d4045",
        },
    },
    {
        "id": "rui", "name": "Rui Vargas", "age": 56, "role": "Pai do Teo (o Homem do Chapéu, sem o chapéu)",
        "personality": "Calado, paciente, protetor. Fala pouco e com cuidado, como quem guardou palavras durante anos.",
        "voice_style": "Grave, lento, frases curtas.",
        "backstory": "Engenheiro do laboratório de águas da Lúmen. Em 2006 descobriu que a empresa enterrava lixo "
                     "tóxico sob o Parque dos Ipês. Fugiu com a família, entregou o filho à Helena e viveu escondido "
                     "na estufa abandonada durante vinte anos, a vigiar o Teo de longe.",
        "first_episode": 10,
        "appearance": {
            "body": "adult", "height": 1.08, "skin": "#d3a07c", "hair_style": "messy", "hair_color": "#6f6a66",
            "eye_color": "#a0662a", "top": {"style": "coat", "color": "#5d6168", "accent": "#3d4045"},
            "bottom": {"style": "pants", "color": "#2d2f33"}, "shoes": "#1a1a1a",
            "extras": ["beard", "wrinkles", "scarf", "thick_brows"], "beard_color": "#8a847e",
            "scarf_color": "#3d4045",
        },
    },
]

RELATIONSHIPS = [
    ("celeste", "ernesto", "vizinhos antigos", 40, "Discutem sempre por causa do jardim."),
    ("nina", "pipo", "primos", 75, "A Nina toma conta do Pipo depois da escola."),
    ("bruno", "celeste", "protetor", 85, "O Bruno trata da Dona Celeste como se fosse avó dele."),
    ("matias", "helena", "amigos", 60, "Conhecem-se desde a escola."),
    ("ernesto", "chapeu", "desconhecido", 0, "O Ernesto fica pálido quando ouve falar do chapéu cinzento."),
]

ITEMS = [
    {"id": "chave_antiga", "name": "Chave antiga de latão", "owner": "teo", "status": "com o Teo",
     "description": "Chegou dentro da carta anónima. Abre a porta da casa 17.", "first_episode": 1},
    {"id": "carta_anonima", "name": "Carta anónima", "owner": "teo", "status": "com o Teo",
     "description": "Só diz: 'Rua das Glicínias, 17. Está na hora de voltares.'", "first_episode": 1},
]

SERIES = {
    "series_title": "Cartoon City Stories",
    "city_name": "Valmira",
    "language": "pt-BR",
    "protagonist": "teo",
    "premise": "Teo chega a Valmira, uma cidade onde ninguém o conhece, guiado por uma carta anónima e uma chave "
               "antiga. Tem de construir uma vida do zero — casa, vizinhos, emprego, amigos — enquanto descobre "
               "porque é que a cidade parece conhecê-lo melhor do que ele próprio.",
    "season_mysteries": [
        "Quem enviou a carta e a chave?",
        "Porque é que a casa 17 esteve fechada vinte anos?",
        "Quem é o Homem do Chapéu Cinzento?",
        "O que aconteceu antes dos sete anos do Teo?",
    ],
    "current_status": "O Teo ainda não chegou a Valmira.",
    "teo_money": 340,
    "teo_job": None,
    "teo_home": None,
}
