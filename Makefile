.DEFAULT_GOAL := help

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
SYS_PYTHON := python3
PORT ?= 8000

.PHONY: help setup setup-web run run-multi test check build-web serve-web clean

help: ## Mostra esta lista de comandos disponíveis
	@echo "Jogo da Vida: A Matrix - Comandos disponíveis:"
	@echo ""
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  make %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

$(PYTHON):
	$(SYS_PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip

setup: $(PYTHON) ## Cria o ambiente virtual (.venv) e instala o Pygame
	$(PIP) install -r requirements.txt

setup-web: $(PYTHON) ## Instala Pygame + Pygbag para gerar a build web
	$(PIP) install -r requirements-web.txt

run: $(PYTHON) ## Executa o jogo localmente (1 janela)
	$(PYTHON) main.py

run-multi: $(PYTHON) ## Abre 2 janelas simultâneas para testar Lobby + Multiplayer online
	$(PYTHON) main.py & $(PYTHON) main.py & wait

check: $(PYTHON) ## Verifica a sintaxe Python dos módulos principais
	$(PYTHON) -m py_compile main.py jogo.py utils.py firebase_sync.py lobby_ui.py ui_shell.py scripts/build_web.py scripts/smoke_test.py
	@echo "Sintaxe OK!"

test: $(PYTHON) ## Roda os testes automatizados (regras locais + protocolo multiplayer + UI)
	$(PYTHON) scripts/smoke_test.py

build-web: $(PYTHON) ## Gera build web limpa em build/web/ via Pygbag (sem empacotar .venv/docs)
	@$(PYTHON) -c "import pygbag" 2>/dev/null || $(PIP) install -r requirements-web.txt
	$(PYTHON) scripts/build_web.py

serve-web: build-web ## Rebuilda a web e sobe http://127.0.0.1:8000 (sempre com código atual)
	@echo "Build atualizada. Abrindo http://127.0.0.1:$(PORT)  (Ctrl+C para parar)"
	@echo "Dica: use Ctrl+Shift+R no navegador se a página ainda parecer antiga (cache)."
	$(SYS_PYTHON) -m http.server $(PORT) --bind 127.0.0.1 --directory build/web

clean: ## Remove caches Python e arquivos temporários do Pygbag
	rm -rf __pycache__ scripts/__pycache__ main-pygbag.py assets/*-pygbag.ogg
	@echo "Limpeza concluída."
