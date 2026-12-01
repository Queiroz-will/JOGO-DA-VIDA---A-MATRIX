# main.py
# Versão Multiplayer Online (Pygbag / Firebase) + Frames Pré-escalonados + Otimizado

import pygame
import asyncio
import sys
import os
import re
import time
import random
import math
import json
import traceback
from utils import (
    desenhar_texto, desenhar_botao, desenhar_janela_central, MatrixRain,
    BRANCO, PRETO, VERDE, VERMELHO, AZUL, AMARELO, CINZA,
    VERDE_MATRIX, PRETO_MATRIX, desenhar_texto_formatado
)
import jogo

pygame.init()
MIXER_OK = False
try:
    pygame.mixer.init()
    MIXER_OK = True
except Exception as e:
    print(f"Aviso: áudio indisponível ({e}).")

# ----------------------------
# Multiplayer (Firebase) — estado em firebase_sync.session
# ----------------------------
import firebase_sync as fb
from firebase_sync import session as online
import lobby_ui
import ui_shell

FIREBASE_URL = fb.FIREBASE_URL
ROOM_CODE_RE = fb.ROOM_CODE_RE
LOBBY_TIMEOUT_S = fb.LOBBY_TIMEOUT_S

# Compat / atalhos locais usados pelo loop e pelos testes
input_codigo_sala = ""
pilula_final_peao = None
vencedor_nome = ""
cutscene_duracao_ms = 0
animacao_remota_idx = None
animacao_remota_destino = None
animacao_remota_passos = 0
animacao_remota_direcao = 1
timer_animacao_remota = 0
aviso_copia_ate = 0

# Espelhos legados (smoke_test / UI) <-> online session
codigo_sala_atual = ""
papel_jogador = None
meu_player_id = online.meu_player_id
meu_nome_online = online.meu_nome
meu_avatar_online = online.meu_avatar
meu_idx = None
host_id_sala = ""
max_jogadores_sala = 4
lobby_jogadores = []
editando_nome_lobby = False
versao_partida_local = 0


def _pull_online():
    """Copia session -> espelhos do main."""
    global codigo_sala_atual, papel_jogador, meu_player_id, meu_nome_online, meu_avatar_online
    global meu_idx, host_id_sala, max_jogadores_sala, lobby_jogadores, editando_nome_lobby
    global versao_partida_local, msg_rede, aviso_copia_ate, tarefa_sync
    codigo_sala_atual = online.codigo_sala
    papel_jogador = online.papel
    meu_player_id = online.meu_player_id
    meu_nome_online = online.meu_nome
    meu_avatar_online = online.meu_avatar
    meu_idx = online.meu_idx
    host_id_sala = online.host_id
    max_jogadores_sala = online.max_jogadores
    lobby_jogadores = list(online.lobby_jogadores)
    editando_nome_lobby = online.editando_nome
    versao_partida_local = online.versao_partida
    msg_rede = online.msg_rede
    aviso_copia_ate = online.aviso_copia_ate
    tarefa_sync = online.tarefa_sync


def _push_online():
    """Copia espelhos do main -> session."""
    online.codigo_sala = codigo_sala_atual
    online.papel = papel_jogador
    online.meu_player_id = meu_player_id
    online.meu_nome = meu_nome_online
    online.meu_avatar = meu_avatar_online
    online.meu_idx = meu_idx
    online.host_id = host_id_sala
    online.max_jogadores = max_jogadores_sala
    online.lobby_jogadores = list(lobby_jogadores)
    online.editando_nome = editando_nome_lobby
    online.versao_partida = versao_partida_local

# ----------------------------
# Configurações da tela (1280x720 fixo para o navegador)
# ----------------------------
LARGURA, ALTURA = 1280, 720
TELA = pygame.display.set_mode((LARGURA, ALTURA))
pygame.display.set_caption("Jogo da Vida - A Matrix (Carregando...)")

# ----------------------------
# Estado global do jogo (PRECISA existir no nível do módulo:
# o 'global x' dentro de main() não cria a variável, só aponta para ela)
# ----------------------------
num_jogadores = 2
estado = "splash_screen"
nomes = ["", "", "", ""]
foco_jogador = 0
jogador_selecionando = 0
personagens_escolhidos = []
estado_anterior_opcoes = None
prologo_scroll_y = ALTURA
PROLOGO_LINES = []
animacao_em_andamento = False
peao_animando = None
passos_restantes = 0
passos_direcao = 1
o_que_fazer_depois_anim = None
animacao_replay = False
timer_animacao = 0
frame_atual = 0
timer_frame = 0
splash_frame_atual = 0
splash_timer_frame = 0
splash_anim_concluida = False
splash_som_iniciado = False
cutscene_frame_atual = 0
cutscene_timer_frame = 0
cutscene_som_iniciado = False
estado_anim_dado = "nenhum"
movimento_ja_publicado = False
sala_pendente = ""
timer_anim_dado = 0
dado_frame_atual = 0
dado_frame_timer = 0
dado_resultado_sorteado = 0
passo_splash = 1
passo_cutscene = 1
fim_pagina = 0

# =====================================================================================
# TELA DE LOADING
# =====================================================================================

try:
    fonte_loading_titulo = pygame.font.SysFont("arialblack", 36)
    fonte_loading_rain = pygame.font.SysFont("consolas", 18)
except:
    fonte_loading_titulo = pygame.font.SysFont(None, 40) 
    fonte_loading_rain = pygame.font.SysFont(None, 20)  

