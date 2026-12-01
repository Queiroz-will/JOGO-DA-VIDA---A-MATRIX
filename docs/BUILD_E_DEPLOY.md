# Guia de Execução, Build Web e Deploy

## 1. Preparar Ambiente Local

### Linux / macOS (com `Makefile`)
```bash
make setup        # Cria .venv e instala Pygame
make run          # Abre o jogo (1 janela)
make run-multi    # Abre 2 janelas para testar Lobby + Multiplayer online
make test         # Roda testes automatizados (local + protocolo 2 jogadores + UI)
```

### Windows (PowerShell / Prompt)
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Para testar 2 janelas no Windows:
```powershell
start "" .venv\Scripts\python.exe main.py
start "" .venv\Scripts\python.exe main.py
```

---

## 2. Gerar Build Web (Pygbag)

O script `scripts/build_web.py` empacota **apenas** os arquivos de runtime (`main.py`, `jogo.py`, `utils.py`, `assets/`) em um diretório temporário, evitando que `.venv/`, `docs/` ou arquivos temporários aumentem o tamanho da build.

### Linux / macOS
```bash
make setup-web    # Instala pygbag==0.9.3 no .venv (só precisa na primeira vez)
make build-web    # Gera build/web/ (~14.5 MB, inclui firebase_sync/lobby_ui)
make serve-web    # Rebuilda a web e sobe http://127.0.0.1:8000 (sempre atualizado)
```

### Windows
```powershell
pip install -r requirements-web.txt
python scripts\build_web.py
python -m http.server 8000 --bind 127.0.0.1 --directory build\web
```

Abra `http://127.0.0.1:8000` no navegador para validar a versão web antes de publicar.

---

## 3. Publicar no GitHub Pages (`gh-pages`)

Após rodar `make build-web` e validar localmente:

1. Faça commit das alterações na branch `main` (incluindo `build/web/` se o projeto mantiver a build versionada).
2. Publique o conteúdo de `build/web/` na branch `gh-pages`:
   ```bash
   git subtree push --prefix build/web origin gh-pages
   ```
   *(Caso o histórico do `gh-pages` já exista de forma independente, você também pode copiar os arquivos de `build/web/` para um worktree/checkout da branch `gh-pages`, commitar e dar push.)*

---

## 4. Resolução de Problemas Comuns

- **Áudio não toca no navegador/celular**: navegadores bloqueiam áudio até o primeiro clique/toque na página (política de autoplay). Ao clicar na tela de início do Pygbag, o áudio é liberado automaticamente.
- **Erro `Firebase recusou: Permission denied`**: verifique se as regras do Firebase Realtime Database não expiraram (veja `docs/MULTIPLAYER_FIREBASE.md`).
- **Build web muito grande (> 25 MB)**: nunca rode `pygbag` direto na raiz se existir `.venv/` dentro do projeto — use sempre `make build-web` ou `python scripts/build_web.py`.
