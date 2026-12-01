# main.py
# Versão Multiplayer Online (Pygbag / Firebase) + Frames Pré-escalonados + Otimizado

import pygame
import asyncio
import sys
import os
import re
import time
import random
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
# Configuração do Firebase
# TODO(security): Para produção pública, proteger /salas/$codigo com regras RTDB e Firebase Auth anônimo.
# ----------------------------
FIREBASE_URL = "https://jogo-matrix-284c6-default-rtdb.firebaseio.com/"
ROOM_CODE_RE = re.compile(r"^[A-Z0-9]{4,6}$")
LOBBY_TIMEOUT_S = 25
# Timestamp do SERVIDOR do Firebase (o relógio de cada aparelho pode estar errado/diferente).
TS = {".sv": "timestamp"}
_ping_visto = {}   # player_id -> (valor_do_ping, quando_eu_vi_mudar)  [relógio local só como cronômetro]

codigo_sala_atual = ""
input_codigo_sala = ""
papel_jogador = None  # "host" ou "cliente"
meu_player_id = "p_" + "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=8))
meu_nome_online = f"Prog_{meu_player_id[-4:].upper()}"
meu_avatar_online = 1
meu_idx = None
host_id_sala = ""
max_jogadores_sala = 4
lobby_jogadores = []
editando_nome_lobby = False
versao_partida_local = 0
ultimo_ping_enviado = 0.0
aviso_copia_ate = 0
pilula_final_peao = None
vencedor_nome = ""
cutscene_duracao_ms = 0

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
        self.glifos = {c: fonte.render(c, True, (0, 255, 70)) for c in self.caracteres}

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
    TELA.fill(PRETO_MATRIX)
    rain_effect.desenhar(TELA)
    texto_surf = fonte_loading_titulo.render("ENTRANDO NA MATRIX, PREPARE-SE", True, BRANCO)
    texto_rect = texto_surf.get_rect(center=(LARGURA // 2, ALTURA // 2))
    TELA.blit(texto_surf, texto_rect)

    bar_w = LARGURA * 0.6
    bar_h = 25
    bar_x = LARGURA // 2 - bar_w // 2
    bar_y = ALTURA * 0.75
    percent = progresso / total
    current_w = max(0, bar_w * percent)
    
    pygame.draw.rect(TELA, (50, 50, 50), (bar_x, bar_y, bar_w, bar_h), border_radius=5)
    pygame.draw.rect(TELA, VERDE_MATRIX, (bar_x, bar_y, current_w, bar_h), border_radius=5)
    pygame.draw.rect(TELA, BRANCO, (bar_x, bar_y, bar_w, bar_h), 2, border_radius=5)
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


# Funções de Comunicação com Firebase (Assíncronas)
def _validar_codigo_sala(codigo):
    return bool(codigo and ROOM_CODE_RE.fullmatch(codigo))

def _sanitizar_nome(nome, fallback="Programador"):
    limpo = "".join(ch for ch in str(nome or "") if ch.isprintable()).strip()[:18]
    return limpo or fallback

def _http_sync(url, method, data):
    import urllib.request  # só no desktop
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=8) as resp:
        return resp.read().decode("utf-8")

msg_rede = ""
tarefa_entrar = None
tarefa_sync = None
_js_pronto = False
_req_id = 0

_JS_HELPER = """
window.__fb = window.__fb || {};
window.__fbreq = function(id, url, method, body) {
  var o = {method: method};
  if (body) { o.body = body; o.headers = {'Content-Type': 'application/json'}; }
  fetch(url, o).then(function(r){ return r.text(); })
    .then(function(t){ window.__fb[id] = {ok: true, text: t}; })
    .catch(function(e){ window.__fb[id] = {ok: false, text: String(e)}; });
};
"""

async def _firebase_http(url, method="GET", data=None, timeout=8.0):
    """Nunca fica esperando para sempre: no navegador dispara o fetch em JS e
    consulta o resultado a cada 100 ms (sem await em promise JS), com tempo limite."""
    global _js_pronto, _req_id
    base = FIREBASE_URL.rstrip("/") + "/"
    if not url.startswith(base):
        raise ValueError("URL fora do host Firebase configurado")
    if sys.platform == "emscripten":
        import platform
        window = platform.window
        if not _js_pronto:
            window.eval(_JS_HELPER)
            _js_pronto = True
        _req_id += 1
        rid = json.dumps(f"r{_req_id}")
        body = json.dumps(data) if data is not None else ""
        window.eval(f"window.__fbreq({rid}, {json.dumps(url)}, {json.dumps(method)}, {json.dumps(body)});")
        t0 = time.time()
        while time.time() - t0 < timeout:
            await asyncio.sleep(0.1)
            r = str(window.eval(f"(window.__fb[{rid}] ? (window.__fb[{rid}].ok + '|' + window.__fb[{rid}].text) : '')"))
            if r and r not in ("None", "undefined", "null"):
                window.eval(f"delete window.__fb[{rid}];")
                ok, _, text = r.partition("|")
                if ok != "true":
                    raise RuntimeError(text)
                return json.loads(text) if text and text != "null" else None
        raise TimeoutError("o Firebase não respondeu em %ds" % int(timeout))
    else:
        text = await asyncio.wait_for(asyncio.to_thread(_http_sync, url, method, data), timeout)
        return json.loads(text) if text and text != "null" else None

def _erro_firebase(resp):
    return isinstance(resp, dict) and "error" in resp and len(resp) == 1

def e_minha_vez():
    if not codigo_sala_atual:
        return True
    return meu_idx is not None and meu_idx == jogo.jogador_atual

def _extrair_jogadores_ativos(jogadores_dict, agora=None):
    """Jogador ativo = o 'ultimo_ping' dele mudou há menos de LOBBY_TIMEOUT_S segundos.
    NÃO compara relógios de aparelhos diferentes (PC x celular quase nunca batem):
    só mede, no meu relógio, quanto tempo faz que vi o valor mudar."""
    if not isinstance(jogadores_dict, dict):
        return []
    agora = time.time()
    ativos = []
    for pid, info in jogadores_dict.items():
        if not isinstance(info, dict):
            continue
        ping = info.get("ultimo_ping")
        visto = _ping_visto.get(pid)
        if visto is None or visto[0] != ping:
            visto = (ping, agora)
            _ping_visto[pid] = visto
        if pid == meu_player_id or (agora - visto[1]) <= LOBBY_TIMEOUT_S:
            ativos.append({
                "player_id": pid,
                "nome": _sanitizar_nome(info.get("nome"), f"Prog_{pid[-4:].upper()}"),
                "avatar": int(info.get("avatar", 1)) if str(info.get("avatar", "")).isdigit() else 1,
                "ordem": int(info.get("ordem", 0)),
                "conectado_em": float(info.get("conectado_em") or 0),
                "ultimo_ping": ping,
            })
    ativos.sort(key=lambda j: (j["ordem"], j["conectado_em"], j["player_id"]))
    return ativos

def _escolher_avatar_livre(ativos, preferido=None):
    usados = {j["avatar"] for j in ativos if j["player_id"] != meu_player_id}
    if preferido in (1, 2, 3, 4) and preferido not in usados:
        return preferido
    for av in (1, 2, 3, 4):
        if av not in usados:
            return av
    return 1

def _serializar_peoes():
    return [
        {
            "player_id": p.get("player_id"),
            "nome": p["nome"],
            "personagem_id": p.get("personagem_id"),
            "pos": p["pos"],
            "pos_anterior": p.get("pos_anterior", 0),
            "buff_ativo": bool(p.get("buff_ativo", False)),
            "ignorar_proxima_negativa": bool(p.get("ignorar_proxima_negativa", False)),
        }
        for p in jogo.peoes
    ]

def _limpar_estado_online_local():
    global codigo_sala_atual, papel_jogador, meu_idx, host_id_sala
    global lobby_jogadores, editando_nome_lobby, versao_partida_local
    global pilula_final_peao, vencedor_nome, msg_rede
    global animacao_em_andamento, peao_animando, passos_restantes, o_que_fazer_depois_anim
    global estado_anim_dado, timer_anim_dado, dado_resultado_sorteado
    codigo_sala_atual = ""
    papel_jogador = None
    meu_idx = None
    host_id_sala = ""
    lobby_jogadores = []
    editando_nome_lobby = False
    versao_partida_local = 0
    pilula_final_peao = None
    vencedor_nome = ""
    msg_rede = ""
    animacao_em_andamento = False
    peao_animando = None
    passos_restantes = 0
    o_que_fazer_depois_anim = None
    estado_anim_dado = "nenhum"
    timer_anim_dado = 0
    dado_resultado_sorteado = 0

async def firebase_criar_sala(codigo):
    global codigo_sala_atual, papel_jogador, host_id_sala, meu_avatar_online
    global lobby_jogadores, versao_partida_local, ultimo_ping_enviado, msg_rede, max_jogadores_sala
    if not _validar_codigo_sala(codigo):
        msg_rede = "Código de sala inválido."
        return False
    agora = int(time.time())
    codigo_sala_atual = codigo
    papel_jogador = "host"
    host_id_sala = meu_player_id
    meu_avatar_online = 1
    max_jogadores_sala = 4
    versao_partida_local = 0
    ultimo_ping_enviado = float(agora)
    meu_no = {
        "nome": _sanitizar_nome(meu_nome_online),
        "avatar": meu_avatar_online,
        "ordem": 0,
        "conectado_em": agora,
        "ultimo_ping": agora,
    }
    lobby_jogadores = [{"player_id": meu_player_id, **meu_no}]
    msg_rede = "Criando sala online..."
    dados = {
        "criado_em": agora,
        "host_id": meu_player_id,
        "max_jogadores": max_jogadores_sala,
        "estado_jogo": "lobby",
        "versao": 0,
        "jogadores": {meu_player_id: {**meu_no, "conectado_em": TS, "ultimo_ping": TS}},
    }
    try:
        base_url = FIREBASE_URL.rstrip("/")
        resp = await _firebase_http(f"{base_url}/salas/{codigo}.json", method="PUT", data=dados)
        if _erro_firebase(resp):
            msg_rede = f"Firebase recusou: {resp['error']} (veja as regras do banco)"
            return False
        msg_rede = ""
        return True
    except Exception as e:
        msg_rede = f"Falha ao criar sala online: {e}"
        print(msg_rede)
        return False

async def firebase_entrar_sala(codigo):
    global codigo_sala_atual, papel_jogador, host_id_sala, meu_avatar_online
    global lobby_jogadores, versao_partida_local, ultimo_ping_enviado, msg_rede, max_jogadores_sala
    codigo = codigo.strip().upper()
    if not _validar_codigo_sala(codigo):
        msg_rede = "Código inválido (use 4 a 6 letras/números)."
        return False
    msg_rede = "Conectando..."
    try:
        base_url = FIREBASE_URL.rstrip("/")
        dados = await _firebase_http(f"{base_url}/salas/{codigo}.json", method="GET")
        if _erro_firebase(dados):
            msg_rede = f"Firebase recusou: {dados['error']} (veja as regras do banco)"
            return False
        if not isinstance(dados, dict) or "estado_jogo" not in dados:
            msg_rede = "Sala não encontrada."
            return False
        if dados.get("estado_jogo") != "lobby":
            msg_rede = "Esta partida já começou!"
            return False
        agora = int(time.time())
        ativos = _extrair_jogadores_ativos(dados.get("jogadores"), agora)
        max_j = int(dados.get("max_jogadores", 4))
        ja_na_sala = any(j["player_id"] == meu_player_id for j in ativos)
        if not ja_na_sala and len(ativos) >= max_j:
            msg_rede = f"Sala cheia ({max_j}/{max_j} jogadores)."
            return False
        avatar = _escolher_avatar_livre(ativos, meu_avatar_online)
        ordem = max((j["ordem"] for j in ativos), default=-1) + 1
        meu_no = {
            "nome": _sanitizar_nome(meu_nome_online),
            "avatar": avatar,
            "ordem": ordem,
            "conectado_em": agora,
            "ultimo_ping": agora,
        }
        resp = await _firebase_http(f"{base_url}/salas/{codigo}/jogadores/{meu_player_id}.json", method="PUT", data={**meu_no, "conectado_em": TS, "ultimo_ping": TS})
        if _erro_firebase(resp):
            msg_rede = f"Firebase recusou: {resp['error']}"
            return False
        codigo_sala_atual = codigo
        host_id_sala = dados.get("host_id", "")
        papel_jogador = "host" if host_id_sala == meu_player_id else "cliente"
        meu_avatar_online = avatar
        max_jogadores_sala = max_j
        versao_partida_local = int(dados.get("versao", 0))
        ultimo_ping_enviado = float(agora)
        ativos = [j for j in ativos if j["player_id"] != meu_player_id]
        ativos.append({"player_id": meu_player_id, **meu_no})
        ativos.sort(key=lambda j: (j["ordem"], j["conectado_em"], j["player_id"]))
        lobby_jogadores = ativos
        msg_rede = ""
        return True
    except Exception as e:
        msg_rede = f"Erro de conexão: {e}"
        print(msg_rede)
        return False

async def firebase_atualizar_perfil_lobby():
    global ultimo_ping_enviado, msg_rede
    if not _validar_codigo_sala(codigo_sala_atual):
        return
    agora = int(time.time())
    ultimo_ping_enviado = float(agora)
    payload = {
        "nome": _sanitizar_nome(meu_nome_online),
        "avatar": meu_avatar_online,
        "ultimo_ping": TS,
    }
    try:
        base_url = FIREBASE_URL.rstrip("/")
        await _firebase_http(
            f"{base_url}/salas/{codigo_sala_atual}/jogadores/{meu_player_id}.json",
            method="PATCH",
            data=payload,
        )
        for j in lobby_jogadores:
            if j["player_id"] == meu_player_id:
                j["nome"] = payload["nome"]
                j["avatar"] = payload["avatar"]
                j["ultimo_ping"] = agora
        msg_rede = ""
    except Exception as e:
        msg_rede = f"Erro ao atualizar perfil: {e}"

def _entrar_em_partida_da_sala(dados):
    global num_jogadores, meu_idx, versao_partida_local, estado
    global cutscene_frame_atual, cutscene_som_iniciado, cutscene_duracao_ms
    partida = dados.get("partida") if isinstance(dados, dict) else None
    if not isinstance(partida, dict) or not partida.get("peoes"):
        return False
    peoes_remotos = partida["peoes"]
    num_jogadores = len(peoes_remotos)
    jogo.resetar_partida()
    jogo.criar_jogadores_online(peoes_remotos)
    jogo.jogador_atual = int(partida.get("turno", 0)) % max(1, len(jogo.peoes))
    meu_idx = next((i for i, p in enumerate(jogo.peoes) if p.get("player_id") == meu_player_id), None)
    versao_partida_local = int(dados.get("versao", 1))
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

async def firebase_iniciar_partida_lobby():
    global versao_partida_local, msg_rede
    if not _validar_codigo_sala(codigo_sala_atual) or papel_jogador != "host":
        return False
    if len(lobby_jogadores) < 2:
        msg_rede = "É preciso pelo menos 2 jogadores no lobby para iniciar!"
        return False
    msg_rede = "Iniciando partida..."
    usados = set()
    lista_inicial = []
    for j in lobby_jogadores[:max_jogadores_sala]:
        av = j.get("avatar", 1)
        if av not in (1, 2, 3, 4) or av in usados:
            av = next((a for a in (1, 2, 3, 4) if a not in usados), 1)
        usados.add(av)
        lista_inicial.append({
            "player_id": j["player_id"],
            "nome": j["nome"],
            "personagem_id": av,
            "pos": 0,
            "pos_anterior": 0,
            "buff_ativo": False,
            "ignorar_proxima_negativa": False,
        })
    nova_versao = max(1, versao_partida_local + 1)
    payload = {
        "estado_jogo": "jogando",
        "versao": nova_versao,
        "num_jogadores": len(lista_inicial),
        "partida": {
            "turno": 0,
            "peoes": lista_inicial,
            "evento": None,
            "pilula": {"ativa": False, "jogador_idx": None, "opcoes": {}, "resultado": None},
            "vencedor_idx": None,
        },
    }
    try:
        base_url = FIREBASE_URL.rstrip("/")
        resp = await _firebase_http(f"{base_url}/salas/{codigo_sala_atual}.json", method="PATCH", data=payload)
        if _erro_firebase(resp):
            msg_rede = f"Erro ao iniciar: {resp['error']}"
            return False
        msg_rede = ""
        _entrar_em_partida_da_sala(payload)
        return True
    except Exception as e:
        msg_rede = f"Erro ao iniciar partida: {e}"
        return False

async def firebase_sync_lobby():
    global lobby_jogadores, host_id_sala, papel_jogador, ultimo_ping_enviado, msg_rede
    if not _validar_codigo_sala(codigo_sala_atual):
        return
    try:
        base_url = FIREBASE_URL.rstrip("/")
        agora = time.time()
        if agora - ultimo_ping_enviado >= 4.0:
            ultimo_ping_enviado = agora
            await _firebase_http(
                f"{base_url}/salas/{codigo_sala_atual}/jogadores/{meu_player_id}.json",
                method="PATCH",
                data={"ultimo_ping": TS},
            )
        dados = await _firebase_http(f"{base_url}/salas/{codigo_sala_atual}.json", method="GET")
        if not isinstance(dados, dict):
            return
        ativos = _extrair_jogadores_ativos(dados.get("jogadores"), agora)
        lobby_jogadores = ativos
        host_remoto = dados.get("host_id", "")
        if ativos and not any(j["player_id"] == host_remoto for j in ativos):
            novo_host = ativos[0]["player_id"]
            host_remoto = novo_host
            if novo_host == meu_player_id:
                await _firebase_http(f"{base_url}/salas/{codigo_sala_atual}.json", method="PATCH", data={"host_id": meu_player_id})
        host_id_sala = host_remoto
        papel_jogador = "host" if host_id_sala == meu_player_id else "cliente"
        msg_rede = ""
        if dados.get("estado_jogo") == "jogando" and estado == "lobby":
            _entrar_em_partida_da_sala(dados)
    except Exception as e:
        msg_rede = f"Sem conexão com o lobby: {e}"

async def firebase_sair_sala():
    codigo = codigo_sala_atual
    era_host = (papel_jogador == "host")
    restantes = [j for j in lobby_jogadores if j["player_id"] != meu_player_id]
    _limpar_estado_online_local()
    if not _validar_codigo_sala(codigo):
        return
    try:
        base_url = FIREBASE_URL.rstrip("/")
        await _firebase_http(f"{base_url}/salas/{codigo}/jogadores/{meu_player_id}.json", method="DELETE")
        if era_host and restantes:
            await _firebase_http(f"{base_url}/salas/{codigo}.json", method="PATCH", data={"host_id": restantes[0]["player_id"]})
    except Exception:
        pass

def firebase_publicar_estado_partida(estado_jogo_override="jogando", evento=None, pilula=None, vencedor_idx=None):
    global versao_partida_local, tarefa_sync
    if not _validar_codigo_sala(codigo_sala_atual):
        return
    versao_partida_local += 1
    payload = {
        "estado_jogo": estado_jogo_override,
        "versao": versao_partida_local,
        "num_jogadores": len(jogo.peoes),
        "partida": {
            "turno": jogo.jogador_atual,
            "peoes": _serializar_peoes(),
            "evento": evento,
            "pilula": pilula or {"ativa": False, "jogador_idx": None, "opcoes": {}, "resultado": None},
            "vencedor_idx": vencedor_idx,
        },
    }
    async def _enviar():
        global msg_rede
        try:
            base_url = FIREBASE_URL.rstrip("/")
            await _firebase_http(f"{base_url}/salas/{codigo_sala_atual}.json", method="PATCH", data=payload)
            msg_rede = ""
        except Exception as e:
            msg_rede = f"Erro ao sincronizar jogada: {e}"
    tarefa_sync = asyncio.create_task(_enviar())

async def firebase_voltar_ao_lobby_online():
    global versao_partida_local, estado, msg_rede
    if not _validar_codigo_sala(codigo_sala_atual) or papel_jogador != "host":
        return
    versao_partida_local += 1
    payload = {"estado_jogo": "lobby", "versao": versao_partida_local, "partida": None}
    try:
        base_url = FIREBASE_URL.rstrip("/")
        await _firebase_http(f"{base_url}/salas/{codigo_sala_atual}.json", method="PATCH", data=payload)
        jogo.resetar_partida()
        estado = "lobby"
        msg_rede = ""
    except Exception as e:
        msg_rede = f"Erro ao retornar ao lobby: {e}"

def _aplicar_snapshot_partida(dados):
    global versao_partida_local, estado, pilula_final_peao, vencedor_nome, fim_pagina, msg_rede, meu_idx
    estado_remoto = dados.get("estado_jogo")
    versao_remota = int(dados.get("versao", 0))
    if versao_remota <= versao_partida_local:
        return
    if estado_remoto == "lobby":
        versao_partida_local = versao_remota
        jogo.resetar_partida()
        estado = "lobby"
        return
    partida = dados.get("partida")
    if not isinstance(partida, dict):
        return
    versao_partida_local = versao_remota
    peoes_remotos = partida.get("peoes") or []
    if len(peoes_remotos) != len(jogo.peoes) and peoes_remotos:
        jogo.criar_jogadores_online(peoes_remotos)
        meu_idx = next((i for i, p in enumerate(jogo.peoes) if p.get("player_id") == meu_player_id), meu_idx)
    else:
        for i, p_dados in enumerate(peoes_remotos):
            if i < len(jogo.peoes) and isinstance(p_dados, dict):
                jogo.peoes[i]["pos"] = max(0, min(jogo.NUM_CASAS - 1, int(p_dados.get("pos", 0))))
                jogo.peoes[i]["pos_anterior"] = int(p_dados.get("pos_anterior", 0))
                jogo.peoes[i]["nome"] = str(p_dados.get("nome", jogo.peoes[i]["nome"]))[:18]
                jogo.peoes[i]["personagem_id"] = p_dados.get("personagem_id")
                jogo.peoes[i]["buff_ativo"] = bool(p_dados.get("buff_ativo", False))
                jogo.peoes[i]["ignorar_proxima_negativa"] = bool(p_dados.get("ignorar_proxima_negativa", False))
    if jogo.peoes:
        jogo.jogador_atual = int(partida.get("turno", 0)) % len(jogo.peoes)

    evento = partida.get("evento")
    if isinstance(evento, dict) and evento.get("aguardando_carta"):
        jogo.mensagem_carta = evento.get("mensagem_carta")
        jogo.personagem_carta = evento.get("personagem_carta")
        jogo.aguardando_carta = True
    else:
        jogo.mensagem_carta = None
        jogo.personagem_carta = None
        jogo.aguardando_carta = False

    pilula = partida.get("pilula") or {}
    vencedor_idx = partida.get("vencedor_idx")
    if estado_remoto == "fim" or vencedor_idx is not None:
        if isinstance(vencedor_idx, int) and 0 <= vencedor_idx < len(jogo.peoes):
            vencedor_nome = jogo.peoes[vencedor_idx]["nome"]
        estado = "fim"
        fim_pagina = 0
    elif pilula.get("ativa"):
        p_idx = pilula.get("jogador_idx")
        if isinstance(p_idx, int) and 0 <= p_idx < len(jogo.peoes):
            pilula_final_peao = jogo.peoes[p_idx]
        if isinstance(pilula.get("opcoes"), dict):
            jogo.pilula_final_destino = {int(k): v for k, v in pilula["opcoes"].items()}
        estado = "pilula_final"
    else:
        if pilula.get("resultado") == "falha":
            p_idx = pilula.get("jogador_idx")
            nome_falha = jogo.peoes[p_idx]["nome"] if isinstance(p_idx, int) and 0 <= p_idx < len(jogo.peoes) else "Um jogador"
            if p_idx != meu_idx:
                msg_rede = f"{nome_falha} escolheu a pílula errada e voltou ao Início!"
                if falha_sound:
                    try: falha_sound.play()
                    except Exception: pass
        if estado in ("pilula_final", "pilula_falha"):
            estado = "jogo"

async def firebase_sync_partida():
    global msg_rede
    if not _validar_codigo_sala(codigo_sala_atual):
        return
    # Não sobrescreve estado local enquanto o jogador da vez está animando sua própria jogada
    if e_minha_vez() and (animacao_em_andamento or estado_anim_dado != "nenhum"):
        return
    try:
        base_url = FIREBASE_URL.rstrip("/")
        dados = await _firebase_http(f"{base_url}/salas/{codigo_sala_atual}.json", method="GET")
        if isinstance(dados, dict):
            _aplicar_snapshot_partida(dados)
        if msg_rede.startswith("Sem conexão"):
            msg_rede = ""
    except Exception as e:
        msg_rede = f"Sem conexão com a sala: {e}"

def copiar_codigo_sala(codigo):
    global aviso_copia_ate
    if sys.platform == "emscripten":
        try:
            import platform
            platform.window.eval(f"navigator.clipboard && navigator.clipboard.writeText({json.dumps(codigo)});")
        except Exception:
            pass
    else:
        try:
            pygame.scrap.init()
            pygame.scrap.put(pygame.SCRAP_TEXT, codigo.encode("utf-8"))
        except Exception:
            pass
    aviso_copia_ate = pygame.time.get_ticks() + 2000


# Telas de Desenho
rects_botoes_menu = {}
rects_botoes_salas = {}
rects_botoes_entrar = {}
rects_botoes_lobby = {}
rects_botoes_opcoes = {}
rects_botoes_qtd = {}
rects_botoes_nome = {}
rects_botoes_selecao = {}
rects_botoes_pilula = {}
rects_botoes_pausa = {}
rects_botoes_prologo = {}
rects_botoes_regras = {}
rects_botoes_fim = {}

def desenhar_splash_screen(splash_frames, splash_frame_atual, splash_anim_concluida):
    TELA.fill(PRETO_MATRIX)
    if splash_frames and splash_frame_atual < len(splash_frames): 
        frame_atual_img = splash_frames[splash_frame_atual]
        TELA.blit(frame_atual_img, (0, 0))
    # Trocado elif por if para desenhar o texto por cima da imagem quando concluir ou se não houver frames
    if not splash_frames or splash_anim_concluida:
        desenhar_texto(TELA, "Jogo da Vida - A Matrix", LARGURA//2, ALTURA * 0.3, BRANCO, True, fonte_titulo)
        desenhar_texto(TELA, "APERTE QUALQUER TECLA PARA COMEÇAR", LARGURA//2, ALTURA - 100, BRANCO, True, fonte_botao)

def desenhar_menu(rain_effect):
    global rects_botoes_menu
    rects_botoes_menu = {} 
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_texto(TELA, "Jogo da Vida - A Matrix", LARGURA//2, ALTURA * 0.15, VERDE_MATRIX, True, fonte_titulo)
    btn_w, btn_h = 440, 60
    btn_x = LARGURA // 2 - btn_w // 2
    y_start = ALTURA * 0.35
    desenhar_botao(TELA, "Modo Local (Pass-and-Play)", btn_x, y_start, btn_w, btn_h, (10,40,10), (20,80,20), fonte_botao)
    rects_botoes_menu["local"] = pygame.Rect(btn_x, y_start, btn_w, btn_h)
    desenhar_botao(TELA, "Salas Online (Multiplayer)", btn_x, y_start + btn_h + 15, btn_w, btn_h, (10,20,50), (20,40,100), fonte_botao)
    rects_botoes_menu["online"] = pygame.Rect(btn_x, y_start + btn_h + 15, btn_w, btn_h)
    desenhar_botao(TELA, "Opções", btn_x, y_start + 2 * (btn_h + 15), btn_w, btn_h, (10,10,40), (20,20,80), fonte_botao)
    rects_botoes_menu["opcoes"] = pygame.Rect(btn_x, y_start + 2 * (btn_h + 15), btn_w, btn_h)
    desenhar_botao(TELA, "Sair", btn_x, y_start + 3 * (btn_h + 15), btn_w, btn_h, (40,10,10), (80,20,20), fonte_botao)
    rects_botoes_menu["sair"] = pygame.Rect(btn_x, y_start + 3 * (btn_h + 15), btn_w, btn_h)

def desenhar_salas_menu(rain_effect):
    global rects_botoes_salas
    rects_botoes_salas = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_texto(TELA, "Salas Online - Multiplayer", LARGURA//2, ALTURA * 0.2, VERDE_MATRIX, True, fonte_titulo)
    btn_w, btn_h = 350, 60
    btn_x = LARGURA // 2 - btn_w // 2
    y_start = ALTURA * 0.4
    desenhar_botao(TELA, "Criar Sala", btn_x, y_start, btn_w, btn_h, (10,40,10), (20,80,20), fonte_botao)
    rects_botoes_salas["criar"] = pygame.Rect(btn_x, y_start, btn_w, btn_h)
    desenhar_botao(TELA, "Entrar em Sala", btn_x, y_start + btn_h + 20, btn_w, btn_h, (10,30,60), (20,60,120), fonte_botao)
    rects_botoes_salas["entrar"] = pygame.Rect(btn_x, y_start + btn_h + 20, btn_w, btn_h)
    desenhar_botao(TELA, "Voltar", btn_x, y_start + 2 * (btn_h + 20), btn_w, btn_h, (40,10,10), (80,20,20), fonte_botao)
    rects_botoes_salas["voltar"] = pygame.Rect(btn_x, y_start + 2 * (btn_h + 20), btn_w, btn_h)

def desenhar_entrar_sala(rain_effect):
    global rects_botoes_entrar, input_codigo_sala
    rects_botoes_entrar = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_texto(TELA, "Digite o Código da Sala", LARGURA//2, ALTURA * 0.2, VERDE_MATRIX, True, fonte_titulo)
    
    campo_w, campo_h = 350, 60
    campo_x = LARGURA // 2 - campo_w // 2
    campo_y = ALTURA * 0.4
    pygame.draw.rect(TELA, (5,25,5), (campo_x, campo_y, campo_w, campo_h), border_radius=8)
    pygame.draw.rect(TELA, VERDE_MATRIX, (campo_x, campo_y, campo_w, campo_h), 2, border_radius=8)
    rects_botoes_entrar["campo"] = pygame.Rect(campo_x, campo_y, campo_w, campo_h)
    desenhar_texto(TELA, input_codigo_sala + "_", campo_x + 20, campo_y + campo_h//2 - 12, VERDE_MATRIX, False, fonte_mono)

    btn_w, btn_h = 280, 60
    btn_y = campo_y + campo_h + 30
    desenhar_botao(TELA, "Conectar à Sala", LARGURA//2 - btn_w//2, btn_y, btn_w, btn_h, (10,40,10), (20,80,20), fonte_botao)
    rects_botoes_entrar["conectar"] = pygame.Rect(LARGURA//2 - btn_w//2, btn_y, btn_w, btn_h)
    desenhar_botao(TELA, "Voltar", LARGURA//2 - btn_w//2, btn_y + btn_h + 15, btn_w, btn_h, (40,10,10), (80,20,20), fonte_botao)
    rects_botoes_entrar["voltar"] = pygame.Rect(LARGURA//2 - btn_w//2, btn_y + btn_h + 15, btn_w, btn_h)

def desenhar_lobby(rain_effect, cursor_on):
    global rects_botoes_lobby
    rects_botoes_lobby = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)

    # Cabeçalho + Código da sala
    desenhar_texto(TELA, "LOBBY DA MATRIX", LARGURA // 2, 42, VERDE_MATRIX, True, fonte_titulo)

    box_cod = pygame.Rect(LARGURA // 2 - 220, 82, 290, 50)
    pygame.draw.rect(TELA, (8, 30, 8), box_cod, border_radius=8)
    pygame.draw.rect(TELA, AMARELO, box_cod, 2, border_radius=8)
    desenhar_texto(TELA, f"CÓDIGO: {codigo_sala_atual}", box_cod.centerx, box_cod.centery, AMARELO, True, fonte_botao)

    btn_copiar = pygame.Rect(box_cod.right + 12, 82, 145, 50)
    txt_copiar = "Copiado!" if pygame.time.get_ticks() < aviso_copia_ate else "Copiar"
    desenhar_botao(TELA, txt_copiar, btn_copiar.x, btn_copiar.y, btn_copiar.w, btn_copiar.h, (15, 45, 70), (25, 80, 130), fonte)
    rects_botoes_lobby["copiar"] = btn_copiar

    # 4 slots de jogadores (estilo Among Us)
    card_w, card_h, gap = 255, 195, 24
    total_w = 4 * card_w + 3 * gap
    start_x = (LARGURA - total_w) // 2
    cards_y = 155

    for idx in range(max_jogadores_sala):
        cx = start_x + idx * (card_w + gap)
        rect_card = pygame.Rect(cx, cards_y, card_w, card_h)
        if idx < len(lobby_jogadores):
            jog = lobby_jogadores[idx]
            eh_eu = (jog["player_id"] == meu_player_id)
            eh_host = (jog["player_id"] == host_id_sala)
            cor_borda = AMARELO if eh_host else (VERDE_MATRIX if eh_eu else (0, 140, 60))
            pygame.draw.rect(TELA, (8, 28, 12), rect_card, border_radius=10)
            pygame.draw.rect(TELA, cor_borda, rect_card, 3, border_radius=10)

            av_id = jog.get("avatar", 1)
            if av_id in selecao_sprites:
                av_img = pygame.transform.scale(selecao_sprites[av_id], (96, 96))
                TELA.blit(av_img, av_img.get_rect(center=(rect_card.centerx, rect_card.top + 68)))

            desenhar_texto(TELA, jog["nome"][:16], rect_card.centerx, rect_card.top + 135, BRANCO, True, fonte)
            tags = []
            if eh_host: tags.append("HOST")
            if eh_eu: tags.append("VOCÊ")
            tag_txt = " | ".join(tags) if tags else "CONECTADO"
            tag_cor = AMARELO if eh_host else VERDE_MATRIX
            desenhar_texto(TELA, f"[{tag_txt}]", rect_card.centerx, rect_card.top + 168, tag_cor, True, fonte_mono)
        else:
            pygame.draw.rect(TELA, (12, 16, 12), rect_card, border_radius=10)
            pygame.draw.rect(TELA, (45, 70, 45), rect_card, 2, border_radius=10)
            desenhar_texto(TELA, f"Vaga {idx + 1}", rect_card.centerx, rect_card.top + 72, CINZA, True, fonte_botao)
            desenhar_texto(TELA, "Aguardando jogador...", rect_card.centerx, rect_card.top + 115, (100, 120, 100), True, fonte_mono)

    # Painel de personalização individual (seu nome + seu avatar)
    painel_y = 375
    painel = pygame.Rect(start_x, painel_y, total_w, 130)
    pygame.draw.rect(TELA, (6, 20, 8), painel, border_radius=10)
    pygame.draw.rect(TELA, (0, 110, 40), painel, 2, border_radius=10)

    desenhar_texto(TELA, "Seu Nome (clique para editar):", painel.left + 25, painel.top + 18, VERDE_MATRIX, False, fonte_mono)
    rect_nome = pygame.Rect(painel.left + 25, painel.top + 50, 360, 52)
    pygame.draw.rect(TELA, (5, 30, 5), rect_nome, border_radius=8)
    pygame.draw.rect(TELA, AMARELO if editando_nome_lobby else VERDE_MATRIX, rect_nome, 2, border_radius=8)
    txt_nome = meu_nome_online + ("_" if editando_nome_lobby and cursor_on else "")
    desenhar_texto(TELA, txt_nome, rect_nome.left + 14, rect_nome.centery - 12, BRANCO, False, fonte_mono)
    rects_botoes_lobby["nome"] = rect_nome

    desenhar_texto(TELA, "Escolha seu Avatar:", painel.left + 440, painel.top + 18, VERDE_MATRIX, False, fonte_mono)
    avatares_outros = {j["avatar"] for j in lobby_jogadores if j["player_id"] != meu_player_id}
    for av_id in range(1, 5):
        ax = painel.left + 440 + (av_id - 1) * 95
        ay = painel.top + 44
        rect_av = pygame.Rect(ax, ay, 72, 72)
        rects_botoes_lobby[f"avatar_{av_id}"] = rect_av
        pygame.draw.rect(TELA, (10, 26, 10), rect_av, border_radius=8)
        if av_id in selecao_sprites:
            mini = pygame.transform.scale(selecao_sprites[av_id], (62, 62))
            TELA.blit(mini, mini.get_rect(center=rect_av.center))
        if av_id in avatares_outros:
            ov = pygame.Surface(rect_av.size, pygame.SRCALPHA)
            ov.fill((30, 30, 30, 185))
            TELA.blit(ov, rect_av)
            desenhar_texto(TELA, "Uso", rect_av.centerx, rect_av.centery, CINZA, True, fonte_peao_nome)
        elif av_id == meu_avatar_online:
            pygame.draw.rect(TELA, VERDE_MATRIX, rect_av, 3, border_radius=8)
        else:
            pygame.draw.rect(TELA, (0, 80, 30), rect_av, 2, border_radius=8)

    # Rodapé: status + Iniciar (só Host com >= 2 jogadores) + Sair
    qtd_atual = len(lobby_jogadores)
    cor_qtd = VERDE_MATRIX if qtd_atual >= 2 else AMARELO
    desenhar_texto(
        TELA,
        f"Jogadores conectados: {qtd_atual}/{max_jogadores_sala}  (mínimo 2 para iniciar)",
        LARGURA // 2, 540, cor_qtd, True, fonte,
    )

    btn_y = 575
    btn_sair = pygame.Rect(start_x, btn_y, 240, 60)
    desenhar_botao(TELA, "Sair da Sala", btn_sair.x, btn_sair.y, btn_sair.w, btn_sair.h, (55, 12, 12), (105, 22, 22), fonte_botao)
    rects_botoes_lobby["sair"] = btn_sair

    if papel_jogador == "host":
        btn_iniciar = pygame.Rect(painel.right - 390, btn_y, 390, 60)
        if qtd_atual >= 2:
            desenhar_botao(TELA, "INICIAR PARTIDA", btn_iniciar.x, btn_iniciar.y, btn_iniciar.w, btn_iniciar.h, (10, 75, 20), (20, 130, 35), fonte_botao)
            rects_botoes_lobby["iniciar"] = btn_iniciar
        else:
            pygame.draw.rect(TELA, (35, 35, 35), btn_iniciar, border_radius=8)
            pygame.draw.rect(TELA, (90, 90, 90), btn_iniciar, 2, border_radius=8)
            desenhar_texto(TELA, "Aguardando 2º jogador...", btn_iniciar.centerx, btn_iniciar.centery, CINZA, True, fonte_botao)
    else:
        banner = pygame.Rect(painel.right - 450, btn_y, 450, 60)
        pygame.draw.rect(TELA, (10, 25, 40), banner, border_radius=8)
        pygame.draw.rect(TELA, (40, 120, 200), banner, 2, border_radius=8)
        desenhar_texto(TELA, "Aguardando o Host iniciar...", banner.centerx, banner.centery, BRANCO, True, fonte_botao)

def desenhar_opcoes(rain_effect, VOLUME_GERAL, VOLUME_MUSICA, VOLUME_EFEITOS, estado_anterior_opcoes):
    global rects_botoes_opcoes
    rects_botoes_opcoes = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_texto(TELA, "Opções", LARGURA//2, ALTURA * 0.1, VERDE_MATRIX, True, fonte_titulo)
    btn_vol_size = 45 
    y_start = ALTURA * 0.22
    desenhar_texto(TELA, "Volume Geral", LARGURA//2, y_start, BRANCO, True, fonte_botao)
    desenhar_botao(TELA, "-", LARGURA//2 - 100, y_start + 35, btn_vol_size, btn_vol_size, (40,40,40), (80,80,80), fonte_botao)
    rects_botoes_opcoes["geral-"] = pygame.Rect(LARGURA//2 - 100, y_start + 35, btn_vol_size, btn_vol_size)
    desenhar_texto(TELA, f"{int(VOLUME_GERAL*100)}%", LARGURA//2, y_start + 55, BRANCO, True, fonte_botao)
    desenhar_botao(TELA, "+", LARGURA//2 + 60, y_start + 35, btn_vol_size, btn_vol_size, (40,40,40), (80,80,80), fonte_botao)
    rects_botoes_opcoes["geral+"] = pygame.Rect(LARGURA//2 + 60, y_start + 35, btn_vol_size, btn_vol_size)
    
    y_start += 100 
    desenhar_texto(TELA, "Música", LARGURA//2, y_start, BRANCO, True, fonte_botao)
    desenhar_botao(TELA, "-", LARGURA//2 - 100, y_start + 35, btn_vol_size, btn_vol_size, (40,40,40), (80,80,80), fonte_botao)
    rects_botoes_opcoes["musica-"] = pygame.Rect(LARGURA//2 - 100, y_start + 35, btn_vol_size, btn_vol_size)
    desenhar_texto(TELA, f"{int(VOLUME_MUSICA*100)}%", LARGURA//2, y_start + 55, BRANCO, True, fonte_botao)
    desenhar_botao(TELA, "+", LARGURA//2 + 60, y_start + 35, btn_vol_size, btn_vol_size, (40,40,40), (80,80,80), fonte_botao)
    rects_botoes_opcoes["musica+"] = pygame.Rect(LARGURA//2 + 60, y_start + 35, btn_vol_size, btn_vol_size)
    
    y_start += 100 
    desenhar_texto(TELA, "Efeitos Sonoros", LARGURA//2, y_start, BRANCO, True, fonte_botao)
    desenhar_botao(TELA, "-", LARGURA//2 - 100, y_start + 35, btn_vol_size, btn_vol_size, (40,40,40), (80,80,80), fonte_botao)
    rects_botoes_opcoes["efeitos-"] = pygame.Rect(LARGURA//2 - 100, y_start + 35, btn_vol_size, btn_vol_size)
    desenhar_texto(TELA, f"{int(VOLUME_EFEITOS*100)}%", LARGURA//2, y_start + 55, BRANCO, True, fonte_botao)
    desenhar_botao(TELA, "+", LARGURA//2 + 60, y_start + 35, btn_vol_size, btn_vol_size, (40,40,40), (80,80,80), fonte_botao)
    rects_botoes_opcoes["efeitos+"] = pygame.Rect(LARGURA//2 + 60, y_start + 35, btn_vol_size, btn_vol_size)
    
    btn_voltar_w, btn_voltar_h = 350, 55 
    texto_voltar = "Voltar à Pausa" if estado_anterior_opcoes == "pausa" else "Voltar ao Menu"
    desenhar_botao(TELA, texto_voltar, LARGURA//2 - btn_voltar_w//2, ALTURA - 75, btn_voltar_w, btn_voltar_h, (40,10,10), (80,20,20), fonte_botao)
    rects_botoes_opcoes["voltar"] = pygame.Rect(LARGURA//2 - btn_voltar_w//2, ALTURA - 75, btn_voltar_w, btn_voltar_h)

def desenhar_qtd_jogadores(rain_effect):
    global rects_botoes_qtd
    rects_botoes_qtd = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_texto(TELA, "Quantidade de Programadores", LARGURA//2, ALTURA * 0.15, VERDE_MATRIX, True, fonte_titulo)
    btn_size = 90
    spacing = 20
    total_width = 3 * btn_size + 2 * spacing
    start_x = LARGURA//2 - total_width // 2
    y_pos = ALTURA * 0.4
    for i in range(2, 5):
        x_pos = start_x + (i - 2) * (btn_size + spacing)
        desenhar_botao(TELA, str(i), x_pos, y_pos, btn_size, btn_size, (10,40,10), (20,80,20), fonte_botao)
        rects_botoes_qtd[i] = pygame.Rect(x_pos, y_pos, btn_size, btn_size)

def desenhar_nome(rain_effect, num_jogadores, nomes, foco_jogador, cursor_on):
    global rects_botoes_nome
    rects_botoes_nome = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    desenhar_texto(TELA, "Identifiquem-se, Programadores", LARGURA//2, ALTURA * 0.15, VERDE_MATRIX, True, fonte_titulo)
    teclas_legenda = ["A", "G", "J", "L"]
    campo_w, campo_h = LARGURA * 0.4, 55 
    campos_y = ALTURA * 0.28
    for i in range(num_jogadores):
        x = LARGURA//2 - campo_w//2
        y = campos_y + i*(campo_h + 12)
        pygame.draw.rect(TELA, (5,25,5), (x, y, campo_w, campo_h), border_radius=8)
        pygame.draw.rect(TELA, VERDE_MATRIX, (x, y, campo_w, campo_h), 2, border_radius=8)
        texto = nomes[i] + ("_" if cursor_on and foco_jogador == i else "")
        rects_botoes_nome[f"campo{i}"] = pygame.Rect(x, y, campo_w, campo_h)
        desenhar_texto(TELA, f"Programador {i+1} ({teclas_legenda[i]}): {texto}", x+12, y + campo_h//2 - 12, VERDE_MATRIX, False, fonte_mono)
    btn_w, btn_h = 280, 60
    btn_y = campos_y + num_jogadores*(campo_h + 12) + 20
    desenhar_botao(TELA, "Confirmar Nomes", LARGURA//2 - btn_w//2, btn_y, btn_w, btn_h, (10,40,10), (20,80,20), fonte_botao)
    rects_botoes_nome["confirmar"] = pygame.Rect(LARGURA//2 - btn_w//2, btn_y, btn_w, btn_h)

def desenhar_selecao_personagem(rain_effect, jogador_selecionando, personagens_escolhidos):
    global rects_botoes_selecao
    rects_botoes_selecao = {}
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    nome_jogador = jogo.peoes[jogador_selecionando]['nome']
    desenhar_texto(TELA, f"{nome_jogador}, escolha seu avatar:", LARGURA//2, ALTURA * 0.15, VERDE_MATRIX, True, fonte_titulo)
    num_chars = len(selecao_sprites)
    sprite_w, sprite_h = 120, 120
    spacing = 20
    total_w = num_chars * sprite_w + (num_chars - 1) * spacing
    start_x = LARGURA//2 - total_w//2
    y_pos = ALTURA//2 - sprite_h//2
    for i in range(1, num_chars + 1):
        x = start_x + (i - 1) * (sprite_w + spacing)
        sprite = selecao_sprites[i]
        rect = sprite.get_rect(topleft=(x, y_pos))
        rects_botoes_selecao[i] = rect
        mouse_pos = pygame.mouse.get_pos()
        if i in personagens_escolhidos:
            surf = pygame.Surface(rect.size, pygame.SRCALPHA); surf.fill((50, 50, 50, 180)); TELA.blit(sprite, rect); TELA.blit(surf, rect)
            desenhar_texto(TELA, "Escolhido", rect.centerx, rect.bottom + 15, CINZA, True, fonte)
        else:
            if rect.collidepoint(mouse_pos):
                pygame.draw.rect(TELA, VERDE_MATRIX, (rect.x-4, rect.y-4, rect.w+8, rect.h+8), 3, border_radius=8)
            TELA.blit(sprite, rect)

def desenhar_prologo(rain_effect, prologo_scroll_y, PROLOGO_LINES):
    global rects_botoes_prologo
    TELA.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(TELA)
    rects_botoes_prologo = {} 
    
    line_height = fonte_prologo.get_linesize()
    for i, line in enumerate(PROLOGO_LINES):
        y_pos = prologo_scroll_y + (i * line_height)
        if 0 < y_pos < ALTURA: 
            desenhar_texto(TELA, line, LARGURA // 2, y_pos, AMARELO, True, fonte_prologo)
            
    btn_w, btn_h = 140, 50
    btn_x, btn_y = LARGURA - btn_w - 20, ALTURA - btn_h - 20
    desenhar_botao(TELA, "Pular", btn_x, btn_y, btn_w, btn_h, (40,10,10), (80,20,20), fonte_botao)
    rects_botoes_prologo["pular"] = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
    return prologo_scroll_y + (len(PROLOGO_LINES) * line_height)

def desenhar_cutscene(cutscene_frames, cutscene_frame_atual):
    TELA.fill(PRETO_MATRIX) 
    if cutscene_frames and cutscene_frame_atual < len(cutscene_frames):
        frame_atual_img = cutscene_frames[cutscene_frame_atual]
        TELA.blit(frame_atual_img, (0, 0))
    else:
        desenhar_texto(TELA, "Carregando...", LARGURA//2, ALTURA//2, BRANCO, True, fonte)

def desenhar_regras():
    global rects_botoes_regras
    rects_botoes_regras = {}
    if regras_bg_sprite: TELA.blit(regras_bg_sprite, (0, 0))
    else: TELA.fill(PRETO_MATRIX)
    regras = ("1. Use sua tecla (A, G, J, L) para jogar o dado na sua vez.\n\n"
              "2. O peão se moverá casa por casa. Após parar, a carta do local será revelada.\n\n"
              "3. Siga as instruções das cartas para avançar ou recuar.\n\n"
              "4. O objetivo é chegar à 'Saída' e fazer a escolha final correta para escapar da Matrix.")
    desenhar_janela_central(TELA, LARGURA * 0.8, ALTURA * 0.65, (10,25,10), VERDE_MATRIX, "REGRAS", regras, fonte_subtitulo, fonte)
    btn_w, btn_h = 350, 60
    btn_x = LARGURA // 2 - btn_w // 2
    btn_y = ALTURA - 85
    desenhar_botao(TELA, "Iniciar Fuga da Matrix", btn_x, btn_y, btn_w, btn_h, (10,40,10), (20,80,20), fonte_botao)
    rects_botoes_regras["iniciar"] = pygame.Rect(btn_x, btn_y, btn_w, btn_h)

def desenhar_tabuleiro():
    for idx, (x, y) in enumerate(jogo.CASAS):
        pygame.draw.rect(TELA, (0, 30, 0), (x, y, jogo.CASA_TAM, jogo.CASA_TAM), border_radius=4)
        pygame.draw.rect(TELA, (0, 80, 0), (x, y, jogo.CASA_TAM, jogo.CASA_TAM), 2, border_radius=4)
        if idx == 0: desenhar_texto(TELA, "Início", x + jogo.CASA_TAM//2, y + jogo.CASA_TAM//2, VERDE_MATRIX, True, fonte)
        elif idx == jogo.NUM_CASAS - 1: desenhar_texto(TELA, "Saída", x + jogo.CASA_TAM//2, y + jogo.CASA_TAM//2, VERDE_MATRIX, True, fonte)

def desenhar_linhas_tabuleiro():
    COR_LINHA = (0, 100, 0)
    for i in range(len(jogo.CASAS) - 1):
        x1, y1 = jogo.CASAS[i]
        x2, y2 = jogo.CASAS[i+1]
        pygame.draw.line(TELA, COR_LINHA, (x1 + jogo.CASA_TAM // 2, y1 + jogo.CASA_TAM // 2), (x2 + jogo.CASA_TAM // 2, y2 + jogo.CASA_TAM // 2), width=4)

def desenhar_hud():
    y0 = 15
    teclas_legenda = ["A", "G", "J", "L"]
    for i, p in enumerate(jogo.peoes):
        cor = AMARELO if i == jogo.jogador_atual else VERDE_MATRIX
        sufixo = f" [{teclas_legenda[i]}]" if not codigo_sala_atual else (" [VOCÊ]" if i == meu_idx else "")
        texto_status = f"{p['nome']}{sufixo} - Casa: {p['pos']+1}"
        if p.get("buff_ativo"): texto_status += " [BUFF]"
        if p.get("ignorar_proxima_negativa"): texto_status += " [ESCUDO]"
        desenhar_texto(TELA, texto_status, 15, y0 + i*25, cor, False, fonte_mono)
    if jogo.peoes:
        jogador_da_vez = jogo.peoes[jogo.jogador_atual]
        if codigo_sala_atual and e_minha_vez():
            desenhar_texto(TELA, ">>> SUA VEZ! <<<", LARGURA - 165, 18, VERDE_MATRIX, True, fonte_mono)
        else:
            desenhar_texto(TELA, f"Vez de: {jogador_da_vez['nome'][:14]}", LARGURA - 165, 18, AMARELO, True, fonte_mono)
    if codigo_sala_atual:
        desenhar_texto(TELA, f"Sala: {codigo_sala_atual}", LARGURA - 165, 46, VERDE_MATRIX, True, fonte_mono)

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
        w, h = LARGURA * 0.7, 320
        cx, cy = LARGURA // 2, ALTURA // 2
        ret_fundo = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
        pygame.draw.rect(TELA, (10, 25, 10), ret_fundo, border_radius=8)
        pygame.draw.rect(TELA, VERDE_MATRIX, ret_fundo, 3, border_radius=8)
        desenhar_texto(TELA, ">>> TRANSMISSÃO RECEBIDA <<<", cx, ret_fundo.top + 25, VERDE_MATRIX, True, fonte_subtitulo)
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
        TELA.blit(frame, frame.get_rect(center=(LARGURA // 2, ALTURA // 2)))
    elif estado_anim_dado == "resultado" and dado_resultado_sorteado in dice_result_sprites: 
        frame = dice_result_sprites[dado_resultado_sorteado]
        TELA.blit(frame, frame.get_rect(center=(LARGURA // 2, ALTURA // 2)))
    desenhar_botoes_jogo()

def desenhar_pausa():
    global rects_botoes_pausa
    rects_botoes_pausa = {}
    overlay = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA); overlay.fill((0, 0, 0, 180)); TELA.blit(overlay, (0, 0))
    desenhar_texto(TELA, "PAUSA", LARGURA // 2, ALTURA * 0.25, VERDE_MATRIX, True, fonte_titulo)
    btn_w, btn_h = 350, 60
    btn_x = LARGURA // 2 - btn_w // 2
    y_start = ALTURA * 0.40
    
    desenhar_botao(TELA, "Continuar", btn_x, y_start, btn_w, btn_h, (10, 40, 10), (20, 80, 20), fonte_botao)
    rects_botoes_pausa["continuar"] = pygame.Rect(btn_x, y_start, btn_w, btn_h)
    
    desenhar_botao(TELA, "Opções", btn_x, y_start + btn_h + 15, btn_w, btn_h, (10, 10, 40), (20, 20, 80), fonte_botao)
    rects_botoes_pausa["opcoes"] = pygame.Rect(btn_x, y_start + btn_h + 15, btn_w, btn_h)
    
    desenhar_botao(TELA, "Voltar ao Menu", btn_x, y_start + 2 * (btn_h + 15), btn_w, btn_h, (40, 10, 10), (80, 20, 20), fonte_botao)
    rects_botoes_pausa["menu"] = pygame.Rect(btn_x, y_start + 2 * (btn_h + 15), btn_w, btn_h)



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

def acao_jogador():
    """Ação do jogador da vez: rolar o dado ou fechar a carta (tecla OU botão na tela)."""
    global estado_anim_dado, timer_anim_dado, dado_frame_timer
    global animacao_em_andamento, peao_animando, passos_restantes, passos_direcao, o_que_fazer_depois_anim, animacao_replay
    if not e_minha_vez() or not jogo.peoes:
        return
    jogador = jogo.peoes[jogo.jogador_atual]
    if not animacao_em_andamento and not jogo.aguardando_carta and estado_anim_dado == "nenhum":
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
        r = pygame.Rect(LARGURA - 290, ALTURA - 95, 270, 70)
        desenhar_botao(TELA, rotulo, r.x, r.y, r.w, r.h, (10, 60, 10), (20, 110, 20), fonte_botao)
        rects_botoes_jogo["acao"] = r
    r2 = pygame.Rect(20, ALTURA - 70, 130, 50)
    desenhar_botao(TELA, "Pausa", r2.x, r2.y, r2.w, r2.h, (40, 40, 40), (80, 80, 80), fonte)
    rects_botoes_jogo["pausa"] = r2

def desenhar_pilula_final():
    global rects_botoes_pilula
    rects_botoes_pilula = {}
    TELA.fill(PRETO_MATRIX)
    nome = pilula_final_peao["nome"] if pilula_final_peao else (jogo.peoes[jogo.jogador_atual]["nome"] if jogo.peoes else "Programador")
    desenhar_texto(TELA, "A ESCOLHA FINAL", LARGURA // 2, ALTURA * 0.18, VERDE_MATRIX, True, fonte_titulo)
    desenhar_texto(TELA, f"{nome} chegou à Hardline!", LARGURA // 2, ALTURA * 0.28, AMARELO, True, fonte_subtitulo)
    desenhar_texto(TELA, "Uma pílula te liberta. A outra te devolve à simulação.", LARGURA // 2, ALTURA * 0.37, BRANCO, True, fonte)
    if e_minha_vez():
        btn_w, btn_h = 320, 90
        y = ALTURA * 0.52
        x0 = LARGURA // 2 - btn_w - 30
        x1 = LARGURA // 2 + 30
        desenhar_botao(TELA, "Pílula Vermelha", x0, y, btn_w, btn_h, (110, 10, 10), (180, 20, 20), fonte_botao)
        rects_botoes_pilula[0] = pygame.Rect(x0, y, btn_w, btn_h)
        desenhar_botao(TELA, "Pílula Azul", x1, y, btn_w, btn_h, (10, 30, 110), (20, 60, 180), fonte_botao)
        rects_botoes_pilula[1] = pygame.Rect(x1, y, btn_w, btn_h)
    else:
        desenhar_texto(TELA, f"Aguardando {nome} fazer a Escolha Final...", LARGURA // 2, ALTURA * 0.56, VERDE_MATRIX, True, fonte_botao)

def desenhar_tela_texto(titulo, texto, rotulo_botao, rotulo_sec=None):
    global rects_botoes_fim
    rects_botoes_fim = {}
    TELA.fill(PRETO_MATRIX)
    desenhar_janela_central(TELA, LARGURA * 0.8, ALTURA * 0.65, (10, 25, 10), VERDE_MATRIX, titulo, texto, fonte_subtitulo, fonte)
    btn_w, btn_h = 320, 60
    btn_y = ALTURA - 85
    if rotulo_sec:
        x0 = LARGURA // 2 - btn_w - 20
        x1 = LARGURA // 2 + 20
        desenhar_botao(TELA, rotulo_sec, x0, btn_y, btn_w, btn_h, (10, 50, 20), (20, 100, 40), fonte_botao)
        rects_botoes_fim["sec"] = pygame.Rect(x0, btn_y, btn_w, btn_h)
        desenhar_botao(TELA, rotulo_botao, x1, btn_y, btn_w, btn_h, (40, 10, 10), (80, 20, 20), fonte_botao)
        rects_botoes_fim["acao"] = pygame.Rect(x1, btn_y, btn_w, btn_h)
    else:
        btn_x = LARGURA // 2 - btn_w // 2
        desenhar_botao(TELA, rotulo_botao, btn_x, btn_y, btn_w, btn_h, (10, 40, 10), (20, 80, 20), fonte_botao)
        rects_botoes_fim["acao"] = pygame.Rect(btn_x, btn_y, btn_w, btn_h)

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
        global meu_nome_online, meu_avatar_online, editando_nome_lobby, pilula_final_peao, vencedor_nome
        global VOLUME_GERAL, VOLUME_MUSICA, VOLUME_EFEITOS, click_sound, move_sound, dice_roll_sound, falha_sound, splash_sound, cutscene_sound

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

        pygame.display.set_caption("Jogo da Vida - A Matrix") 
        jogo.criar_tabuleiro(LARGURA, ALTURA) 
        jogo.criar_jogadores(num_jogadores=2) 
        rain_effect = MatrixRain(LARGURA, ALTURA, fonte_mono) 

        # Estados
        SPLASH_SCREEN, MENU, SALAS_MENU, LOBBY, ENTRAR_SALA, OPCOES = "splash_screen", "menu", "salas_menu", "lobby", "entrar_sala", "opcoes"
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

        rodando = True
        while rodando:
            delta_time = clock.tick(60)
            mouse_pos = pygame.mouse.get_pos() 
            tempo_atual = pygame.time.get_ticks()

            # Sincronização do Firebase via timer (800ms no lobby, 1000ms na partida)
            if codigo_sala_atual:
                if estado == LOBBY and (tempo_atual - ultimo_sync_firebase > 800):
                    ultimo_sync_firebase = tempo_atual
                    if tarefa_sync is None or tarefa_sync.done():
                        tarefa_sync = asyncio.create_task(firebase_sync_lobby())
                elif estado in (JOGO, PILULA_FINAL, PILULA_FALHA, FIM) and (tempo_atual - ultimo_sync_firebase > 1000):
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
                        estado = MENU
                        if splash_sound: splash_sound.stop()
                        _tocar_musica()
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
                        elif "opcoes" in rects_botoes_menu and rects_botoes_menu["opcoes"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            estado = OPCOES; estado_anterior_opcoes = "menu" 
                        elif "sair" in rects_botoes_menu and rects_botoes_menu["sair"].collidepoint(mouse_pos):
                            pygame.quit()
                            return
                    
                    elif estado == SALAS_MENU:
                        if "criar" in rects_botoes_salas and rects_botoes_salas["criar"].collidepoint(mouse_pos):
                            if click_sound: click_sound.play()
                            _limpar_estado_online_local()
                            codigo_aleatorio = "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=4))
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
                                    meu_nome_online = _sanitizar_nome(txt, meu_nome_online)
                                    asyncio.create_task(firebase_atualizar_perfil_lobby())
                            else:
                                editando_nome_lobby = True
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
                                meu_nome_online = _sanitizar_nome(meu_nome_online)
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
                        estado = MENU
                        if splash_sound: splash_sound.stop()
                        _tocar_musica()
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
                                meu_nome_online = _sanitizar_nome(meu_nome_online)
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
                        else:
                            pilula_final_peao = jogador; estado = PILULA_FINAL; jogo.sortear_pilulas_final()
                            if codigo_sala_atual:
                                firebase_publicar_estado_partida(
                                    pilula={"ativa": True, "jogador_idx": jogo.jogador_atual, "opcoes": {str(k): v for k, v in jogo.pilula_final_destino.items()}, "resultado": None}
                                )

                # 7. Animação de Movimento dos Peões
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
                            if o_que_fazer_depois_anim == "PUXAR_CARTA":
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

            TELA.fill(PRETO_MATRIX)
            if estado == SPLASH_SCREEN: desenhar_splash_screen(splash_frames, splash_frame_atual, splash_anim_concluida)
            elif estado == MENU: desenhar_menu(rain_effect)
            elif estado == SALAS_MENU: desenhar_salas_menu(rain_effect)
            elif estado == ENTRAR_SALA: desenhar_entrar_sala(rain_effect)
            elif estado == LOBBY: desenhar_lobby(rain_effect, cursor_on)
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
                rotulo_lobby = "Voltar ao Lobby" if (eh_ultima and codigo_sala_atual and papel_jogador == "host") else None
                desenhar_tela_texto(titulo_fim, jogo.PAGINAS_DO_EPILOGO[fim_pagina], rotulo_btn, rotulo_lobby)
            elif estado == PAUSA: desenhar_jogo(rain_effect, frame_atual, estado_anim_dado, dado_frame_atual, dado_resultado_sorteado); desenhar_pausa() 

            if msg_rede:
                desenhar_texto(TELA, msg_rede, LARGURA // 2, ALTURA - 22, AMARELO, True, fonte)

            pygame.display.flip()
            await asyncio.sleep(0) # Essencial para o navegador não congelar

    except Exception as e:
        traceback.print_exc()
        print(f"Erro fatal detectado no loop principal: {e}")

if __name__ == "__main__":
    asyncio.run(main())