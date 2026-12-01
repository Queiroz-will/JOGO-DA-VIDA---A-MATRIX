# Arquitetura do Projeto — Jogo da Vida: A Matrix

## Visão Geral dos Módulos

```text
JOGO-DA-VIDA---A-MATRIX/
├── main.py                  # Loop assíncrono, máquina de estados, UI de jogo e ponte com a rede
├── firebase_sync.py         # Protocolo Lobby/partida (HTTP Firebase, CAS de versão, auth, TTL)
├── lobby_ui.py              # Telas Salas Online / Entrar / Lobby estilo Among Us
├── jogo.py                  # Regras: tabuleiro (64 casas), cartas, turnos, lore/epílogo e pílula final
├── utils.py                 # Componentes de UI reutilizáveis (botões, textos, MatrixRain)
├── database.rules.json      # Regras recomendadas do Firebase RTDB
├── assets/                  # Áudios (.ogg) e imagens
├── build/web/               # Build web (Pygbag)
├── scripts/                 # build_web.py + smoke_test.py
├── docs/                    # Documentação técnica
├── Makefile
├── requirements.txt
└── requirements-web.txt
```

---

## Máquina de Estados

```mermaid
flowchart TD
    Loading["Loading (async)"] --> Splash["SPLASH_SCREEN"]
    Splash --> Menu["MENU"]

    Menu --> Opcoes["OPCOES"]
    Menu --> Local["Modo Local: PROLOGO"]
    Menu --> Salas["SALAS_MENU"]

    Local --> Qtd["QTD_JOGADORES"] --> Nome["NOME"] --> Avatar["SELECAO_PERSONAGEM"] --> Regras["REGRAS"] --> Cutscene["CUTSCENE"] --> Jogo["JOGO"]

    Salas -->|"Criar Sala"| Lobby["LOBBY (estilo Among Us)"]
    Salas -->|"Entrar em Sala"| Entrar["ENTRAR_SALA"] --> Lobby
    Lobby -->|"Host inicia (>= 2 jogadores)"| Cutscene

    Jogo --> Pausa["PAUSA"]
    Pausa --> Jogo
    Pausa --> Opcoes
    Pausa --> Menu

    Jogo -->|"Chegou à casa 64 (Saída)"| Pilula["PILULA_FINAL"]
    Pilula -->|"Pílula certa"| Fim["FIM (Vitória / Epílogo)"]
    Pilula -->|"Pílula errada"| Falha["PILULA_FALHA (volta ao início)"]
    Falha --> Jogo
    Fim -->|"Host: Voltar ao Lobby"| Lobby
    Fim --> Menu
```

---

## Decisões Técnicas Importantes

- **Loop assíncrono (`async def main` + `await asyncio.sleep(0)`)**: obrigatório para rodar no navegador via Pygbag (WebAssembly / Emscripten) sem travar a aba.
- **Resolução lógica fixa (`1280x720`)**: o canvas do Pygbag escala automaticamente para monitores e telas de celular em paisagem, mantendo as coordenadas de clique/toque consistentes via `evento.pos`.
- **Cache de glifos (`MatrixRain` e `LoadingRain`)**: pré-renderiza os caracteres verdes uma única vez na inicialização, evitando queda de FPS em celulares e navegadores.
- **Áudio em `.ogg`**: formato nativamente suportado pelo SDL2/Emscripten na web (evita falhas de decodificação de MP3/WAV no navegador).
- **Controles multiplataforma**:
  - **PC (Local)**: teclas `A`, `G`, `J`, `L` para cada jogador + botão na tela.
  - **PC (Online)**: `Espaço`, `Enter`, tecla do peão ou clique no botão `JOGAR DADO` / `CONTINUAR`.
  - **Celular/Tablet (Web)**: botões de toque na tela + `window.prompt` para digitar código da sala e nome.
