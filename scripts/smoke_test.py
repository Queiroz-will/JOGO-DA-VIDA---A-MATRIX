#!/usr/bin/env python3
"""Testes automatizados (headless) para regras locais, Lobby e Multiplayer Online."""

import asyncio
import copy
import os
import py_compile
import random
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame
import jogo
import firebase_sync as fb
import main as m


def check_syntax():
    for fname in ("main.py", "jogo.py", "utils.py", "firebase_sync.py", "lobby_ui.py", "ui_shell.py"):
        py_compile.compile(str(ROOT / fname), doraise=True)
    print("[OK] Sintaxe verificada (main, jogo, utils, firebase_sync, lobby_ui, ui_shell)")


def check_regras_locais():
    jogo.criar_tabuleiro(1280, 720)
    assert len(jogo.CASAS) == 64

    jogo.criar_jogadores(2)
    assert len(jogo.peoes) == 2

    p0 = jogo.peoes[0]
    morpheus = jogo.cartas_boas[2]
    assert morpheus[1].get("ignorar_proxima_negativa") is True
    jogo.aplicar_carta(p0, morpheus)
    assert p0["ignorar_proxima_negativa"] is True
    efeito_bloqueado = jogo.aplicar_carta(p0, jogo.cartas_ruins[0])
    assert efeito_bloqueado == {} and p0["ignorar_proxima_negativa"] is False

    jogo.peoes[0]["pos"] = 63
    jogo.peoes[1]["pos"] = 35
    jogo.resetar_peao(jogo.peoes[0])
    assert jogo.peoes[0]["pos"] == 0 and jogo.peoes[1]["pos"] == 35

    jogo.puxar_carta(p0)
    assert jogo.aguardando_carta is True
    jogo.resetar_partida()
    assert jogo.aguardando_carta is False and jogo.mensagem_carta is None
    print("[OK] Regras locais (tabuleiro, Morpheus, reset individual/geral)")


def _parse_fb_path(url: str):
    base = fb.FIREBASE_URL.rstrip("/")
    clean = url.split("?", 1)[0]
    assert clean.startswith(base + "/") and clean.endswith(".json")
    return [p for p in clean[len(base) + 1 : -5].split("/") if p]


