# 🟢 Jogo da Vida: A Matrix

Jogo de tabuleiro digital multiplataforma desenvolvido em **Python** e **Pygame**, inspirado no universo de Matrix, com suporte a **Modo Local (Pass-and-Play)**, **Multiplayer Online com Lobby estilo Among Us (Firebase)** e **Build Web/Celular (Pygbag)**.

## 🚀 Principais Recursos

- **Multiplayer Online com Lobby (estilo Among Us):** crie uma sala com código de 4 dígitos, aguarde outros jogadores (2 a 4), personalize seu próprio nome e avatar em tempo real e inicie a partida quando houver pelo menos 2 jogadores conectados.
- **Sincronização Real por Turnos:** cada jogador joga do próprio PC ou celular na sua vez, com sincronização de movimentação, cartas recebidas, pílula final e tela de vitória.
- **Suporte Multiplataforma:** teclado no desktop (`A`, `G`, `J`, `L` ou `Espaço`/`Enter` no online), botões de toque para celular/tablet e áudio otimizado em `.ogg` para navegadores.
- **Máquina de Estados & Efeitos Visuais:** loading progressivo assíncrono, prólogo animado, cutscene, tabuleiro zigue-zague de 64 casas, baralho temático e efeito *Matrix Rain* com cache de glifos.

## 📂 Estrutura do Projeto

```text
JOGO-DA-VIDA---A-MATRIX/
├── main.py                  # Loop assíncrono, máquina de estados e UI do jogo
├── firebase_sync.py         # Lobby, sync por turnos, CAS de versão, auth e TTL
├── lobby_ui.py              # Telas de salas online / lobby
├── jogo.py                  # Regras do tabuleiro, baralho de cartas, turnos e pílula final
├── utils.py                 # Componentes de UI reutilizáveis e MatrixRain
├── database.rules.json      # Regras recomendadas do Firebase RTDB
├── assets/                  # Sprites, fundos e áudios (.ogg)
├── build/web/               # Build web gerada via Pygbag (pronta para GitHub Pages)
├── scripts/
│   ├── build_web.py         # Script multiplataforma para gerar build web limpa
│   └── smoke_test.py        # Testes automatizados (local + protocolo 2 jogadores + UI)
├── docs/
│   ├── ARQUITETURA.md       # Arquitetura, módulos e máquina de estados
│   ├── MULTIPLAYER_FIREBASE.md # Fluxo do lobby, schema JSON e regras do Firebase RTDB
│   └── BUILD_E_DEPLOY.md    # Passo a passo de build web, testes e deploy (gh-pages)
├── Makefile                 # Atalhos para setup, execução, testes e build
├── requirements.txt         # Dependência de runtime (Pygame)
└── requirements-web.txt     # Dependências para build web (Pygame + Pygbag)
```

## ⚙️ Como Executar

### Com `Makefile` (Linux / macOS)

```bash
make help        # Lista todos os comandos disponíveis
make setup       # Cria .venv e instala o Pygame
make run         # Inicia o jogo localmente
make run-multi   # Abre 2 janelas para testar Lobby + Multiplayer online
make test        # Executa os testes automatizados
make build-web   # Gera build web limpa em build/web/
make serve-web   # Testa a build web em http://127.0.0.1:8000
```

### Sem `Makefile` (Windows / Manual)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows:     .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Para gerar a build web manualmente:

```bash
pip install -r requirements-web.txt
python scripts/build_web.py
```

## 📚 Documentação

- [Arquitetura do Projeto](docs/ARQUITETURA.md)
- [Multiplayer Online, Lobby e Firebase](docs/MULTIPLAYER_FIREBASE.md)
- [Guia de Execução, Build Web e Deploy](docs/BUILD_E_DEPLOY.md)