class LoadingRain:
    def __init__(self, largura, altura, fonte):
        self.largura = largura
        self.altura = altura
        self.fonte = fonte
        self.tam_fonte_w = fonte.size("0")[0]
        self.tam_fonte_h = fonte.get_height()
        self.colunas = max(1, largura // self.tam_fonte_w)
        self.y_pos = [random.randint(-200, 0) for _ in range(self.colunas)]
        self.vel = [random.randint(2, 6) for _ in range(self.colunas)]
        self.caracteres = ['0', '1']
        self.glifos = {c: fonte.render(c, True, (0, 150, 58)) for c in self.caracteres}

    def desenhar(self, tela):
        cor_verde = (0, 255, 70)
        for i in range(self.colunas):
            surf = self.glifos[random.choice(self.caracteres)]
            x = i * self.tam_fonte_w
            y = self.y_pos[i]
            if 0 <= y <= self.altura: tela.blit(surf, (x, y))
            self.y_pos[i] = self.y_pos[i] + self.vel[i]
            if self.y_pos[i] > self.altura: self.y_pos[i] = random.randint(-100, 0)

def desenhar_tela_loading(progresso, total, rain_effect):
    ui_shell.desenhar_loading(
        TELA,
        progresso,
        total,
        rain_effect,
        fonte_loading_titulo,
        fonte_loading_rain,
        LARGURA,
        ALTURA,
        pygame.time.get_ticks(),
    )
    pygame.display.flip()

# Variáveis globais de assets e controle
fonte = fonte_titulo = fonte_subtitulo = fonte_botao = fonte_mono = fonte_prologo = fonte_peao_nome = None
VOLUME_GERAL = 1.0  
VOLUME_MUSICA = 0.5 
VOLUME_EFEITOS = 0.5 
click_sound = move_sound = dice_roll_sound = falha_sound = splash_sound = cutscene_sound = None
personagem_sprites = {}
selecao_sprites = {}
peao_sprites = {}
splash_frames = []
cutscene_frames = [] 
regras_bg_sprite = None 
personagens_nomes_cartas = ["neo", "trinity", "morpheus", "oraculo", "operador", "smith", "merovingio", "gemeos", "arquiteto"]
DADO_TAMANHO = (150, 150)
dice_roll_sprites = []
dice_result_sprites = {}

def aplicar_volumes():
    if not MIXER_OK:
        return
    try:
        pygame.mixer.music.set_volume(VOLUME_GERAL * VOLUME_MUSICA)
    except Exception:
        pass
    vol_fx = VOLUME_GERAL * VOLUME_EFEITOS
    for som in (click_sound, move_sound, dice_roll_sound, falha_sound, splash_sound, cutscene_sound):
        if som:
            try:
                som.set_volume(vol_fx)
            except Exception:
                pass

def _tocar_musica():
    if not MIXER_OK:
        return
    try:
        if not pygame.mixer.music.get_busy():
            pygame.mixer.music.play(-1)
    except Exception:
        pass

def _parar_musica():
    if not MIXER_OK:
        return
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass

def _pausar_musica():
    if not MIXER_OK:
        return
    try:
        pygame.mixer.music.pause()
    except Exception:
        pass

def _despausar_musica():
    if not MIXER_OK:
        return
    try:
        pygame.mixer.music.unpause()
    except Exception:
        pass

def _achar_audio(base):
    for nome in (base, base.lower(), base.capitalize()):
        for ext in (".ogg", ".wav", ".mp3"):
            p = os.path.join("assets", nome + ext)
            if os.path.exists(p):
                return p
    return None

def _listar_frames(pasta, passo):
    """Lista os frames que EXISTEM de verdade na pasta (não assume 0001..0188)."""
    try:
        arqs = sorted(f for f in os.listdir(os.path.join("assets", pasta)) if f.lower().endswith(".png"))
    except Exception:
        arqs = []
    return arqs[::passo]

def carregar_assets():
    global passo_splash, passo_cutscene
    global fonte, fonte_titulo, fonte_subtitulo, fonte_botao, fonte_mono, fonte_prologo, fonte_peao_nome
    global click_sound, move_sound, dice_roll_sound, falha_sound, splash_sound, cutscene_sound
    global personagem_sprites, selecao_sprites, peao_sprites, splash_frames, cutscene_frames, regras_bg_sprite
    global dice_roll_sprites, dice_result_sprites

    is_web = (sys.platform == "emscripten")
    passo_splash = 6 if is_web else 1
    passo_cutscene = 6 if is_web else 1
    arqs_splash = _listar_frames("frames_splash", passo_splash)
    arqs_cut = _listar_frames("frames_cutscene", passo_cutscene)

    total_assets = 7 + 7 + len(personagens_nomes_cartas) + (4*2) + 1 + (6*2) + len(arqs_splash) + len(arqs_cut)
    progresso = 0

    fonte = pygame.font.SysFont("arial", 24); progresso += 1; yield progresso, total_assets
    fonte_titulo = pygame.font.SysFont("arialblack", 55); progresso += 1; yield progresso, total_assets
    fonte_subtitulo = pygame.font.SysFont("arialblack", 32); progresso += 1; yield progresso, total_assets
    fonte_botao = pygame.font.SysFont("arialblack", 26); progresso += 1; yield progresso, total_assets
    fonte_mono = pygame.font.SysFont("consolas", 20); progresso += 1; yield progresso, total_assets
    fonte_prologo = pygame.font.SysFont("arialblack", 30); progresso += 1; yield progresso, total_assets
    fonte_peao_nome = pygame.font.SysFont("arial", 16, bold=True); progresso += 1; yield progresso, total_assets

    if MIXER_OK:
        try: pygame.mixer.music.load(_achar_audio("musica_menu"))
        except: pass
    progresso += 1; yield progresso, total_assets

    try: click_sound = pygame.mixer.Sound(_achar_audio("click")) if MIXER_OK else None
    except: click_sound = None
    progresso += 1; yield progresso, total_assets

    try: move_sound = pygame.mixer.Sound(_achar_audio("move")) if MIXER_OK else None
    except: move_sound = None
    progresso += 1; yield progresso, total_assets

    try: dice_roll_sound = pygame.mixer.Sound(_achar_audio("dados")) if MIXER_OK else None
    except: dice_roll_sound = None
    progresso += 1; yield progresso, total_assets

    try: falha_sound = pygame.mixer.Sound(_achar_audio("falha")) if MIXER_OK else None
    except: falha_sound = None
    progresso += 1; yield progresso, total_assets

    try: splash_sound = pygame.mixer.Sound(_achar_audio("splash")) if MIXER_OK else None
    except: splash_sound = None
    progresso += 1; yield progresso, total_assets

    try: cutscene_sound = pygame.mixer.Sound(_achar_audio("cutcine")) if MIXER_OK else None
    except: cutscene_sound = None
    progresso += 1; yield progresso, total_assets
    aplicar_volumes()
    
    for nome in personagens_nomes_cartas:
        try:
            imagem = pygame.image.load(os.path.join("assets", "images", f"{nome}.png")).convert_alpha()
            personagem_sprites[nome] = pygame.transform.scale(imagem, (90, 90))
        except: pass
        progresso += 1; yield progresso, total_assets

    for i in range(1, 5):
        try:
            img_selecao = pygame.image.load(os.path.join("assets", "images", f"programador_{i}.png")).convert_alpha()
            selecao_sprites[i] = pygame.transform.scale(img_selecao, (120, 120))
            progresso += 1; yield progresso, total_assets
            peao_sprites[i] = pygame.image.load(os.path.join("assets", "personagens", f"programador_{i}.png")).convert_alpha()
            progresso += 1; yield progresso, total_assets
        except: pass

    # Pré-escala os frames de splash na carga para evitar travamentos no loop
    for arq in arqs_splash:
        try:
            img = pygame.image.load(os.path.join("assets", "frames_splash", arq)).convert_alpha()
            img_escalada = pygame.transform.scale(img, (LARGURA, ALTURA))
            splash_frames.append(img_escalada)
        except: pass
        progresso += 1; yield progresso, total_assets

    try: regras_bg_sprite = pygame.transform.scale(pygame.image.load(os.path.join("assets", "images", "regras_bg.png")).convert_alpha(), (LARGURA, ALTURA))
    except: pass
    progresso += 1; yield progresso, total_assets

    for i in range(1, 7): 
        try:
            img = pygame.image.load(os.path.join("assets", "dados", f"ROLL_{i:02d}.png")).convert_alpha()
            dice_roll_sprites.append(pygame.transform.scale(img, DADO_TAMANHO))
        except: pass
        progresso += 1; yield progresso, total_assets

    for i in range(1, 7): 
        try:
            img = pygame.image.load(os.path.join("assets", "dados", f"DADO_{i}.png")).convert_alpha()
            dice_result_sprites[i] = pygame.transform.scale(img, DADO_TAMANHO)
        except: pass
        progresso += 1; yield progresso, total_assets

    # Pré-escala os frames de cutscene na carga
    for arq in arqs_cut:
        try:
            img = pygame.image.load(os.path.join("assets", "frames_cutscene", arq)).convert_alpha()
            img_escalada = pygame.transform.scale(img, (LARGURA, ALTURA))
            cutscene_frames.append(img_escalada)
        except: pass
        progresso += 1; yield progresso, total_assets


# Funções de ponte Firebase <-> loop do jogo
msg_rede = ""  # espelho; preferir online.msg_rede
tarefa_entrar = None
tarefa_sync = None

def e_minha_vez():
    return fb.e_minha_vez()


async def _firebase_http(url, method="GET", data=None, timeout=8.0):
    """Compat: retorna só o payload (smoke_test / legado)."""
    payload, _status, _etag = await fb.firebase_http(url, method=method, data=data, timeout=timeout)
    return payload

def _reset_anim_local():
    global animacao_em_andamento, peao_animando, passos_restantes, o_que_fazer_depois_anim
    global estado_anim_dado, timer_anim_dado, dado_resultado_sorteado
    global animacao_remota_idx, animacao_remota_destino, animacao_remota_passos, timer_animacao_remota
    animacao_em_andamento = False
    peao_animando = None
    passos_restantes = 0
    o_que_fazer_depois_anim = None
    estado_anim_dado = "nenhum"
    timer_anim_dado = 0
    dado_resultado_sorteado = 0
    animacao_remota_idx = None
    animacao_remota_destino = None
    animacao_remota_passos = 0
    timer_animacao_remota = 0

def _limpar_estado_online_local():
    fb.limpar_estado_online_local(_reset_anim_local)
    global pilula_final_peao, vencedor_nome
    pilula_final_peao = None
    vencedor_nome = ""
    _pull_online()

def iniciar_animacao_remota(peao_idx, destino):
    """Espectador: anima peão remoto casa a casa até o destino (sem teleporte)."""
    global animacao_remota_idx, animacao_remota_destino, animacao_remota_passos
    global animacao_remota_direcao, timer_animacao_remota, animacao_em_andamento, peao_animando
    global passos_restantes, passos_direcao, o_que_fazer_depois_anim
    if peao_idx is None or peao_idx < 0 or peao_idx >= len(jogo.peoes):
        return
    peao = jogo.peoes[peao_idx]
    destino = max(0, min(jogo.NUM_CASAS - 1, int(destino)))
    if peao["pos"] == destino:
        return
    # Reusa o pipeline de animação local em modo remoto (sem puxar carta ao terminar)
    animacao_em_andamento = True
    peao_animando = peao
    passos_restantes = abs(destino - peao["pos"])
    passos_direcao = 1 if destino > peao["pos"] else -1
    o_que_fazer_depois_anim = "REMOTO"
    animacao_remota_idx = peao_idx
    animacao_remota_destino = destino
    animacao_remota_passos = passos_restantes
    animacao_remota_direcao = passos_direcao
    timer_animacao_remota = 0

def _entrar_em_partida_da_sala(dados):
    global num_jogadores, pilula_final_peao
    global cutscene_frame_atual, cutscene_som_iniciado, cutscene_duracao_ms, estado
    partida = dados.get("partida") if isinstance(dados, dict) else None
    if not isinstance(partida, dict) or not partida.get("peoes"):
        return False
    peoes_remotos = partida["peoes"]
    num_jogadores = len(peoes_remotos)
    jogo.resetar_partida()
    jogo.criar_jogadores_online(peoes_remotos)
    jogo.jogador_atual = int(partida.get("turno", 0)) % max(1, len(jogo.peoes))
    online.meu_idx = next((i for i, p in enumerate(jogo.peoes) if p.get("player_id") == online.meu_player_id), None)
    online.versao_partida = int(dados.get("versao", 1))
    global meu_idx, versao_partida_local
    meu_idx = online.meu_idx
    versao_partida_local = online.versao_partida
    _parar_musica()
    if cutscene_frames:
        estado = "cutscene"
        cutscene_frame_atual = 0
        cutscene_duracao_ms = 0
        cutscene_som_iniciado = False
    else:
        estado = "jogo"
        _tocar_musica()
    return True

def _on_fim(vencedor_idx):
    global vencedor_nome, estado, fim_pagina
    if isinstance(vencedor_idx, int) and 0 <= vencedor_idx < len(jogo.peoes):
        vencedor_nome = jogo.peoes[vencedor_idx]["nome"]
    estado = "fim"
    fim_pagina = 0

def _on_pilula_final(pilula):
    global pilula_final_peao, estado
    p_idx = pilula.get("jogador_idx")
    if isinstance(p_idx, int) and 0 <= p_idx < len(jogo.peoes):
        pilula_final_peao = jogo.peoes[p_idx]
    if isinstance(pilula.get("opcoes"), dict):
        jogo.pilula_final_destino = {int(k): v for k, v in pilula["opcoes"].items()}
    estado = "pilula_final"

def _on_falha_pilula(p_idx):
    global msg_rede, estado
    nome_falha = jogo.peoes[p_idx]["nome"] if isinstance(p_idx, int) and 0 <= p_idx < len(jogo.peoes) else "Um jogador"
    if p_idx != online.meu_idx:
        msg_rede = online.msg_rede = f"{nome_falha} escolheu a pílula errada e voltou ao Início!"
        if falha_sound:
            try:
                falha_sound.play()
            except Exception:
                pass

def _cfg_hooks():
    fb.hooks["get_estado"] = lambda: estado
    fb.hooks["set_estado"] = lambda s: _set_estado(s)
    fb.hooks["on_entrar_partida"] = _entrar_em_partida_da_sala
    fb.hooks["on_voltar_lobby"] = lambda: _set_estado("lobby")
    fb.hooks["on_falha_pilula"] = _on_falha_pilula
    fb.hooks["on_fim"] = _on_fim
    fb.hooks["on_pilula_final"] = _on_pilula_final
    fb.hooks["esta_animando_local"] = lambda: animacao_em_andamento or estado_anim_dado != "nenhum"
    fb.hooks["iniciar_animacao_remota"] = iniciar_animacao_remota
    fb.hooks["serializar_peoes"] = fb.serializar_peoes_padrao
    fb.hooks["extra_reset_local"] = _reset_anim_local

def _set_estado(s):
    global estado
    estado = s

async def firebase_criar_sala(codigo):
    _cfg_hooks()
    _push_online()
    ok = await fb.firebase_criar_sala(codigo)
    _pull_online()
    return ok

async def firebase_entrar_sala(codigo):
    _cfg_hooks()
    _push_online()
    ok = await fb.firebase_entrar_sala(codigo)
    _pull_online()
    return ok

async def firebase_atualizar_perfil_lobby():
    _push_online()
    await fb.firebase_atualizar_perfil_lobby()
    _pull_online()

async def firebase_definir_pronto(pronto):
    _push_online()
    await fb.firebase_definir_pronto(pronto)
    _pull_online()

async def firebase_iniciar_partida_lobby():
    _cfg_hooks()
    _push_online()
    ok = await fb.firebase_iniciar_partida_lobby()
    _pull_online()
    return ok

async def firebase_sync_lobby():
    _cfg_hooks()
    _push_online()
    await fb.firebase_sync_lobby()
    _pull_online()

async def firebase_sair_sala():
    _push_online()
    await fb.firebase_sair_sala(_reset_anim_local)
    _pull_online()
    global pilula_final_peao, vencedor_nome
    pilula_final_peao = None
    vencedor_nome = ""

def firebase_publicar_estado_partida(estado_jogo_override="jogando", evento=None, pilula=None, vencedor_idx=None):
    global tarefa_sync
    _push_online()
    fb.firebase_publicar_estado_partida(estado_jogo_override, evento, pilula, vencedor_idx)
    tarefa_sync = online.tarefa_sync

async def firebase_voltar_ao_lobby_online():
    _cfg_hooks()
    _push_online()
    await fb.firebase_voltar_ao_lobby_online()
    _pull_online()

async def firebase_sync_partida():
    _cfg_hooks()
    _push_online()
    await fb.firebase_sync_partida()
    _pull_online()

def copiar_codigo_sala(codigo):
    global aviso_copia_ate
    if sys.platform == "emscripten":
        try:
            import platform
            platform.window.eval(f"navigator.clipboard && navigator.clipboard.writeText({__import__('json').dumps(codigo)});")
        except Exception:
            pass
    else:
        try:
            pygame.scrap.init()
            pygame.scrap.put(pygame.SCRAP_TEXT, codigo.encode("utf-8"))
        except Exception:
            pass
    online.aviso_copia_ate = pygame.time.get_ticks() + 2000
    aviso_copia_ate = online.aviso_copia_ate


# Telas de Desenho
rects_botoes_menu = {}
rects_botoes_salas = {}
rects_botoes_entrar = {}
rects_botoes_lobby = {}
rects_botoes_opcoes = {}
rects_botoes_ajuda = {}
rects_botoes_qtd = {}
rects_botoes_nome = {}
rects_botoes_selecao = {}
rects_botoes_pilula = {}
rects_botoes_pausa = {}
rects_botoes_prologo = {}
rects_botoes_regras = {}
rects_botoes_fim = {}
ajuda_pagina = 0

def desenhar_splash_screen(splash_frames, splash_frame_atual, splash_anim_concluida):
    TELA.fill(PRETO_MATRIX)
    if splash_frames and splash_frame_atual < len(splash_frames):
        TELA.blit(splash_frames[splash_frame_atual], (0, 0))
    ui_shell.desenhar_splash_overlay(
        TELA,
        LARGURA,
        ALTURA,
        fonte_titulo,
        fonte_botao,
        fonte_mono or fonte_botao,
        pygame.time.get_ticks(),
        concluida=(not splash_frames or splash_anim_concluida),
    )

def desenhar_menu(rain_effect):
    global rects_botoes_menu
    rects_botoes_menu = ui_shell.desenhar_menu_principal(
        TELA, rain_effect, LARGURA, ALTURA, fonte_titulo, fonte_botao, fonte_mono or fonte_botao, pygame.time.get_ticks()
    )

def desenhar_salas_menu(rain_effect):
    global rects_botoes_salas
    rects_botoes_salas = ui_shell.desenhar_salas(
        TELA, rain_effect, LARGURA, ALTURA, fonte_titulo, fonte_botao, fonte_mono or fonte_botao, pygame.time.get_ticks()
    )

def desenhar_entrar_sala(rain_effect):
    global rects_botoes_entrar
    rects_botoes_entrar = ui_shell.desenhar_entrar(
        TELA, rain_effect, LARGURA, ALTURA, input_codigo_sala, fonte_titulo, fonte_botao, fonte_mono or fonte_botao, pygame.time.get_ticks()
    )

def desenhar_ajuda(rain_effect):
    global rects_botoes_ajuda
    rects_botoes_ajuda = ui_shell.desenhar_ajuda(
        TELA,
        rain_effect,
        LARGURA,
        ALTURA,
        fonte_titulo,
        fonte_botao,
        fonte_mono or fonte_botao,
        fonte or fonte_botao,
        ajuda_pagina,
        pygame.time.get_ticks(),
    )

def desenhar_lobby(rain_effect, cursor_on):
    global rects_botoes_lobby
    rects_botoes_lobby = lobby_ui.desenhar_lobby(
        TELA,
        rain_effect,
        cursor_on,
        largura=LARGURA,
        altura=ALTURA,
        codigo_sala=codigo_sala_atual,
        lobby_jogadores=lobby_jogadores,
        meu_player_id=meu_player_id,
        host_id=host_id_sala,
        max_jogadores=max_jogadores_sala,
        meu_nome=meu_nome_online,
        meu_avatar=meu_avatar_online,
        editando_nome=editando_nome_lobby,
        papel=papel_jogador,
        vitorias=online.vitorias,
        url_sala=fb.url_da_sala(codigo_sala_atual) if codigo_sala_atual else "",
        aviso_copia_ate=aviso_copia_ate,
        selecao_sprites=selecao_sprites,
        fonte_titulo=fonte_titulo,
        fonte_botao=fonte_botao,
        fonte=fonte,
        fonte_mono=fonte_mono,
        fonte_peao_nome=fonte_peao_nome,
    )

def desenhar_opcoes(rain_effect, VOLUME_GERAL, VOLUME_MUSICA, VOLUME_EFEITOS, estado_anterior_opcoes):
    global rects_botoes_opcoes
    texto_voltar = "Voltar à Pausa" if estado_anterior_opcoes == "pausa" else "Voltar ao Menu"
    rects_botoes_opcoes = ui_shell.desenhar_opcoes_shell(
        TELA,
        rain_effect,
        LARGURA,
        ALTURA,
        fonte_titulo,
        fonte_botao,
        fonte_mono or fonte_botao,
        VOLUME_GERAL,
        VOLUME_MUSICA,
        VOLUME_EFEITOS,
        texto_voltar,
        pygame.time.get_ticks(),
    )

def desenhar_qtd_jogadores(rain_effect):
    global rects_botoes_qtd
    rects_botoes_qtd = {}
    ui_shell.fundo_shell(TELA, rain_effect)
    card = pygame.Rect(int(LARGURA * 0.16), int(ALTURA * 0.16), int(LARGURA * 0.68), int(ALTURA * 0.62))
    ui_shell.desenhar_glass(TELA, card, radius=18)
    ui_shell.desenhar_titulo_neon(TELA, "PROGRAMADORES", LARGURA // 2, card.top + 58, fonte_titulo, ui_shell.NEON, pygame.time.get_ticks())
    desenhar_texto(TELA, "Quantos despertam nesta sessão?", LARGURA // 2, card.top + 112, ui_shell.TEXTO_MUTED, True, fonte_mono or fonte_botao)
    legendas = {2: "DUPLA", 3: "TRIO", 4: "ESQUADRA"}
    btn_w, btn_h, spacing = 180, 150, 28
    total_width = 3 * btn_w + 2 * spacing
    start_x = LARGURA // 2 - total_width // 2
    y_pos = card.top + 170
    mouse = pygame.mouse.get_pos()
    for i in range(2, 5):
        x_pos = start_x + (i - 2) * (btn_w + spacing)
        rect = pygame.Rect(x_pos, y_pos + ui_shell.desloc(), btn_w, btn_h)
        hover = rect.collidepoint(mouse)
        pygame.draw.rect(TELA, (14, 32, 20) if hover else (8, 16, 12), rect, border_radius=12)
        pygame.draw.rect(TELA, ui_shell.NEON if hover else ui_shell.BORDA, rect, 1, border_radius=12)
        desenhar_texto(TELA, str(i), rect.centerx, rect.centery - 16, BRANCO, True, fonte_titulo)
        desenhar_texto(TELA, legendas[i], rect.centerx, rect.bottom - 36, ui_shell.TEXTO_MUTED, True, fonte_mono or fonte_botao)
        rects_botoes_qtd[i] = rect

def desenhar_nome(rain_effect, num_jogadores, nomes, foco_jogador, cursor_on):
    global rects_botoes_nome
    rects_botoes_nome = {}
    ui_shell.fundo_shell(TELA, rain_effect)
    card = pygame.Rect(int(LARGURA * 0.22), int(ALTURA * 0.10), int(LARGURA * 0.56), int(ALTURA * 0.78))
    ui_shell.desenhar_glass(TELA, card, radius=18)
    ui_shell.desenhar_titulo_neon(TELA, "IDENTIFIQUEM-SE", LARGURA // 2, card.top + 52, fonte_titulo, ui_shell.NEON, pygame.time.get_ticks())
    teclas_legenda = ["A", "G", "J", "L"]
    campo_w, campo_h = int(LARGURA * 0.42), 52
    campos_y = card.top + 110
    for i in range(num_jogadores):
        x = LARGURA // 2 - campo_w // 2
        y = campos_y + i * (campo_h + 12) + ui_shell.desloc()
        pygame.draw.rect(TELA, (8, 18, 12), (x, y, campo_w, campo_h), border_radius=8)
        cor_borda = ui_shell.NEON if foco_jogador == i else ui_shell.BORDA
        pygame.draw.rect(TELA, cor_borda, (x, y, campo_w, campo_h), 1, border_radius=8)
        texto = nomes[i] + ("_" if cursor_on and foco_jogador == i else "")
        rects_botoes_nome[f"campo{i}"] = pygame.Rect(x, y, campo_w, campo_h)
        desenhar_texto(TELA, f"Programador {i+1} ({teclas_legenda[i]}): {texto}", x + 14, y + campo_h // 2 - 12, BRANCO, False, fonte_mono)
    btn_w, btn_h = 280, 52
    btn_y = campos_y + num_jogadores * (campo_h + 12) + 24
    rects_botoes_nome["confirmar"] = ui_shell.desenhar_botao_neon(
        TELA, "CONFIRMAR", LARGURA // 2 - btn_w // 2, btn_y, btn_w, btn_h, estilo="primary", fonte=fonte_botao
    )

def desenhar_selecao_personagem(rain_effect, jogador_selecionando, personagens_escolhidos):
    global rects_botoes_selecao
    rects_botoes_selecao = {}
    ui_shell.fundo_shell(TELA, rain_effect)
    nome_jogador = jogo.peoes[jogador_selecionando]['nome']
    ui_shell.desenhar_titulo_neon(TELA, f"{nome_jogador}, escolha seu avatar", LARGURA // 2, int(ALTURA * 0.16), fonte_titulo, ui_shell.NEON, pygame.time.get_ticks())
    num_chars = len(selecao_sprites)
    tile_w, tile_h = 150, 190
    spacing = 18
    total_w = num_chars * tile_w + (num_chars - 1) * spacing
    start_x = LARGURA // 2 - total_w // 2
    y_pos = int(ALTURA * 0.34)
    mouse_pos = pygame.mouse.get_pos()
    for i in range(1, num_chars + 1):
        tile = pygame.Rect(start_x + (i - 1) * (tile_w + spacing), y_pos, tile_w, tile_h)
        rects_botoes_selecao[i] = tile
        sprite = selecao_sprites[i]
        escolhido = i in personagens_escolhidos
        hover = tile.collidepoint(mouse_pos) and not escolhido
        pygame.draw.rect(TELA, (14, 28, 18) if hover else (8, 14, 11), tile, border_radius=12)
        pygame.draw.rect(TELA, (70, 74, 70) if escolhido else (ui_shell.NEON if hover else ui_shell.BORDA), tile, 1, border_radius=12)
        img = pygame.transform.scale(sprite, (110, 110))
        TELA.blit(img, img.get_rect(center=(tile.centerx, tile.top + 78)))
        desenhar_texto(TELA, "ESCOLHIDO" if escolhido else f"AVATAR {i}", tile.centerx, tile.bottom - 28, CINZA if escolhido else BRANCO, True, fonte_mono or fonte)

def desenhar_prologo(rain_effect, prologo_scroll_y, PROLOGO_LINES):
    global rects_botoes_prologo
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    rects_botoes_prologo = {} 
    
    line_height = fonte_prologo.get_linesize()
    for i, line in enumerate(PROLOGO_LINES):
        y_pos = prologo_scroll_y + (i * line_height)
        if 80 < y_pos < ALTURA - 100:
            desenhar_texto(TELA, line, LARGURA // 2, y_pos, (186, 214, 190), True, fonte_prologo)
    pygame.draw.rect(TELA, (0, 0, 0), (0, 0, LARGURA, 72))
    pygame.draw.rect(TELA, (0, 0, 0), (0, ALTURA - 88, LARGURA, 88))
    desenhar_texto(TELA, "PRÓLOGO", LARGURA // 2, 36, ui_shell.NEON, True, fonte_botao)

    btn_w, btn_h = 140, 50
    btn_x, btn_y = LARGURA - btn_w - 20, ALTURA - btn_h - 20
    rects_botoes_prologo["pular"] = ui_shell.desenhar_botao_neon(
        TELA, "PULAR", btn_x, btn_y, btn_w, btn_h, estilo="danger", fonte=fonte_botao
    )
    return prologo_scroll_y + (len(PROLOGO_LINES) * line_height)

def desenhar_cutscene(cutscene_frames, cutscene_frame_atual):
    TELA.fill(PRETO_MATRIX)
    if cutscene_frames and cutscene_frame_atual < len(cutscene_frames):
        frame_atual_img = cutscene_frames[cutscene_frame_atual]
        TELA.blit(frame_atual_img, (0, 0))
    else:
        desenhar_texto(TELA, "Carregando...", LARGURA // 2, ALTURA // 2, BRANCO, True, fonte)
    pygame.draw.rect(TELA, (0, 0, 0), (0, 0, LARGURA, 28))
    pygame.draw.rect(TELA, (0, 0, 0), (0, ALTURA - 42, LARGURA, 42))
    desenhar_texto(TELA, "toque ou pressione uma tecla para seguir", LARGURA // 2, ALTURA - 21, ui_shell.cor_pulso(ui_shell.MUTED, pygame.time.get_ticks(), 0.65, 1.0), True, fonte_mono or fonte)

def desenhar_regras():
    global rects_botoes_regras
    rects_botoes_regras = {}
    if regras_bg_sprite: TELA.blit(regras_bg_sprite, (0, 0))
    else: TELA.fill(PRETO_MATRIX)
    regras = ("1. Use sua tecla (A, G, J, L) para jogar o dado na sua vez.\n\n"
              "2. O peão se moverá casa por casa. Após parar, a carta do local será revelada.\n\n"
              "3. Siga as instruções das cartas para avançar ou recuar.\n\n"
              "4. O objetivo é chegar à 'Saída' e fazer a escolha final correta para escapar da Matrix.")
    ui_shell.desenhar_painel_texto(TELA, "REGRAS", regras, fonte_titulo, fonte, LARGURA, ALTURA)
    btn_w, btn_h = 350, 60
    btn_x = LARGURA // 2 - btn_w // 2
    btn_y = ALTURA - 85
    rects_botoes_regras["iniciar"] = ui_shell.desenhar_botao_neon(
        TELA, "INICIAR FUGA", btn_x, btn_y, btn_w, btn_h, estilo="primary", fonte=fonte_botao
    )

def desenhar_tabuleiro():
    agora = pygame.time.get_ticks()
    casa_vez = jogo.peoes[jogo.jogador_atual]["pos"] if jogo.peoes else -1
    for idx, (x, y) in enumerate(jogo.CASAS):
        if idx == 0:
            fill, borda = (0, 36, 18), (0, 120, 64)
        elif idx == jogo.NUM_CASAS - 1:
            fill, borda = (36, 28, 8), (170, 140, 60)
        elif idx == casa_vez:
            fill, borda = (0, 28, 14), ui_shell.cor_pulso((0, 180, 90), agora, 0.65, 1.0)
        else:
            fill, borda = (0, 18, 8), (0, 58, 30)
        pygame.draw.rect(TELA, fill, (x, y, jogo.CASA_TAM, jogo.CASA_TAM), border_radius=6)
        pygame.draw.rect(TELA, borda, (x, y, jogo.CASA_TAM, jogo.CASA_TAM), 1, border_radius=6)
        if idx == 0:
            desenhar_texto(TELA, "Início", x + jogo.CASA_TAM // 2, y + jogo.CASA_TAM // 2, (150, 210, 168), True, fonte_peao_nome)
        elif idx == jogo.NUM_CASAS - 1:
            desenhar_texto(TELA, "Saída", x + jogo.CASA_TAM // 2, y + jogo.CASA_TAM // 2, (214, 196, 120), True, fonte_peao_nome)

def desenhar_linhas_tabuleiro():
    casas = jogo.CASAS
    for i in range(len(casas) - 1):
        x1, y1 = casas[i]
        x2, y2 = casas[i + 1]
        pygame.draw.line(
            TELA, (0, 64, 32),
            (x1 + jogo.CASA_TAM // 2, y1 + jogo.CASA_TAM // 2),
            (x2 + jogo.CASA_TAM // 2, y2 + jogo.CASA_TAM // 2),
            width=2,
        )
    if len(casas) < 2:
        return
    t = ((pygame.time.get_ticks() % 9000) / 9000) * (len(casas) - 1)
    i = int(t)
    f = t - i
    x1, y1 = casas[i]
    x2, y2 = casas[min(i + 1, len(casas) - 1)]
    cx = x1 + (x2 - x1) * f + jogo.CASA_TAM / 2
    cy = y1 + (y2 - y1) * f + jogo.CASA_TAM / 2
    pygame.draw.circle(TELA, (0, 190, 88), (int(cx), int(cy)), 4)

def desenhar_hud():
    agora = pygame.time.get_ticks()
    teclas_legenda = ["A", "G", "J", "L"]
    linhas = max(1, len(jogo.peoes))
    alto = 16 + 24 * linhas
    esquerda, topo = 12, 8
    fim_x = jogo.CASAS[0][0] - 14 if jogo.CASAS else 300
    painel = pygame.Rect(esquerda, topo, max(160, fim_x - esquerda), alto)
    pygame.draw.rect(TELA, (6, 12, 9), painel, border_radius=8)
    pygame.draw.rect(TELA, (0, 80, 44), painel, 1, border_radius=8)
    clip_anterior = TELA.get_clip()
    TELA.set_clip(painel.inflate(-16, -6))
    for i, p in enumerate(jogo.peoes):
        ativo = i == jogo.jogador_atual
        cor = ui_shell.cor_pulso((214, 196, 120), agora, 0.75, 1.0) if ativo else (140, 176, 150)
        sufixo = f" [{teclas_legenda[i]}]" if not codigo_sala_atual else ("  você" if i == meu_idx else "")
        texto_status = f"{p['nome']}{sufixo}  casa {p['pos']+1}"
        if p.get("buff_ativo"):
            texto_status += "  buff"
        if p.get("ignorar_proxima_negativa"):
            texto_status += "  escudo"
        desenhar_texto(TELA, texto_status, painel.left + 12, painel.top + 8 + i * 24, cor, False, fonte_mono)
    TELA.set_clip(clip_anterior)
    if not jogo.peoes:
        return
    jogador_da_vez = jogo.peoes[jogo.jogador_atual]
    pill = pygame.Rect(LARGURA - 250, 10, 230, 36)
    pygame.draw.rect(TELA, (8, 16, 12), pill, border_radius=8)
    if codigo_sala_atual and e_minha_vez():
        pygame.draw.rect(TELA, ui_shell.cor_pulso((0, 160, 74), agora), pill, 1, border_radius=8)
        desenhar_texto(TELA, "SUA VEZ", pill.centerx, pill.centery, (186, 230, 196), True, fonte_mono)
    else:
        pygame.draw.rect(TELA, (0, 80, 44), pill, 1, border_radius=8)
        desenhar_texto(TELA, f"Vez de {jogador_da_vez['nome'][:14]}", pill.centerx, pill.centery, (214, 196, 120), True, fonte_mono)
    if codigo_sala_atual:
        desenhar_texto(TELA, f"Sala {codigo_sala_atual}", LARGURA - 135, 58, (140, 176, 150), True, fonte_mono)

def desenhar_jogo(rain_effect, frame_atual, estado_anim_dado, dado_frame_atual, dado_resultado_sorteado):
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_tabuleiro()
    desenhar_linhas_tabuleiro()

    ocupacao = {}
    for i, p in enumerate(jogo.peoes):
        idx = min(p["pos"], len(jogo.CASAS)-1)
        ocupacao.setdefault(idx, []).append(i)

    for i, p in enumerate(jogo.peoes):
        char_id = p.get("personagem_id")
        idx = min(p["pos"], len(jogo.CASAS)-1)
        x, y = jogo.CASAS[idx]
        cor_nome = (0, 255, 0) if p.get("buff_ativo") else BRANCO
        grupo = ocupacao[idx]
        offset = int((grupo.index(i) - (len(grupo) - 1) / 2) * 14)

        if char_id in peao_sprites:
            spritesheet = peao_sprites[char_id]
            frame_width = max(1, spritesheet.get_width() // 2)
            peao_img = spritesheet.subsurface(pygame.Rect(frame_width * frame_atual, 0, frame_width, spritesheet.get_height()))
            peao_img_redimensionada = pygame.transform.scale(peao_img, (55, 55))
            peao_rect = peao_img_redimensionada.get_rect(center=(x + jogo.CASA_TAM//2 + offset, y + jogo.CASA_TAM//2))
            TELA.blit(peao_img_redimensionada, peao_rect)
            if i == jogo.jogador_atual:
                desenhar_texto(TELA, p['nome'], peao_rect.centerx, peao_rect.top - 8, cor_nome, True, fonte_peao_nome)
        else:
            circ_x = int(x + jogo.CASA_TAM//2 + offset)
            circ_y = int(y + jogo.CASA_TAM//2)
            pygame.draw.circle(TELA, p["cor"], (circ_x, circ_y), 16)
            if i == jogo.jogador_atual:
                desenhar_texto(TELA, p['nome'], circ_x, circ_y - 25, cor_nome, True, fonte_peao_nome)

    desenhar_hud()
    
    if jogo.mensagem_carta:
        w, h = int(LARGURA * 0.66), 300
        cx = LARGURA // 2
        dy = ui_shell.popup_offset(jogo.mensagem_carta)
        ret_fundo = pygame.Rect(cx - w // 2, ALTURA // 2 - h // 2 + dy, w, h)
        ui_shell.desenhar_glass(TELA, ret_fundo, radius=14)
        desenhar_texto(TELA, "TRANSMISSÃO", cx, ret_fundo.top + 28, ui_shell.NEON, True, fonte_subtitulo)
        y_pos_sprite = ret_fundo.top + 65
        if jogo.personagem_carta and jogo.personagem_carta in personagem_sprites:
            sprite = personagem_sprites[jogo.personagem_carta]
            sprite_rect = sprite.get_rect(center=(cx, y_pos_sprite + sprite.get_height()//2 - 10))
            TELA.blit(sprite, sprite_rect); y_pos_texto = sprite_rect.bottom + 10
        else: y_pos_texto = y_pos_sprite
        ret_texto = pygame.Rect(ret_fundo.left + 30, y_pos_texto, w - 60, h - (y_pos_texto - ret_fundo.top) - 50)
        desenhar_texto_formatado(TELA, jogo.mensagem_carta, BRANCO, ret_texto, fonte)
        if jogo.aguardando_carta:
            if e_minha_vez():
                tecla_str = pygame.key.name(jogo.peoes[jogo.jogador_atual]['tecla']).upper()
                dica = f"Toque em CONTINUAR ou pressione ({tecla_str})!" if codigo_sala_atual else f"Pressione sua tecla ({tecla_str}) para continuar!"
                desenhar_texto(TELA, dica, cx, ret_fundo.bottom - 25, AMARELO, True, fonte)
            else:
                nome_vez = jogo.peoes[jogo.jogador_atual]['nome']
                desenhar_texto(TELA, f"Aguardando {nome_vez} continuar...", cx, ret_fundo.bottom - 25, CINZA, True, fonte)
            
    if estado_anim_dado == "rolando" and dice_roll_sprites:
        frame = dice_roll_sprites[dado_frame_atual]
        bob = int(math.sin(pygame.time.get_ticks() * 0.02) * 8)
        TELA.blit(frame, frame.get_rect(center=(LARGURA // 2, ALTURA // 2 + bob)))
    elif estado_anim_dado == "resultado" and dado_resultado_sorteado in dice_result_sprites:
        frame = dice_result_sprites[dado_resultado_sorteado]
        queda = int((1 - min(1, timer_anim_dado / 180)) * 16) if timer_anim_dado else 16
        TELA.blit(frame, frame.get_rect(center=(LARGURA // 2, ALTURA // 2 + queda)))
    desenhar_botoes_jogo()

def desenhar_pausa():
    global rects_botoes_pausa
    rects_botoes_pausa = {}
    for y in range(0, ALTURA, 3):
        pygame.draw.line(TELA, (0, 0, 0), (0, y), (LARGURA, y))
    card = pygame.Rect(LARGURA // 2 - 280, int(ALTURA * 0.18), 560, 420)
    ui_shell.desenhar_glass(TELA, card, radius=16)
    ui_shell.desenhar_titulo_neon(TELA, "PAUSA", LARGURA // 2, card.top + 48, fonte_titulo, ui_shell.NEON, pygame.time.get_ticks())
    btn_w, btn_h = 340, 52
    btn_x = LARGURA // 2 - btn_w // 2
    y_start = card.top + 110
    rects_botoes_pausa["continuar"] = ui_shell.desenhar_botao_neon(
        TELA, "CONTINUAR", btn_x, y_start, btn_w, btn_h, estilo="primary", fonte=fonte_botao
    )
    rects_botoes_pausa["opcoes"] = ui_shell.desenhar_botao_neon(
        TELA, "OPÇÕES", btn_x, y_start + btn_h + 14, btn_w, btn_h, estilo="outline", fonte=fonte_botao
    )
    rects_botoes_pausa["menu"] = ui_shell.desenhar_botao_neon(
        TELA, "VOLTAR AO MENU", btn_x, y_start + 2 * (btn_h + 14), btn_w, btn_h, estilo="danger", fonte=fonte_botao
    )



rects_botoes_jogo = {}

def pedir_texto_web(titulo, atual=""):
    """No celular não há teclado físico: usa o prompt nativo do navegador."""
    if sys.platform != "emscripten":
        return None
    try:
        import platform
        r = platform.window.prompt(titulo, atual)
        return str(r) if r else None
    except Exception:
        return None

def _sair_splash():
    global estado, input_codigo_sala, tarefa_entrar, sala_pendente, msg_rede
    if splash_sound:
        splash_sound.stop()
    _tocar_musica()
    codigo = sala_pendente
    sala_pendente = ""
    if codigo:
        input_codigo_sala = codigo
        msg_rede = ""
        estado = "entrar_sala"
        if tarefa_entrar is None:
            tarefa_entrar = asyncio.create_task(firebase_entrar_sala(codigo))
    else:
        estado = "menu"

def acao_jogador():
    """Ação do jogador da vez: rolar o dado ou fechar a carta (tecla OU botão na tela)."""
    global estado_anim_dado, timer_anim_dado, dado_frame_timer, movimento_ja_publicado
    global animacao_em_andamento, peao_animando, passos_restantes, passos_direcao, o_que_fazer_depois_anim, animacao_replay
    if not e_minha_vez() or not jogo.peoes:
        return
    jogador = jogo.peoes[jogo.jogador_atual]
    if not animacao_em_andamento and not jogo.aguardando_carta and estado_anim_dado == "nenhum":
        movimento_ja_publicado = False
        estado_anim_dado = "rolando"; timer_anim_dado = 0; dado_frame_timer = 0
        if dice_roll_sound:
            try: dice_roll_sound.stop(); dice_roll_sound.play()
            except Exception: pass
    elif jogo.aguardando_carta:
        efeitos = jogo.aplicar_carta(jogador, jogo.carta_atual)
        jogo.aguardando_carta = False; jogo.mensagem_carta = None; jogo.personagem_carta = None; jogador['dado'] = 0
        movimento = efeitos.get("mov", 0)
        if "voltar_turno" in efeitos: movimento = jogador["pos_anterior"] - jogador["pos"]
        elif "voltar_inicio_fileira" in efeitos: movimento = ((jogador["pos"] // 8) * 8) - jogador["pos"]
        destino_final = max(0, min(jogo.NUM_CASAS - 1, jogador["pos"] + movimento))
        passos = abs(destino_final - jogador["pos"])
        if passos > 0:
            animacao_em_andamento = True; peao_animando = jogador; passos_restantes = passos
            passos_direcao = 1 if destino_final > jogador["pos"] else -1
            o_que_fazer_depois_anim = "AVANCAR_TURNO"
            animacao_replay = bool(efeitos.get("replay", False))
        else:
            jogo.avancar_turno(replay=efeitos.get("replay", False))
            if codigo_sala_atual:
                firebase_publicar_estado_partida()

def desenhar_botoes_jogo():
    """Botões de toque: jogar dado / continuar e pausa (para celular e tablet)."""
    global rects_botoes_jogo
    rects_botoes_jogo = {}
    if codigo_sala_atual and not e_minha_vez():
        nome_vez = jogo.peoes[jogo.jogador_atual]["nome"][:14] if jogo.peoes else ""
        r = pygame.Rect(LARGURA - 310, ALTURA - 85, 290, 58)
        pygame.draw.rect(TELA, (15, 25, 35), r, border_radius=8)
        pygame.draw.rect(TELA, (60, 110, 160), r, 2, border_radius=8)
        desenhar_texto(TELA, f"Vez de {nome_vez}...", r.centerx, r.centery, CINZA, True, fonte)
    elif not animacao_em_andamento and estado_anim_dado == "nenhum":
        rotulo = "CONTINUAR" if jogo.aguardando_carta else "JOGAR DADO"
        rects_botoes_jogo["acao"] = ui_shell.desenhar_botao_neon(
            TELA, rotulo, LARGURA - 290, ALTURA - 95, 270, 64, estilo="primary", fonte=fonte_botao
        )
    rects_botoes_jogo["pausa"] = ui_shell.desenhar_botao_neon(
        TELA, "PAUSA", 20, ALTURA - 70, 130, 48, estilo="outline", fonte=fonte
    )

def desenhar_pilula_final():
    global rects_botoes_pilula
    rects_botoes_pilula = {}
    TELA.fill(PRETO_MATRIX)
    nome = pilula_final_peao["nome"] if pilula_final_peao else (jogo.peoes[jogo.jogador_atual]["nome"] if jogo.peoes else "Programador")
    card = pygame.Rect(int(LARGURA * 0.14), int(ALTURA * 0.12), int(LARGURA * 0.72), int(ALTURA * 0.72))
    ui_shell.desenhar_glass(TELA, card, radius=18)
    ui_shell.desenhar_titulo_neon(TELA, "A ESCOLHA FINAL", LARGURA // 2, card.top + 56, fonte_titulo, ui_shell.NEON, pygame.time.get_ticks())
    desenhar_texto(TELA, f"{nome} chegou à Hardline", LARGURA // 2, card.top + 110, (214, 196, 120), True, fonte_subtitulo)
    desenhar_texto(TELA, "Uma pílula liberta. A outra devolve à simulação.", LARGURA // 2, card.top + 155, BRANCO, True, fonte)
    if e_minha_vez():
        btn_w, btn_h = 320, 90
        y = ALTURA * 0.52
        x0 = LARGURA // 2 - btn_w - 30
        x1 = LARGURA // 2 + 30
        rects_botoes_pilula[0] = ui_shell.desenhar_botao_neon(
            TELA, "PÍLULA VERMELHA", x0, y, btn_w, btn_h, estilo="danger", fonte=fonte_botao
        )
        rects_botoes_pilula[1] = ui_shell.desenhar_botao_neon(
            TELA, "PÍLULA AZUL", x1, y, btn_w, btn_h, estilo="outline", fonte=fonte_botao
        )
    else:
        desenhar_texto(TELA, f"Aguardando {nome} fazer a Escolha Final...", LARGURA // 2, ALTURA * 0.56, VERDE_MATRIX, True, fonte_botao)

def desenhar_tela_texto(titulo, texto, rotulo_botao, rotulo_sec=None):
    global rects_botoes_fim
    rects_botoes_fim = {}
    TELA.fill(PRETO_MATRIX)
    ui_shell.desenhar_painel_texto(TELA, titulo, texto, fonte_titulo, fonte, LARGURA, ALTURA)
    btn_w, btn_h = 320, 60
    btn_y = ALTURA - 85
    if rotulo_sec:
        x0 = LARGURA // 2 - btn_w - 20
        x1 = LARGURA // 2 + 20
        rects_botoes_fim["sec"] = ui_shell.desenhar_botao_neon(
            TELA, rotulo_sec, x0, btn_y, btn_w, btn_h, estilo="primary", fonte=fonte_botao
        )
        rects_botoes_fim["acao"] = ui_shell.desenhar_botao_neon(
            TELA, rotulo_botao, x1, btn_y, btn_w, btn_h, estilo="danger", fonte=fonte_botao
        )
    else:
        btn_x = LARGURA // 2 - btn_w // 2
        rects_botoes_fim["acao"] = ui_shell.desenhar_botao_neon(
            TELA, rotulo_botao, btn_x, btn_y, btn_w, btn_h, estilo="primary", fonte=fonte_botao
        )

# =====================================================================================
# LOOP PRINCIPAL ASSÍNCRONO (`async def main`) COM TRY-EXCEPT E TRACEBACK
# =====================================================================================
async def main():
    try:
        global LARGURA, ALTURA, TELA, estado, nomes, foco_jogador, num_jogadores
        global jogador_selecionando, personagens_escolhidos, estado_anterior_opcoes
        global prologo_scroll_y, PROLOGO_LINES, animacao_em_andamento, peao_animando
        global passos_restantes, passos_direcao, o_que_fazer_depois_anim, animacao_replay
        global timer_animacao, frame_atual, timer_frame, splash_frame_atual, splash_timer_frame
        global splash_anim_concluida, splash_som_iniciado, cutscene_frame_atual, cutscene_timer_frame
        global cutscene_som_iniciado, cutscene_duracao_ms, estado_anim_dado, timer_anim_dado, dado_frame_atual
        global dado_frame_timer, dado_resultado_sorteado, input_codigo_sala, codigo_sala_atual, fim_pagina, tarefa_entrar, tarefa_sync, msg_rede
        global movimento_ja_publicado, sala_pendente
        global meu_nome_online, meu_avatar_online, editando_nome_lobby, pilula_final_peao, vencedor_nome
        global VOLUME_GERAL, VOLUME_MUSICA, VOLUME_EFEITOS, click_sound, move_sound, dice_roll_sound, falha_sound, splash_sound, cutscene_sound
        global ajuda_pagina

        # Inicialização do Loading
        loading_rain_effect = LoadingRain(LARGURA, ALTURA, fonte_loading_rain)
        asset_loader = carregar_assets() 
        carregando = True
        progresso_atual = 0
        total_assets = 1 

        TELA.fill(PRETO_MATRIX)
        desenhar_tela_loading(0, 1, loading_rain_effect)

        while carregando:
            for evento in pygame.event.get():
                if evento.type == pygame.QUIT: 
                    pygame.quit()
                    return

            try:
                resultado = next(asset_loader)
                progresso_atual, total_assets = resultado
            except StopIteration:
                carregando = False
                progresso_atual = total_assets
            
            desenhar_tela_loading(progresso_atual, total_assets, loading_rain_effect)
            await asyncio.sleep(0) # Essencial para o Pygbag

        # Re-semeia RNG + player_id com crypto do navegador (WASM começa determinístico)
        fb.garantir_identidade_unica(forcar=True)
        _pull_online()

        pygame.display.set_caption("Jogo da Vida - A Matrix") 
        jogo.criar_tabuleiro(LARGURA, ALTURA) 
        jogo.criar_jogadores(num_jogadores=2) 
        rain_effect = MatrixRain(LARGURA, ALTURA, fonte_mono) 

        # Estados
        SPLASH_SCREEN, MENU, SALAS_MENU, LOBBY, ENTRAR_SALA, OPCOES, AJUDA = (
            "splash_screen", "menu", "salas_menu", "lobby", "entrar_sala", "opcoes", "ajuda"
        )
        QTD_JOGADORES, NOME, SELECAO_PERSONAGEM, PROLOGO, CUTSCENE, REGRAS = "qtd_jogadores", "nome", "selecao_personagem", "prologo", "cutscene", "regras"
        JOGO, PILULA_FINAL, PILULA_FALHA, FIM, PAUSA = "jogo", "pilula_final", "pilula_falha", "fim", "pausa"
        estado = SPLASH_SCREEN 

        cursor_on = True
        cursor_timer = 0
        PROLOGO_LINES = [] 
        prologo_scroll_y = ALTURA

        TEMPO_PASSO = 100 
        TEMPO_FRAME = 200
        TEMPO_FRAME_SPLASH = (1000 // 24) * passo_splash 
        TEMPO_FRAME_CUTSCENE = (1000 // 24) * passo_cutscene 
        DURACAO_CUTSCENE_1FRAME = 2500
        DURACAO_ANIM_DADO = 1000   
        DURACAO_MOSTRAR_DADO = 1000 
        TEMPO_FRAME_DADO = 50      

        clock = pygame.time.Clock()
        ultimo_sync_firebase = 0
        frame_atual = 0
        timer_frame = 0

        sala_pendente = fb.codigo_da_url()
        rodando = True
        while rodando:
            delta_time = clock.tick(60)
            mouse_pos = pygame.mouse.get_pos() 
            tempo_atual = pygame.time.get_ticks()

            # Sincronização do Firebase via timer (800ms no lobby, 220ms na partida)
            if codigo_sala_atual:
                if estado == LOBBY and (tempo_atual - ultimo_sync_firebase > 800):
                    ultimo_sync_firebase = tempo_atual
                    if tarefa_sync is None or tarefa_sync.done():
                        tarefa_sync = asyncio.create_task(firebase_sync_lobby())
                elif estado in (JOGO, PILULA_FINAL, PILULA_FALHA, FIM) and (tempo_atual - ultimo_sync_firebase > 220):
                    ultimo_sync_firebase = tempo_atual
                    if tarefa_sync is None or tarefa_sync.done():
                        tarefa_sync = asyncio.create_task(firebase_sync_partida())

            eventos = pygame.event.get()
            for evento in eventos:
                if evento.type == pygame.QUIT: 
                    if codigo_sala_atual:
                        await firebase_sair_sala()
                    rodando = False

                if evento.type == pygame.MOUSEBUTTONUP and evento.button == 1: 
                    mouse_pos = evento.pos
                    if estado == SPLASH_SCREEN:
                        _sair_splash()
                    elif estado == MENU:
                        if "local" in rects_botoes_menu and rects_botoes_menu["local"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            _limpar_estado_online_local()
                            jogo.resetar_partida()
                            estado = PROLOGO; PROLOGO_LINES = []; prologo_scroll_y = ALTURA + 50 
                        elif "online" in rects_botoes_menu and rects_botoes_menu["online"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            msg_rede = ""
                            estado = SALAS_MENU
                        elif "ajuda" in rects_botoes_menu and rects_botoes_menu["ajuda"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            ajuda_pagina = 0
                            estado = AJUDA
                        elif "opcoes" in rects_botoes_menu and rects_botoes_menu["opcoes"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            estado = OPCOES; estado_anterior_opcoes = "menu" 
                        elif "sair" in rects_botoes_menu and rects_botoes_menu["sair"].collidepoint(mouse_pos):
                            pygame.quit()
                            return

                    elif estado == AJUDA:
                        if "prev" in rects_botoes_ajuda and rects_botoes_ajuda["prev"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            ajuda_pagina = (ajuda_pagina - 1) % len(ui_shell.AJUDA_PAGINAS)
                        elif "next" in rects_botoes_ajuda and rects_botoes_ajuda["next"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            ajuda_pagina = (ajuda_pagina + 1) % len(ui_shell.AJUDA_PAGINAS)
                        elif "voltar" in rects_botoes_ajuda and rects_botoes_ajuda["voltar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            estado = MENU
                    
                    elif estado == SALAS_MENU:
                        if "criar" in rects_botoes_salas and rects_botoes_salas["criar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            _limpar_estado_online_local()
                            codigo_aleatorio = fb.gerar_codigo_sala(4)
                            tarefa_sync = asyncio.create_task(firebase_criar_sala(codigo_aleatorio))
                            ultimo_sync_firebase = tempo_atual
                            estado = LOBBY
                        elif "entrar" in rects_botoes_salas and rects_botoes_salas["entrar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            input_codigo_sala = ""; msg_rede = ""
                            estado = ENTRAR_SALA
                        elif "voltar" in rects_botoes_salas and rects_botoes_salas["voltar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            msg_rede = ""
                            estado = MENU

                    elif estado == ENTRAR_SALA:
                        if "campo" in rects_botoes_entrar and rects_botoes_entrar["campo"].collidepoint(mouse_pos):
                            txt = pedir_texto_web("Código da sala", input_codigo_sala)
                            if txt: input_codigo_sala = txt.strip().upper()[:6]
                        elif "conectar" in rects_botoes_entrar and rects_botoes_entrar["conectar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            if input_codigo_sala.strip() and tarefa_entrar is None:
                                tarefa_entrar = asyncio.create_task(firebase_entrar_sala(input_codigo_sala.strip().upper()))
                        elif "voltar" in rects_botoes_entrar and rects_botoes_entrar["voltar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            msg_rede = ""
                            estado = SALAS_MENU

                    elif estado == LOBBY:
                        if "copiar" in rects_botoes_lobby and rects_botoes_lobby["copiar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            copiar_codigo_sala(codigo_sala_atual)
                        elif "nome" in rects_botoes_lobby and rects_botoes_lobby["nome"].collidepoint(mouse_pos):
                            if sys.platform == "emscripten":
                                txt = pedir_texto_web("Seu nome no Lobby", meu_nome_online)
                                if txt:
                                    meu_nome_online = fb.sanitizar_nome(txt, meu_nome_online)
                                    asyncio.create_task(firebase_atualizar_perfil_lobby())
                            else:
                                editando_nome_lobby = True
                        elif "pronto" in rects_botoes_lobby and rects_botoes_lobby["pronto"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            atual = next((j.get("pronto") for j in lobby_jogadores if j["player_id"] == meu_player_id), False)
                            asyncio.create_task(firebase_definir_pronto(not atual))
                        elif "iniciar" in rects_botoes_lobby and rects_botoes_lobby["iniciar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            editando_nome_lobby = False
                            tarefa_sync = asyncio.create_task(firebase_iniciar_partida_lobby())
                        elif "sair" in rects_botoes_lobby and rects_botoes_lobby["sair"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            asyncio.create_task(firebase_sair_sala())
                            estado = SALAS_MENU
                        else:
                            if editando_nome_lobby:
                                editando_nome_lobby = False
                                meu_nome_online = fb.sanitizar_nome(meu_nome_online)
                                asyncio.create_task(firebase_atualizar_perfil_lobby())
                            avatares_outros = {j["avatar"] for j in lobby_jogadores if j["player_id"] != meu_player_id}
                            for av_id in range(1, 5):
                                r_av = rects_botoes_lobby.get(f"avatar_{av_id}")
                                if r_av and r_av.collidepoint(mouse_pos) and av_id not in avatares_outros:
                                    if click_sound: click_sound.play()
                                    meu_avatar_online = av_id
                                    asyncio.create_task(firebase_atualizar_perfil_lobby())
                                    break

                    elif estado == PROLOGO:
                        if "pular" in rects_botoes_prologo and rects_botoes_prologo["pular"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            PROLOGO_LINES = []; estado = QTD_JOGADORES
                    elif estado == REGRAS:
                        if "iniciar" in rects_botoes_regras and rects_botoes_regras["iniciar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            _parar_musica()
                            estado = CUTSCENE; cutscene_frame_atual = 0; cutscene_duracao_ms = 0; cutscene_som_iniciado = False 
                    elif estado == OPCOES:
                        if "geral-" in rects_botoes_opcoes and rects_botoes_opcoes["geral-"].collidepoint(mouse_pos): VOLUME_GERAL = max(0.0, round(VOLUME_GERAL - 0.1, 1))
                        elif "geral+" in rects_botoes_opcoes and rects_botoes_opcoes["geral+"].collidepoint(mouse_pos): VOLUME_GERAL = min(1.0, round(VOLUME_GERAL + 0.1, 1))
                        elif "musica-" in rects_botoes_opcoes and rects_botoes_opcoes["musica-"].collidepoint(mouse_pos): VOLUME_MUSICA = max(0.0, round(VOLUME_MUSICA - 0.1, 1))
                        elif "musica+" in rects_botoes_opcoes and rects_botoes_opcoes["musica+"].collidepoint(mouse_pos): VOLUME_MUSICA = min(1.0, round(VOLUME_MUSICA + 0.1, 1))
                        elif "efeitos-" in rects_botoes_opcoes and rects_botoes_opcoes["efeitos-"].collidepoint(mouse_pos): VOLUME_EFEITOS = max(0.0, round(VOLUME_EFEITOS - 0.1, 1))
                        elif "efeitos+" in rects_botoes_opcoes and rects_botoes_opcoes["efeitos+"].collidepoint(mouse_pos): VOLUME_EFEITOS = min(1.0, round(VOLUME_EFEITOS + 0.1, 1))
                        elif "voltar" in rects_botoes_opcoes and rects_botoes_opcoes["voltar"].collidepoint(mouse_pos):
                            estado = PAUSA if estado_anterior_opcoes == "pausa" else MENU; estado_anterior_opcoes = None 
                        aplicar_volumes()
                    elif estado == QTD_JOGADORES:
                        for i in range(2, 5):
                            if i in rects_botoes_qtd and rects_botoes_qtd[i].collidepoint(mouse_pos):
                                if click_sound: click_sound.play()
                                num_jogadores = i; jogo.criar_jogadores(num_jogadores); nomes = ["", "", "", ""]; foco_jogador = 0; estado = NOME; break
                    elif estado == NOME:
                        for i in range(num_jogadores):
                            r_campo = rects_botoes_nome.get(f"campo{i}")
                            if r_campo and r_campo.collidepoint(mouse_pos):
                                foco_jogador = i
                                txt = pedir_texto_web(f"Nome do Programador {i+1}", nomes[i])
                                if txt: nomes[i] = txt.strip()[:18]
                        if "confirmar" in rects_botoes_nome and rects_botoes_nome["confirmar"].collidepoint(mouse_pos):
                            for i in range(num_jogadores):
                                if nomes[i].strip(): jogo.peoes[i]["nome"] = nomes[i].strip()
                            jogador_selecionando = 0; personagens_escolhidos = []
                            estado = SELECAO_PERSONAGEM
                    elif estado == SELECAO_PERSONAGEM:
                        for i in range(1, len(selecao_sprites) + 1):
                            if i in rects_botoes_selecao and rects_botoes_selecao[i].collidepoint(mouse_pos) and i not in personagens_escolhidos:
                                jogo.peoes[jogador_selecionando]["personagem_id"] = i
                                personagens_escolhidos.append(i); jogador_selecionando += 1
                                if jogador_selecionando >= num_jogadores:
                                    jogador_selecionando = 0; personagens_escolhidos = []; estado = REGRAS 
                                break
                    elif estado == CUTSCENE:
                        estado = JOGO
                        if cutscene_sound: cutscene_sound.stop()
                        _tocar_musica()
                    elif estado == JOGO:
                        if "pausa" in rects_botoes_jogo and rects_botoes_jogo["pausa"].collidepoint(mouse_pos):
                            estado = PAUSA; _pausar_musica()
                        elif "acao" in rects_botoes_jogo and rects_botoes_jogo["acao"].collidepoint(mouse_pos):
                            acao_jogador()
                    elif estado == PILULA_FINAL:
                        if e_minha_vez():
                            for idx in (0, 1):
                                r_pilula = rects_botoes_pilula.get(idx)
                                if r_pilula and r_pilula.collidepoint(mouse_pos):
                                    if click_sound: click_sound.play()
                                    if jogo.aplicar_escolha_pilula_final(idx) == "sair":
                                        vencedor_nome = jogo.peoes[jogo.jogador_atual]["nome"]
                                        estado = FIM; fim_pagina = 0
                                        if codigo_sala_atual:
                                            firebase_publicar_estado_partida(
                                                estado_jogo_override="fim",
                                                pilula={"ativa": False, "jogador_idx": jogo.jogador_atual, "resultado": "vitoria"},
                                                vencedor_idx=jogo.jogador_atual,
                                            )
                                    else:
                                        jogo.resetar_peao(pilula_final_peao or jogo.peoes[jogo.jogador_atual])
                                        estado = PILULA_FALHA
                                        if falha_sound: falha_sound.play()
                                    break
                    elif estado == PILULA_FALHA:
                        if "acao" in rects_botoes_fim and rects_botoes_fim["acao"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            idx_falha = jogo.jogador_atual
                            jogo.avancar_turno()
                            estado = JOGO
                            if codigo_sala_atual:
                                firebase_publicar_estado_partida(
                                    pilula={"ativa": False, "jogador_idx": idx_falha, "resultado": "falha"}
                                )
                    elif estado == FIM:
                        if "sec" in rects_botoes_fim and rects_botoes_fim["sec"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            if codigo_sala_atual and papel_jogador == "host":
                                asyncio.create_task(firebase_voltar_ao_lobby_online())
                        elif "acao" in rects_botoes_fim and rects_botoes_fim["acao"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            if fim_pagina < len(jogo.PAGINAS_DO_EPILOGO) - 1:
                                fim_pagina += 1
                            else:
                                if codigo_sala_atual:
                                    asyncio.create_task(firebase_sair_sala())
                                jogo.resetar_partida(); fim_pagina = 0; vencedor_nome = ""; estado = MENU
                    elif estado == PAUSA:
                        if "continuar" in rects_botoes_pausa and rects_botoes_pausa["continuar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            estado = JOGO; _despausar_musica()
                        elif "opcoes" in rects_botoes_pausa and rects_botoes_pausa["opcoes"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            estado = OPCOES; estado_anterior_opcoes = "pausa"
                        elif "menu" in rects_botoes_pausa and rects_botoes_pausa["menu"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            if codigo_sala_atual:
                                asyncio.create_task(firebase_sair_sala())
                            else:
                                _limpar_estado_online_local()
                            estado = MENU; _despausar_musica(); jogo.resetar_partida()

                if evento.type == pygame.KEYDOWN:
                    if estado == SPLASH_SCREEN:
                        _sair_splash()
                    elif estado == PROLOGO:
                        PROLOGO_LINES = []; estado = QTD_JOGADORES 
                    elif estado == CUTSCENE:
                        estado = JOGO
                        if cutscene_sound: cutscene_sound.stop()
                        _tocar_musica()
                    elif estado == REGRAS: 
                        _parar_musica(); estado = CUTSCENE; cutscene_frame_atual = 0; cutscene_duracao_ms = 0; cutscene_som_iniciado = False 
                    elif estado == ENTRAR_SALA:
                        if evento.key == pygame.K_BACKSPACE: input_codigo_sala = input_codigo_sala[:-1]
                        elif evento.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            if input_codigo_sala.strip() and tarefa_entrar is None:
                                tarefa_entrar = asyncio.create_task(firebase_entrar_sala(input_codigo_sala.strip().upper()))
                        elif evento.key == pygame.K_ESCAPE:
                            msg_rede = ""; estado = SALAS_MENU
                        else:
                            ch = evento.unicode
                            if ch and len(ch) == 1 and ch.isalnum() and len(input_codigo_sala) < 6: input_codigo_sala += ch.upper()
                    elif estado == LOBBY:
                        if editando_nome_lobby:
                            if evento.key == pygame.K_BACKSPACE:
                                meu_nome_online = meu_nome_online[:-1]
                            elif evento.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                                editando_nome_lobby = False
                                meu_nome_online = fb.sanitizar_nome(meu_nome_online)
                                asyncio.create_task(firebase_atualizar_perfil_lobby())
                            else:
                                ch = evento.unicode
                                if ch and len(ch) == 1 and ch.isprintable() and len(meu_nome_online) < 18:
                                    meu_nome_online += ch
                        elif evento.key == pygame.K_ESCAPE:
                            asyncio.create_task(firebase_sair_sala())
                            estado = SALAS_MENU
                    elif estado == NOME:
                        if evento.key == pygame.K_TAB: foco_jogador = (foco_jogador + 1) % num_jogadores
                        elif evento.key == pygame.K_BACKSPACE: nomes[foco_jogador] = nomes[foco_jogador][:-1]
                        elif evento.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            for i in range(num_jogadores):
                                if nomes[i].strip(): jogo.peoes[i]["nome"] = nomes[i].strip()
                            jogador_selecionando = 0; personagens_escolhidos = []
                            estado = SELECAO_PERSONAGEM
                        else:
                            ch = evento.unicode
                            if ch and len(ch) == 1 and ch.isprintable() and len(nomes[foco_jogador]) < 18: nomes[foco_jogador] += ch
                    elif estado == JOGO:
                        if evento.key == pygame.K_ESCAPE: estado = PAUSA; _pausar_musica() 
                        elif jogo.peoes:
                            jogador = jogo.peoes[jogo.jogador_atual]
                            if codigo_sala_atual:
                                if e_minha_vez() and evento.key in (jogador["tecla"], pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                                    acao_jogador()
                            elif evento.key == jogador["tecla"]:
                                acao_jogador()
                    elif estado == PAUSA and evento.key == pygame.K_ESCAPE: 
                        estado = JOGO; _despausar_musica()

            if tarefa_entrar is not None and tarefa_entrar.done():
                try: entrou = tarefa_entrar.result()
                except Exception as e: entrou = False; msg_rede = f"Erro de conexão: {e}"
                tarefa_entrar = None
                if entrou and estado == ENTRAR_SALA:
                    ultimo_sync_firebase = tempo_atual
                    estado = LOBBY

            if estado != PAUSA:
                # 1. Atualizações de Tela de Splash
                if estado == SPLASH_SCREEN:
                    if not splash_som_iniciado and splash_sound: 
                        try: splash_sound.play() 
                        except: pass
                        splash_som_iniciado = True
                    if not splash_anim_concluida and splash_frames:
                        splash_timer_frame += delta_time
                        if splash_timer_frame > TEMPO_FRAME_SPLASH: splash_timer_frame = 0; splash_frame_atual += 1
                        if splash_frame_atual >= len(splash_frames): splash_frame_atual = max(0, len(splash_frames) - 1); splash_anim_concluida = True
                
                # 2. Atualizações do Prólogo
                if estado == PROLOGO:
                    prologo_scroll_y -= 0.85 * (delta_time / 16.6) 
                    if not PROLOGO_LINES:
                        max_width = LARGURA * 0.8 
                        for pagina in jogo.PAGINAS_DA_LORE:
                            paragrafos = pagina.split('\n\n') 
                            for paragrafo in paragrafos:
                                palavras = paragrafo.replace('\n', ' ').split(' ')
                                linha_atual = ""
                                for palavra in palavras:
                                    linha_teste = linha_atual + palavra + " "
                                    if fonte_prologo.size(linha_teste)[0] < max_width:
                                        linha_atual = linha_teste
                                    else:
                                        PROLOGO_LINES.append(linha_atual)
                                        linha_atual = palavra + " "
                                PROLOGO_LINES.append(linha_atual) 
                                PROLOGO_LINES.append("") 
                    pos_final = prologo_scroll_y + (len(PROLOGO_LINES) * fonte_prologo.get_linesize())
                    if pos_final < 0: 
                        PROLOGO_LINES = [] 
                        estado = QTD_JOGADORES 

                # 3. Atualizações de Cutscene
                if estado == CUTSCENE and not cutscene_frames:
                    estado = JOGO
                    _tocar_musica()
                if estado == CUTSCENE and cutscene_frames:
                    if not cutscene_som_iniciado and cutscene_sound: 
                        try: cutscene_sound.play() 
                        except: pass
                        cutscene_som_iniciado = True
                    if len(cutscene_frames) == 1:
                        cutscene_duracao_ms += delta_time
                        if cutscene_duracao_ms >= DURACAO_CUTSCENE_1FRAME:
                            estado = JOGO
                            if cutscene_sound: cutscene_sound.stop()
                            _tocar_musica()
                    else:
                        cutscene_timer_frame += delta_time
                        if cutscene_timer_frame > TEMPO_FRAME_CUTSCENE: cutscene_timer_frame = 0; cutscene_frame_atual += 1
                        if cutscene_frame_atual >= len(cutscene_frames): 
                            estado = JOGO
                            if cutscene_sound: cutscene_sound.stop()
                            _tocar_musica()

                # 4. Atualização do Cursor na Tela de Nome e Lobby
                if estado in (NOME, LOBBY):
                    cursor_timer += 1
                    if cursor_timer > 25: 
                        cursor_on = not cursor_on
                        cursor_timer = 0

                # 5. Atualização dos Frames de Animação dos Peões
                timer_frame += delta_time
                if timer_frame > TEMPO_FRAME:
                    timer_frame = 0
                    frame_atual = (frame_atual + 1) % 2

                # 6. Animação do Dado
                if estado_anim_dado == "rolando":
                    timer_anim_dado += delta_time; dado_frame_timer += delta_time
                    if dado_frame_timer > TEMPO_FRAME_DADO and dice_roll_sprites:
                        dado_frame_timer = 0; dado_frame_atual = random.randint(0, len(dice_roll_sprites) - 1)
                    if timer_anim_dado > DURACAO_ANIM_DADO:
                        estado_anim_dado = "resultado"; timer_anim_dado = 0
                        jogador = jogo.peoes[jogo.jogador_atual]
                        dado_resultado_sorteado = jogo.jogar_vez(jogador)
                        jogador['dado'] = dado_resultado_sorteado
                        destino_previsto = min(jogo.NUM_CASAS - 1, jogador["pos"] + dado_resultado_sorteado)
                        if codigo_sala_atual and destino_previsto > jogador["pos"]:
                            firebase_publicar_estado_partida(
                                evento={
                                    "tipo": "movimento",
                                    "peao_idx": jogo.jogador_atual,
                                    "destino": destino_previsto,
                                    "dado": dado_resultado_sorteado,
                                }
                            )
                            movimento_ja_publicado = True

                if estado_anim_dado == "resultado":
                    timer_anim_dado += delta_time
                    if timer_anim_dado > DURACAO_MOSTRAR_DADO:
                        estado_anim_dado = "nenhum"; timer_anim_dado = 0
                        if dice_roll_sound: dice_roll_sound.stop()
                        jogador = jogo.peoes[jogo.jogador_atual]
                        destino = min(jogo.NUM_CASAS - 1, jogador["pos"] + dado_resultado_sorteado)
                        passos = max(0, destino - jogador["pos"])
                        dado_resultado_sorteado = 0
                        if passos > 0:
                            animacao_em_andamento = True; peao_animando = jogador
                            passos_restantes = passos; passos_direcao = 1; o_que_fazer_depois_anim = "PUXAR_CARTA"
                            if codigo_sala_atual and not movimento_ja_publicado:
                                firebase_publicar_estado_partida(
                                    evento={
                                        "tipo": "movimento",
                                        "peao_idx": jogo.jogador_atual,
                                        "destino": destino,
                                        "dado": jogador.get("dado"),
                                    }
                                )
                            movimento_ja_publicado = False
                        else:
                            pilula_final_peao = jogador; estado = PILULA_FINAL; jogo.sortear_pilulas_final()
                            if codigo_sala_atual:
                                firebase_publicar_estado_partida(
                                    pilula={"ativa": True, "jogador_idx": jogo.jogador_atual, "opcoes": {str(k): v for k, v in jogo.pilula_final_destino.items()}, "resultado": None}
                                )

                # 7. Animação de Movimento dos Peões (local ou remota para espectadores)
                if animacao_em_andamento:
                    timer_animacao += delta_time 
                    if timer_animacao > TEMPO_PASSO: 
                        timer_animacao = 0
                        if passos_restantes > 0:
                            peao_animando["pos"] += passos_direcao; passos_restantes -= 1
                            if move_sound: move_sound.play()
                        if passos_restantes == 0:
                            animacao_em_andamento = False
                            peao_animando["pos"] = max(0, min(jogo.NUM_CASAS - 1, peao_animando["pos"]))
                            if o_que_fazer_depois_anim == "REMOTO":
                                if animacao_remota_destino is not None:
                                    peao_animando["pos"] = animacao_remota_destino
                            elif o_que_fazer_depois_anim == "PUXAR_CARTA":
                                if jogo.is_escolha_pilula_final(peao_animando["pos"]):
                                    pilula_final_peao = peao_animando; estado = PILULA_FINAL; jogo.sortear_pilulas_final()
                                    if codigo_sala_atual:
                                        firebase_publicar_estado_partida(
                                            pilula={"ativa": True, "jogador_idx": jogo.jogador_atual, "opcoes": {str(k): v for k, v in jogo.pilula_final_destino.items()}, "resultado": None}
                                        )
                                else:
                                    jogo.puxar_carta(peao_animando)
                                    if codigo_sala_atual:
                                        firebase_publicar_estado_partida(
                                            evento={"tipo": "carta", "mensagem_carta": jogo.mensagem_carta, "personagem_carta": jogo.personagem_carta, "aguardando_carta": True}
                                        )
                            elif o_que_fazer_depois_anim == "AVANCAR_TURNO":
                                if jogo.is_escolha_pilula_final(peao_animando["pos"]):
                                    pilula_final_peao = peao_animando; estado = PILULA_FINAL; jogo.sortear_pilulas_final()
                                    if codigo_sala_atual:
                                        firebase_publicar_estado_partida(
                                            pilula={"ativa": True, "jogador_idx": jogo.jogador_atual, "opcoes": {str(k): v for k, v in jogo.pilula_final_destino.items()}, "resultado": None}
                                        )
                                else:
                                    jogo.avancar_turno(replay=animacao_replay)
                                    animacao_replay = False
                                    if codigo_sala_atual:
                                        firebase_publicar_estado_partida()
                            o_que_fazer_depois_anim = None 

            ui_shell.preparar_frame(estado, tempo_atual)
            TELA.fill(PRETO_MATRIX)
            if estado == SPLASH_SCREEN: desenhar_splash_screen(splash_frames, splash_frame_atual, splash_anim_concluida)
            elif estado == MENU: desenhar_menu(rain_effect)
            elif estado == SALAS_MENU: desenhar_salas_menu(rain_effect)
            elif estado == ENTRAR_SALA: desenhar_entrar_sala(rain_effect)
            elif estado == LOBBY: desenhar_lobby(rain_effect, cursor_on)
            elif estado == AJUDA: desenhar_ajuda(rain_effect)
            elif estado == OPCOES: desenhar_opcoes(rain_effect, VOLUME_GERAL, VOLUME_MUSICA, VOLUME_EFEITOS, estado_anterior_opcoes)
            elif estado == QTD_JOGADORES: desenhar_qtd_jogadores(rain_effect)
            elif estado == NOME: desenhar_nome(rain_effect, num_jogadores, nomes, foco_jogador, cursor_on)
            elif estado == SELECAO_PERSONAGEM: desenhar_selecao_personagem(rain_effect, jogador_selecionando, personagens_escolhidos)
            elif estado == PROLOGO: desenhar_prologo(rain_effect, prologo_scroll_y, PROLOGO_LINES) 
            elif estado == CUTSCENE: desenhar_cutscene(cutscene_frames, cutscene_frame_atual) 
            elif estado == REGRAS: desenhar_regras()
            elif estado == JOGO: desenhar_jogo(rain_effect, frame_atual, estado_anim_dado, dado_frame_atual, dado_resultado_sorteado)
            elif estado == PILULA_FINAL: desenhar_pilula_final()
            elif estado == PILULA_FALHA: desenhar_tela_texto("FALHA NA PÍLULA", jogo.MENSAGEM_FALHA_PILULA, "Continuar")
            elif estado == FIM:
                titulo_fim = f"LIBERDADE - {vencedor_nome} VENCEU!" if vencedor_nome else "LIBERDADE"
                eh_ultima = fim_pagina >= len(jogo.PAGINAS_DO_EPILOGO) - 1
                rotulo_btn = "Voltar ao Menu" if eh_ultima else "Próximo"
                rotulo_lobby = "Revanche" if (eh_ultima and codigo_sala_atual and papel_jogador == "host") else None
                desenhar_tela_texto(titulo_fim, jogo.PAGINAS_DO_EPILOGO[fim_pagina], rotulo_btn, rotulo_lobby)
            elif estado == PAUSA: desenhar_jogo(rain_effect, frame_atual, estado_anim_dado, dado_frame_atual, dado_resultado_sorteado); desenhar_pausa() 

            ui_shell.revelar(TELA, tempo_atual)
            if msg_rede:
                largura_msg = fonte.size(str(msg_rede))[0] + 36
                aviso = pygame.Rect(LARGURA // 2 - largura_msg // 2, ALTURA - 46, largura_msg, 30)
                pygame.draw.rect(TELA, (16, 14, 6), aviso, border_radius=8)
                pygame.draw.rect(TELA, (140, 120, 48), aviso, 1, border_radius=8)
                desenhar_texto(TELA, msg_rede, aviso.centerx, aviso.centery, (224, 206, 130), True, fonte)

            pygame.display.flip()
            await asyncio.sleep(0) # Essencial para o navegador não congelar

    except Exception as e:
        traceback.print_exc()
        print(f"Erro fatal detectado no loop principal: {e}")

if __name__ == "__main__":
    asyncio.run(main())