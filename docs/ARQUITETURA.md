# Arquitetura do Projeto — Jogo da Vida: A Matrix

## Visão Geral dos Módulos

```text
JOGO-DA-VIDA---A-MATRIX/
├── main.py                  # Loop assíncrono (asyncio), máquina de estados, UI, Firebase e entrada (teclado/toque)
├── jogo.py                  # Regras de negócio: tabuleiro (64 casas), cartas, turnos, lore/epílogo e pílula final
├── utils.py                 # Componentes de UI reutilizáveis (botões, textos formatados, MatrixRain com cache)
├── assets/                  # Áudios (.ogg) e imagens (personagens, avatares, dado, splash, cutscene, regras)
├── build/web/               # Build web gerada pelo Pygbag (index.html, .apk, .tar.gz)
├── scripts/
│   ├── build_web.py         # Gera build/web/ a partir de staging limpo (multiplataforma)
│   └── smoke_test.py        # Testes automatizados headless (local + multiplayer 2 jogadores + UI)
├── docs/                    # Documentação técnica do projeto
├── Makefile                 # Atalhos para setup, execução, testes e build web
├── requirements.txt         # Dependências de runtime (Pygame)
└── requirements-web.txt     # Dependências para build web (Pygame + Pygbag)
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
