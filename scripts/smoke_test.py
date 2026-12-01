#!/usr/bin/env python3
"""Testes automatizados (headless) para regras locais, Lobby e Multiplayer Online."""

import asyncio
import copy
import os
import py_compile
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame
import jogo
import main as m


def check_syntax():
    for fname in ("main.py", "jogo.py", "utils.py"):
        py_compile.compile(str(ROOT / fname), doraise=True)
    print("[OK] Sintaxe verificada (main.py, jogo.py, utils.py)")


def check_regras_locais():
    jogo.criar_tabuleiro(1280, 720)
    assert len(jogo.CASAS) == 64

    jogo.criar_jogadores(2)
    assert len(jogo.peoes) == 2

    # Escudo do Morpheus
    p0 = jogo.peoes[0]
    morpheus = jogo.cartas_boas[2]
    assert morpheus[1].get("ignorar_proxima_negativa") is True
    jogo.aplicar_carta(p0, morpheus)
    assert p0["ignorar_proxima_negativa"] is True
    efeito_bloqueado = jogo.aplicar_carta(p0, jogo.cartas_ruins[0])
    assert efeito_bloqueado == {} and p0["ignorar_proxima_negativa"] is False

    # Reset individual (Pílula Falha)
    jogo.peoes[0]["pos"] = 63
    jogo.peoes[1]["pos"] = 35
    jogo.resetar_peao(jogo.peoes[0])
    assert jogo.peoes[0]["pos"] == 0 and jogo.peoes[1]["pos"] == 35

    # Reset geral limpa carta aberta
    jogo.puxar_carta(p0)
    assert jogo.aguardando_carta is True
    jogo.resetar_partida()
    assert jogo.aguardando_carta is False and jogo.mensagem_carta is None
    print("[OK] Regras locais (tabuleiro, Morpheus, reset individual/geral)")


async def check_protocolo_online():
    db = {}

    async def mock_http(url, method="GET", data=None, timeout=8.0):
        base = m.FIREBASE_URL.rstrip("/")
        assert url.startswith(base + "/") and url.endswith(".json")
        parts = [p for p in url[len(base) + 1 : -5].split("/") if p]
        if method == "GET":
            cur = db
            for p in parts:
                if not isinstance(cur, dict) or p not in cur:
                    return None
                cur = cur[p]
            return copy.deepcopy(cur)
        if method == "PUT":
            cur = db
            for p in parts[:-1]:
                cur = cur.setdefault(p, {})
            cur[parts[-1]] = copy.deepcopy(data)
            return copy.deepcopy(data)
        if method == "PATCH":
            cur = db
            for p in parts:
                cur = cur.setdefault(p, {})
            for k, v in data.items():
                cur[k] = copy.deepcopy(v)
            return copy.deepcopy(data)
        if method == "DELETE":
            cur = db
            for p in parts[:-1]:
                if not isinstance(cur, dict) or p not in cur:
                    return None
                cur = cur[p]
            cur.pop(parts[-1], None)
            return None
        raise AssertionError(method)

    orig_http = m._firebase_http
    m._firebase_http = mock_http
    try:
        # Host cria sala -> não pode iniciar sozinho
        m.meu_player_id = "p_host01"
        m.meu_nome_online = "Host"
        assert await m.firebase_criar_sala("TEST") is True
        assert await m.firebase_iniciar_partida_lobby() is False

        # Validação de código
        assert await m.firebase_entrar_sala("../BAD") is False
        assert await m.firebase_entrar_sala("NOPE") is False

        # Cliente entra e recebe avatar livre
        m.meu_player_id = "p_clnt02"
        m.meu_nome_online = "Cliente"
        m.meu_avatar_online = 1
        assert await m.firebase_entrar_sala("TEST") is True
        assert m.meu_avatar_online == 2

        # Host sincroniza lobby e inicia partida
        m.meu_player_id = "p_host01"
        m.papel_jogador = "host"
        m.estado = "lobby"
        await m.firebase_sync_lobby()
        assert len(m.lobby_jogadores) == 2
        m.cutscene_frames = []
        assert await m.firebase_iniciar_partida_lobby() is True
        assert m.estado == "jogo" and m.meu_idx == 0

        # Cliente sincroniza e entra automaticamente na partida
        m.meu_player_id = "p_clnt02"
        m.papel_jogador = "cliente"
        m.estado = "lobby"
        m.versao_partida_local = 0
        await m.firebase_sync_lobby()
        assert m.estado == "jogo" and m.meu_idx == 1 and m.e_minha_vez() is False

        # Cliente não pode agir fora da vez
        m.acao_jogador()
        assert m.estado_anim_dado == "nenhum"

        # Host passa turno para o cliente; cliente joga e Host recebe
        m.meu_player_id = "p_host01"
        m.papel_jogador = "host"
        m.meu_idx = 0
        m.versao_partida_local = 1
        jogo.peoes[0]["pos"] = 4
        jogo.avancar_turno()
        m.firebase_publicar_estado_partida()
        await m.tarefa_sync

        m.meu_player_id = "p_clnt02"
        m.papel_jogador = "cliente"
        m.meu_idx = 1
        m.versao_partida_local = 1
        await m.firebase_sync_partida()
        assert m.e_minha_vez() is True and jogo.peoes[0]["pos"] == 4

        jogo.peoes[1]["pos"] = 5
        jogo.avancar_turno()
        m.firebase_publicar_estado_partida()
        await m.tarefa_sync

        m.meu_player_id = "p_host01"
        m.papel_jogador = "host"
        m.meu_idx = 0
        m.versao_partida_local = 2
        await m.firebase_sync_partida()
        assert jogo.peoes[1]["pos"] == 5 and m.e_minha_vez() is True

        # Promoção de host ao sair
        await m.firebase_sair_sala()
        assert db["salas"]["TEST"]["host_id"] == "p_clnt02"
        print("[OK] Protocolo Online (Lobby, trava >=2, turnos Host <-> Cliente, failover Host)")
    finally:
        m._firebase_http = orig_http
        m._limpar_estado_online_local()


