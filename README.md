# Cartoon City Stories — fábrica de episódios animados

Série animada vertical (1080×1920, 9:16) passada na cidade fictícia de **Valmira**. Escreves uma ideia, escolhes as
definições e o sistema produz o episódio completo: roteiro com continuidade, personagens consistentes, cenários,
animação, narração, legendas palavra a palavra, música, efeitos, capa e ficheiros prontos para TikTok/Shorts/Reels.

## Arrancar

```powershell
cd cartoon_city_stories
pip install -r requirements.txt
copy .env.example .env      # e preenche ELEVENLABS_API_KEY (e, se quiseres, ANTHROPIC_API_KEY)
python app.py               # abre http://127.0.0.1:5050
```

Requer FFmpeg no PATH (já instalado neste PC).

## Fluxo

1. **NOVA HISTÓRIA** — escreve a ideia, escolhe episódio, duração e escritor:
   - *Claude* (IA, pago — mostra o custo e pede autorização antes);
   - *Offline* (modelos narrativos, grátis, mais simples).
   O episódio 1 ("CHEGUEI A UMA CIDADE ONDE NINGUÉM ME CONHECIA!") já vem escrito.
2. **GERAR VÍDEO** — escolhe a voz:
   - *Will (ElevenLabs)* — final. Mostra caracteres/créditos e pede autorização. Textos já gerados ficam em cache.
   - *Rascunho do Windows* — grátis, só para testar ritmo e montagem. **Não é a Will** e o ficheiro sai com `_RASCUNHO`.
   - *Sem voz* — só tempos.
3. **EXPORTAR** — cria `data/episodes/epNN/export/{tiktok,shorts,reels}/` com vídeo, capa, legendas `.srt` e texto de publicação.
4. **Canonizar** — torna o episódio oficial: acontecimentos, relações, objetos e estado entram na memória e o
   próximo episódio é escrito a partir deles.

Linha de comandos: `python cli.py produzir 1 --voz draft --qualidade preview`, `python cli.py will`,
`python cli.py gerar 2 --motor offline --ideia "..."`, `python cli.py canonizar 1`.

## Arquitetura

| Módulo | Função |
|---|---|
| `ccs/world_characters.py`, `ccs/world_locations.py` | Bíblia da série: elenco fixo (aparência em dados) e 16 locais |
| `ccs/db.py` | SQLite: personagens, locais, episódios, eventos, relações, objetos, escolhas, estado, jobs |
| `ccs/story/` | Formato de roteiro + validação, memória/continuidade, geradores (Claude / offline), episódio 1 |
| `ccs/render/characters.py` | Rig 2D vetorial: expressões, piscar, boca sincronizada, cabeça, braços, pernas, adereços |
| `ccs/render/scenery.py` | Kit de cenários desenhados a partir de layouts; dia/amanhecer/pôr do sol/noite |
| `ccs/render/props.py` | Planos de detalhe (chave, carta, bilhete, foto, porta, número 17…) |
| `ccs/render/engine.py` | Câmara virtual, ações, partículas, grading por emoção, transições, legendas animadas |
| `ccs/audio/tts.py` | ElevenLabs (Will, timestamps por caractere) + rascunho + cache |
| `ccs/audio/synth.py` | Música e efeitos 100% sintetizados (sem direitos de terceiros) |
| `ccs/pipeline.py` | Orquestração, cobertura automática de planos, mistura com ducking, render paralelo, montagem |
| `ccs/publish.py` | Título, descrição, hashtags, capa, SRT, exportação por plataforma |
| `app.py` + `web/` | Interface |

## Limitações conhecidas

- Animação é 2D vetorial "cut-out" (rig), não animação desenhada frame a frame nem vídeo gerado por IA.
  Garante personagens 100% consistentes e custo zero por cena; não tem a riqueza de um estúdio.
- Geração de imagens/vídeo por APIs externas não está integrada (sem chaves configuradas e iria
  quebrar a consistência visual). Pode ser acrescentada como camada opcional.
- Publicação automática não está ativa: requer apps aprovadas nas APIs oficiais (YouTube Data API,
  TikTok Content Posting API, Instagram Graph API) e autorização OAuth da tua conta.
- No i3 sem GPU, um episódio de 90 s demora alguns minutos a renderizar em qualidade final.