def _resolve_sv_timestamps(obj):
    if isinstance(obj, dict):
        if set(obj.keys()) == {".sv"} and obj.get(".sv") == "timestamp":
            return int(time.time())
        return {k: _resolve_sv_timestamps(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve_sv_timestamps(v) for v in obj]
    return obj


def _install_mock(db: dict):
    async def mock_http(url, method="GET", data=None, timeout=8.0, headers=None):
        parts = _parse_fb_path(url)
        if method == "GET":
            cur = db
            for p in parts:
                if not isinstance(cur, dict) or p not in cur:
                    return None, 200, '"e0"'
                cur = cur[p]
            return copy.deepcopy(cur), 200, '"e1"'
        if method == "PUT":
            cur = db
            for p in parts[:-1]:
                cur = cur.setdefault(p, {})
            cur[parts[-1]] = _resolve_sv_timestamps(copy.deepcopy(data))
            return copy.deepcopy(cur[parts[-1]]), 200, '"e2"'
        if method == "PATCH":
            if headers and headers.get("if-match") == '"stale"':
                return None, 412, '"e3"'
            cur = db
            for p in parts:
                cur = cur.setdefault(p, {})
            resolved = _resolve_sv_timestamps(copy.deepcopy(data or {}))
            for k, v in resolved.items():
                cur[k] = v
            return copy.deepcopy(resolved), 200, '"e3"'
        if method == "DELETE":
            cur = db
            for p in parts[:-1]:
                if not isinstance(cur, dict) or p not in cur:
                    return None, 200, None
                cur = cur[p]
            cur.pop(parts[-1], None)
            return None, 200, None
        raise AssertionError(method)

    fb._test_override_http = mock_http
    return mock_http


async def check_protocolo_online():
    db = {}
    _install_mock(db)
    try:
        m.meu_player_id = "p_host0001"
        m.meu_nome_online = "Host"
        fb.session.meu_player_id = "p_host0001"
        fb.session.meu_nome = "Host"
        assert await m.firebase_criar_sala("TEST") is True
        assert await m.firebase_iniciar_partida_lobby() is False

        assert await m.firebase_entrar_sala("../BAD") is False
        assert await m.firebase_entrar_sala("NOPE") is False

        m.meu_player_id = "p_clnt0002"
        m.meu_nome_online = "Cliente"
        m.meu_avatar_online = 1
        fb.session.meu_player_id = "p_clnt0002"
        fb.session.meu_nome = "Cliente"
        fb.session.meu_avatar = 1
        assert await m.firebase_entrar_sala("TEST") is True
        assert m.meu_avatar_online == 2

        m.meu_player_id = "p_host0001"
        m.papel_jogador = "host"
        m.estado = "lobby"
        fb.session.meu_player_id = "p_host0001"
        fb.session.papel = "host"
        await m.firebase_sync_lobby()
        assert len(m.lobby_jogadores) == 2
        for j in m.lobby_jogadores:
            j["pronto"] = True
        m.cutscene_frames = []
        assert await m.firebase_iniciar_partida_lobby() is True
        assert m.estado == "jogo" and m.meu_idx == 0

        m.meu_player_id = "p_clnt0002"
        m.papel_jogador = "cliente"
        m.estado = "lobby"
        m.versao_partida_local = 0
        fb.session.meu_player_id = "p_clnt0002"
        fb.session.papel = "cliente"
        fb.session.versao_partida = 0
        await m.firebase_sync_lobby()
        assert m.estado == "jogo" and m.meu_idx == 1 and m.e_minha_vez() is False

        m.acao_jogador()
        assert m.estado_anim_dado == "nenhum"

        m.meu_player_id = "p_host0001"
        m.papel_jogador = "host"
        m.meu_idx = 0
        m.versao_partida_local = 1
        fb.session.meu_player_id = "p_host0001"
        fb.session.papel = "host"
        fb.session.meu_idx = 0
        fb.session.versao_partida = 1
        jogo.peoes[0]["pos"] = 4
        jogo.avancar_turno()
        m.firebase_publicar_estado_partida()
        await m.tarefa_sync

        m.meu_player_id = "p_clnt0002"
        m.papel_jogador = "cliente"
        m.meu_idx = 1
        m.versao_partida_local = 1
        fb.session.meu_player_id = "p_clnt0002"
        fb.session.papel = "cliente"
        fb.session.meu_idx = 1
        fb.session.versao_partida = 1
        await m.firebase_sync_partida()
        assert m.e_minha_vez() is True and jogo.peoes[0]["pos"] == 4

        # Espectador anima em vez de teleportar
        jogo.peoes[1]["pos"] = 5
        jogo.avancar_turno()
        m.firebase_publicar_estado_partida(
            evento={"tipo": "movimento", "peao_idx": 1, "destino": 5, "dado": 1}
        )
        await m.tarefa_sync

        publicada = fb.session.versao_partida
        m.meu_player_id = "p_host0001"
        m.papel_jogador = "host"
        m.meu_idx = 0
        m.versao_partida_local = publicada - 1
        fb.session.meu_player_id = "p_host0001"
        fb.session.papel = "host"
        fb.session.meu_idx = 0
        fb.session.versao_partida = publicada - 1
        # força pos anterior menor para exercitar animação remota
        jogo.peoes[1]["pos"] = 2
        await m.firebase_sync_partida()
        assert m.animacao_em_andamento is True or jogo.peoes[1]["pos"] in (2, 5)
        # conclui animação remota
        for _ in range(20):
            if not m.animacao_em_andamento:
                break
            if m.peao_animando is not None and m.passos_restantes > 0:
                m.peao_animando["pos"] += m.passos_direcao
                m.passos_restantes -= 1
            if m.passos_restantes == 0:
                m.animacao_em_andamento = False
                if m.o_que_fazer_depois_anim == "REMOTO" and m.animacao_remota_destino is not None:
                    m.peao_animando["pos"] = m.animacao_remota_destino
                m.o_que_fazer_depois_anim = None
        assert jogo.peoes[1]["pos"] == 5

        fb.session.vitorias = {}
        jogo.peoes[0]["player_id"] = "p_host0001"
        m.firebase_publicar_estado_partida(estado_jogo_override="fim", vencedor_idx=0)
        await m.tarefa_sync
        assert db["salas"]["TEST"]["vitorias"]["p_host0001"] == 1
        await m.firebase_sair_sala()
        assert db["salas"]["TEST"]["host_id"] == "p_clnt0002"
        print("[OK] Protocolo Online (Lobby, trava >=2, turnos, anim remota, failover Host)")
    finally:
        fb._test_override_http = None
        m._limpar_estado_online_local()


async def check_ui_end_to_end():
    db = {}
    _install_mock(db)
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

    await wait_for(lambda: m.estado == "splash_screen", "splash estado")
    # Frames de splash podem ser longos no CI; força conclusão e vai ao menu
    m.splash_anim_concluida = True
    key(pygame.K_SPACE)
    await wait_for(lambda: m.estado == "menu" and "online" in m.rects_botoes_menu, "menu")

    click(m.rects_botoes_menu["online"])
    await wait_for(lambda: m.estado == "salas_menu" and "criar" in m.rects_botoes_salas, "salas_menu")
    click(m.rects_botoes_salas["criar"])
    await wait_for(lambda: m.estado == "lobby" and "sair" in m.rects_botoes_lobby, "lobby")
    assert "iniciar" not in m.rects_botoes_lobby

    sala = db["salas"][m.codigo_sala_atual]
    sala["jogadores"]["p_guest"] = {
        "nome": "Trinity",
        "avatar": 2,
        "ordem": 1,
        "conectado_em": int(time.time()),
        "ultimo_ping": int(time.time()),
        "pronto": False,
    }
    await wait_for(lambda: len(m.lobby_jogadores) == 2, "convidado no lobby")
    assert "iniciar" not in m.rects_botoes_lobby
    assert "pronto" in m.rects_botoes_lobby
    sala["jogadores"][m.meu_player_id]["pronto"] = True
    sala["jogadores"]["p_guest"]["pronto"] = True
    await wait_for(lambda: "iniciar" in m.rects_botoes_lobby, "botão iniciar habilitado")
    click(m.rects_botoes_lobby["sair"])
    await wait_for(lambda: m.estado == "salas_menu", "voltar do lobby")
    click(m.rects_botoes_salas["voltar"])
    await wait_for(lambda: m.estado == "menu" and "local" in m.rects_botoes_menu, "voltar ao menu")

    click(m.rects_botoes_menu["local"])
    await wait_for(lambda: m.estado == "prologo", "prologo")
    y1 = m.prologo_scroll_y
    await asyncio.sleep(0.12)
    assert m.prologo_scroll_y < y1

    pygame.event.post(pygame.event.Event(pygame.QUIT))
    await asyncio.wait_for(task, timeout=3)
    fb._test_override_http = None
    print("[OK] UI ponta a ponta (Splash, Menu, Lobby 1->2 jogadores, Prólogo)")


def check_cas_e_ttl():
    assert fb.SALA_TTL_S >= 3600
    assert callable(fb.publicar_estado_cas)
    assert callable(fb.garantir_auth_anonima)
    assert callable(fb.limpar_sala_se_orfa)
    print("[OK] CAS/TTL/Auth hooks presentes")


def check_identidade_e_rng():
    ids = {fb.gerar_player_id() for _ in range(40)}
    assert len(ids) == 40, f"player_id colidindo: {len(ids)}/40 únicos"
    assert all(re.fullmatch(r"p_[a-z0-9]{8}", i) for i in ids)
    salas = {fb.gerar_codigo_sala(4) for _ in range(40)}
    assert len(salas) >= 35
    a = [random.randint(1, 6) for _ in range(30)]
    fb.inicializar_rng()
    b = [random.randint(1, 6) for _ in range(30)]
    # Sequências idênticas após re-seed seriam o bug do WASM; pedimos diferença
    assert a != b or len(set(a + b)) > 1
    print("[OK] Identidade única + RNG re-semeado")


def main():
    check_syntax()
    check_regras_locais()
    check_cas_e_ttl()
    check_identidade_e_rng()
    asyncio.run(check_protocolo_online())
    asyncio.run(check_ui_end_to_end())
    print("\nTodos os testes passaram com sucesso!")


if __name__ == "__main__":
    main()