async def check_ui_end_to_end():
    db = {}

    async def mock_http(url, method="GET", data=None, timeout=8.0):
        base = m.FIREBASE_URL.rstrip("/")
        parts = [p for p in url[len(base) + 1 : -5].split("/") if p]
        if method == "GET":
            cur = db
            for p in parts:
                if not isinstance(cur, dict) or p not in cur:
                    return None
                cur = cur[p]
            return copy.deepcopy(cur)
        if method == "PUT":
            cur = db
            for p in parts[:-1]:
                cur = cur.setdefault(p, {})
            cur[parts[-1]] = copy.deepcopy(data)
            return copy.deepcopy(data)
        if method == "PATCH":
            cur = db
            for p in parts:
                cur = cur.setdefault(p, {})
            for k, v in data.items():
                cur[k] = copy.deepcopy(v)
            return copy.deepcopy(data)
        if method == "DELETE":
            cur = db
            for p in parts[:-1]:
                if not isinstance(cur, dict) or p not in cur:
                    return None
                cur = cur[p]
            cur.pop(parts[-1], None)
            return None
        return None

    m._firebase_http = mock_http
    task = asyncio.create_task(m.main())

    async def wait_for(cond, desc, max_iters=250):
        for _ in range(max_iters):
            if cond():
                return
            await asyncio.sleep(0.02)
        raise AssertionError(f"Timeout aguardando {desc} (estado={m.estado!r})")

    def click(rect):
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=rect.center))

    def key(k):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, unicode="", mod=0))

    await wait_for(lambda: m.splash_anim_concluida, "splash")
    key(pygame.K_SPACE)
    await wait_for(lambda: m.estado == "menu" and "online" in m.rects_botoes_menu, "menu")

    # Lobby UI
    click(m.rects_botoes_menu["online"])
    await wait_for(lambda: m.estado == "salas_menu" and "criar" in m.rects_botoes_salas, "salas_menu")
    click(m.rects_botoes_salas["criar"])
    await wait_for(lambda: m.estado == "lobby" and "sair" in m.rects_botoes_lobby, "lobby")
    assert "iniciar" not in m.rects_botoes_lobby

    # 2º jogador entra -> botão INICIAR habilita
    sala = db["salas"][m.codigo_sala_atual]
    sala["jogadores"]["p_guest"] = {
        "nome": "Trinity", "avatar": 2, "ordem": 1,
        "conectado_em": int(time.time()), "ultimo_ping": int(time.time()),
    }
    await wait_for(lambda: "iniciar" in m.rects_botoes_lobby, "botão iniciar habilitado")
    click(m.rects_botoes_lobby["sair"])
    await wait_for(lambda: m.estado == "salas_menu", "voltar do lobby")
    click(m.rects_botoes_salas["voltar"])
    await wait_for(lambda: m.estado == "menu" and "local" in m.rects_botoes_menu, "voltar ao menu")

    # Prólogo scroll local
    click(m.rects_botoes_menu["local"])
    await wait_for(lambda: m.estado == "prologo", "prologo")
    y1 = m.prologo_scroll_y
    await asyncio.sleep(0.12)
    assert m.prologo_scroll_y < y1

    pygame.event.post(pygame.event.Event(pygame.QUIT))
    await asyncio.wait_for(task, timeout=3)
    print("[OK] UI ponta a ponta (Splash, Menu, Lobby 1->2 jogadores, Prólogo)")


def main():
    check_syntax()
    check_regras_locais()
    asyncio.run(check_protocolo_online())
    asyncio.run(check_ui_end_to_end())
    print("\nTodos os testes passaram com sucesso!")


if __name__ == "__main__":
    main()
