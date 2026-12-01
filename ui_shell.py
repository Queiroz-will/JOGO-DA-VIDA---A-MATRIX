# ui_shell.py — telas iniciais estilo Matrix (glass + neon + CRT)
# Inspiração: painel glassmorphism, CTA verde sólido, chuva digital, terminal.

from __future__ import annotations

import math
import pygame

from utils import BRANCO, VERDE_MATRIX, PRETO_MATRIX, desenhar_texto, desenhar_texto_formatado

NEON = (0, 196, 92)
NEON_DIM = (0, 120, 58)
NEON_SOFT = (150, 214, 170)
CYAN = (70, 168, 158)
GLASS = (8, 14, 11)
PRETO_TXT = (6, 14, 9)
MUTED = (138, 168, 148)
BORDA = (0, 118, 64)
VERMELHO_OUT = (176, 72, 78)

_tela_atual = ""
_t0 = 0
_seq = 0
_DURACAO = 480.0
_SEM_SLIDE = {"jogo", "cutscene", "splash_screen", "pausa"}
_SEM_REVELAR = {"splash_screen", "cutscene"}

AJUDA_PAGINAS = [
    (
        "O QUE É ESTE JOGO?",
        "Vocês foram capturados pela Matrix. Percorram o tabuleiro de 64 casas até a Hardline, "
        "enfrentem cartas do sistema e escolham a pílula certa para escapar.\n\n"
        "Vence quem chegar à saída e escolher a pílula correta.",
    ),
    (
        "MODO LOCAL",
        "Pass-and-Play no mesmo aparelho.\n\n"
        "1) Escolha 2 a 4 jogadores\n"
        "2) Digite os nomes e avatares\n"
        "3) Leia o prólogo e as regras\n"
        "4) Alternem os turnos no mesmo PC/celular\n\n"
        "Teclas no PC: A, G, J e L (um peão cada) ou o botão na tela.",
    ),
    (
        "MODO ONLINE",
        "Lobby estilo Among Us via Firebase.\n\n"
        "• Host cria uma sala e compartilha o código\n"
        "• Amigos entram com o código (2 a 4 jogadores)\n"
        "• Cada um edita só o próprio nome/avatar\n"
        "• Host inicia quando houver pelo menos 2 conectados\n"
        "• Só o jogador da vez joga o dado; os outros assistem",
    ),
    (
        "CONTROLES",
        "• Clique/toque nos botões da interface\n"
        "• Online: Espaço / Enter / tecla do peão na sua vez\n"
        "• Pausa: botão Pausa durante a partida\n"
        "• Celular: use os botões grandes na tela\n\n"
        "Dica: no lobby, confira o 'seu id' no rodapé — cada aparelho deve ter um id diferente.",
    ),
]

# Aliases usados pelo lobby_ui legado
VERDE_BTN = (0, 180, 55)
VERDE_HOVER = NEON
AZUL_BTN = (10, 40, 55)
AZUL_HOVER = (20, 80, 100)
ROXO_BTN = (30, 20, 50)
ROXO_HOVER = (55, 35, 90)
VERMELHO_BTN = (40, 10, 14)
VERMELHO_HOVER = (90, 20, 28)
VERDE_ESCURO = GLASS
TEXTO_MUTED = MUTED


def _clamp(v, a, b):
    return max(a, min(b, v))


def pulse(t_ms: int, speed=0.004, lo=0.45, hi=1.0) -> float:
    return lo + (hi - lo) * (0.5 + 0.5 * math.sin(t_ms * speed))


def ease(p: float) -> float:
    p = _clamp(p, 0.0, 1.0)
    return 1 - (1 - p) ** 3


def preparar_frame(nome: str, agora: int) -> None:
    global _tela_atual, _t0, _seq
    _seq = 0
    if nome != _tela_atual:
        _tela_atual = nome
        _t0 = agora


def progresso(agora: int) -> float:
    return _clamp((agora - _t0) / _DURACAO, 0.0, 1.0)


def desloc(agora: int | None = None) -> int:
    """Entrada curta, em sequência. O retângulo acompanha o desenho."""
    global _seq
    if agora is None:
        agora = pygame.time.get_ticks()
    i = _seq
    _seq += 1
    if _tela_atual in _SEM_SLIDE:
        return 0
    local = _clamp((agora - _t0 - i * 42) / 360.0, 0.0, 1.0)
    return int((1 - ease(local)) * 18)


def cor_pulso(cor, agora: int, lo=0.78, hi=1.0):
    k = lo + (hi - lo) * (0.5 + 0.5 * math.sin(agora * 0.0028))
    return tuple(max(0, min(255, int(c * k))) for c in cor)


def revelar(tela, agora: int) -> None:
    if _tela_atual in _SEM_REVELAR:
        return
    p = ease(progresso(agora))
    if p >= 0.995:
        return
    w, h = tela.get_size()
    faixa = int((1 - p) * (h * 0.46))
    if faixa <= 0:
        return
    pygame.draw.rect(tela, (0, 0, 0), (0, 0, w, faixa))
    pygame.draw.rect(tela, (0, 0, 0), (0, h - faixa, w, faixa))
    linha = cor_pulso((0, 150, 74), agora, 0.85, 1.0)
    pygame.draw.line(tela, linha, (0, faixa), (w, faixa), 2)
    pygame.draw.line(tela, linha, (0, h - faixa - 1), (w, h - faixa - 1), 2)


def desenhar_vignette(tela, intensidade=140):
    return


def desenhar_scanlines(tela, espacamento=3, alpha=40):
    return


def desenhar_titulo_neon(tela, texto, x, y, fonte, cor=NEON, t_ms=0):
    y += desloc(t_ms or pygame.time.get_ticks())
    desenhar_texto(tela, texto, x, y, cor, True, fonte)
    agora = t_ms or pygame.time.get_ticks()
    larg = fonte.size(str(texto))[0]
    w = int(larg * ease(progresso(agora)))
    y2 = y + fonte.get_height() // 2 + 6
    pygame.draw.line(tela, cor_pulso(NEON_DIM, agora), (x - w // 2, y2), (x + w // 2, y2), 2)


def desenhar_texto_pulso(tela, texto, x, y, fonte, cor=BRANCO, t_ms=0):
    agora = t_ms or pygame.time.get_ticks()
    desenhar_texto(tela, texto, x, y, cor_pulso(cor, agora, 0.7, 1.0), True, fonte)


def desenhar_cantos(tela, rect, cor=BORDA, tam=18, esp=2):
    x, y, w, h = rect.x, rect.y, rect.w, rect.h
    pygame.draw.line(tela, cor, (x, y + tam), (x, y), esp)
    pygame.draw.line(tela, cor, (x, y), (x + tam, y), esp)
    pygame.draw.line(tela, cor, (x + w - tam, y), (x + w, y), esp)
    pygame.draw.line(tela, cor, (x + w, y), (x + w, y + tam), esp)
    pygame.draw.line(tela, cor, (x, y + h - tam), (x, y + h), esp)
    pygame.draw.line(tela, cor, (x, y + h), (x + tam, y + h), esp)
    pygame.draw.line(tela, cor, (x + w - tam, y + h), (x + w, y + h), esp)
    pygame.draw.line(tela, cor, (x + w, y + h), (x + w, y + h - tam), esp)


_popup_id = None
_popup_t0 = 0


def popup_offset(chave, agora: int | None = None) -> int:
    global _popup_id, _popup_t0
    if agora is None:
        agora = pygame.time.get_ticks()
    if chave != _popup_id:
        _popup_id = chave
        _popup_t0 = agora
    p = ease(_clamp((agora - _popup_t0) / 320.0, 0.0, 1.0))
    return int((1 - p) * 28)


def desenhar_glass(tela, rect, alpha=165, radius=16):
    """Painel sólido escuro. Sem Surface alpha: no Pygbag isso vira verde estourado."""
    agora = pygame.time.get_ticks()
    pygame.draw.rect(tela, (8, 14, 11), rect, border_radius=radius)
    pygame.draw.rect(tela, cor_pulso((0, 110, 58), agora, 0.85, 1.0), rect, 1, border_radius=radius)
    desenhar_cantos(tela, rect, cor_pulso(BORDA, agora, 0.7, 1.0), tam=14, esp=1)
    if rect.w > 220:
        span = rect.w - 28
        seg = max(36, span // 6)
        x0 = rect.left + 14 + int((agora // 14) % max(1, span - seg))
        pygame.draw.line(tela, (0, 92, 50), (x0, rect.bottom - 10), (x0 + seg, rect.bottom - 10), 2)


def desenhar_painel(tela, rect, titulo="", fonte_titulo=None, alpha=170):
    desenhar_glass(tela, rect, alpha=alpha, radius=10)
    if titulo and fonte_titulo:
        desenhar_texto(tela, titulo, rect.centerx, rect.top + 28, NEON, True, fonte_titulo)
        pygame.draw.line(tela, NEON_DIM, (rect.left + 28, rect.top + 50), (rect.right - 28, rect.top + 50), 1)


def desenhar_botao_neon(
    tela,
    texto,
    x,
    y,
    w,
    h,
    cor_fundo=None,
    cor_hover=None,
    fonte=None,
    cor_borda=BORDA,
    accent=None,
    estilo="outline",
):
    """
    estilo:
      - primary: verde sólido + texto preto (inspiração CTA)
      - outline: fundo dark + borda neon + texto branco
      - danger: outline vermelho
    """
    agora = pygame.time.get_ticks()
    y += desloc(agora)
    mouse = pygame.mouse.get_pos()
    ret = pygame.Rect(x, y, w, h)
    hover = ret.collidepoint(mouse)
    raio = 8

    if estilo == "primary":
        fill = (0, 168, 78) if hover else (0, 132, 60)
        pygame.draw.rect(tela, fill, ret, border_radius=raio)
        desenhar_texto(tela, texto, ret.centerx, ret.centery, PRETO_TXT, True, fonte)
        return ret

    if estilo == "danger":
        fill = (58, 16, 20) if hover else (22, 10, 12)
        pygame.draw.rect(tela, fill, ret, border_radius=raio)
        pygame.draw.rect(tela, (150, 64, 70) if hover else (96, 40, 46), ret, 1, border_radius=raio)
        desenhar_texto(tela, texto, ret.centerx, ret.centery, BRANCO, True, fonte)
        return ret

    fill = (16, 32, 24) if hover else (10, 16, 14)
    pygame.draw.rect(tela, fill, ret, border_radius=raio)
    pygame.draw.rect(tela, cor_pulso((0, 150, 74), agora) if hover else (0, 88, 48), ret, 1, border_radius=raio)
    if hover:
        marca = (150, 64, 70) if estilo == "danger" else (0, 176, 86)
        pygame.draw.rect(tela, marca, (ret.x + 7, ret.y + 10, 3, ret.h - 20))
    desenhar_texto(tela, texto, ret.centerx, ret.centery, BRANCO, True, fonte)
    return ret


def fundo_shell(tela, rain_effect):
    tela.fill((0, 0, 0))
    rain_effect.update_and_draw(tela)


def desenhar_loading(tela, progresso, total, rain_effect, fonte_titulo, fonte_mono, largura, altura, t_ms=0):
    tela.fill((0, 0, 0))
    if hasattr(rain_effect, "desenhar"):
        rain_effect.desenhar(tela)
    else:
        rain_effect.update_and_draw(tela)
    card = pygame.Rect(int(largura * 0.22), int(altura * 0.28), int(largura * 0.56), int(altura * 0.38))
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "ENTRANDO NA MATRIX", largura // 2, card.top + 70, fonte_titulo, NEON, t_ms)
    percent = 0.0 if total <= 0 else progresso / total
    fases = ("lendo arquivos", "montando sprites", "abrindo áudio", "ligando a hardline")
    fase = fases[min(len(fases) - 1, int(percent * len(fases)))]
    desenhar_texto(tela, fase, largura // 2, card.top + 120, MUTED, True, fonte_mono)
    bar_w, bar_h = int(card.w * 0.7), 10
    bar = pygame.Rect(largura // 2 - bar_w // 2, card.bottom - 70, bar_w, bar_h)
    pygame.draw.rect(tela, (16, 28, 20), bar, border_radius=5)
    cheio = int(bar_w * _clamp(percent, 0, 1))
    if cheio > 0:
        pygame.draw.rect(tela, NEON_DIM, (bar.x, bar.y, cheio, bar_h), border_radius=5)
        brilho = 28
        x_brilho = bar.x + int((t_ms // 12) % max(1, cheio))
        pygame.draw.rect(tela, NEON, (x_brilho, bar.y, min(brilho, cheio), bar_h), border_radius=5)
    pygame.draw.rect(tela, BORDA, bar, 1, border_radius=5)
    desenhar_texto(tela, f"{int(percent * 100):02d}%  ·  linkando hardline", largura // 2, bar.bottom + 22, MUTED, True, fonte_mono)


def desenhar_splash_overlay(tela, largura, altura, fonte_titulo, fonte_botao, fonte_mono, t_ms=0, concluida=True):
    if concluida:
        card = pygame.Rect(int(largura * 0.18), int(altura * 0.48), int(largura * 0.64), int(altura * 0.42))
        desenhar_glass(tela, card, alpha=160, radius=22)
        desenhar_titulo_neon(tela, "JOGO DA VIDA", largura // 2, card.top + 70, fonte_titulo, NEON, t_ms)
        desenhar_texto(tela, "A MATRIX", largura // 2, card.top + 125, BRANCO, True, fonte_botao)
        desenhar_texto(tela, "Sua sessão na simulação está pronta.", largura // 2, card.top + 170, MUTED, True, fonte_mono)
        bw, bh = 420, 52
        btn_y = card.bottom - 110
        desenhar_botao_neon(
            tela,
            "APERTE QUALQUER TECLA",
            largura // 2 - bw // 2,
            btn_y,
            bw,
            bh,
            VERDE_BTN,
            VERDE_HOVER,
            fonte_botao,
            estilo="primary",
        )
        desenhar_texto(tela, "ou toque na tela para despertar", largura // 2, btn_y + bh + 22, MUTED, True, fonte_mono)
    else:
        barra = pygame.Rect(0, altura - 36, largura, 36)
        pygame.draw.rect(tela, (0, 0, 0), barra)
        desenhar_texto(tela, "preparando a sessão", largura // 2, barra.centery, MUTED, True, fonte_mono)


_fonte_coluna_cache = None


def _fonte_coluna():
    global _fonte_coluna_cache
    if _fonte_coluna_cache is None:
        _fonte_coluna_cache = pygame.font.SysFont("consolas", 13)
    return _fonte_coluna_cache


def _painel_lateral(tela, rect, titulo, linhas, agora):
    desenhar_glass(tela, rect, radius=12)
    fonte = _fonte_coluna()
    desenhar_texto(tela, titulo, rect.centerx, rect.top + 16, NEON, True, fonte)
    pygame.draw.line(tela, NEON_DIM, (rect.left + 12, rect.top + 32), (rect.right - 12, rect.top + 32), 1)
    clip = tela.get_clip()
    tela.set_clip(rect.inflate(-12, -8))
    y = rect.top + 42
    destaque = (agora // 800) % max(1, len(linhas))
    for i, linha in enumerate(linhas):
        if y > rect.bottom - 52:
            break
        cor = NEON_SOFT if i == destaque else MUTED
        desenhar_texto(tela, linha, rect.left + 12, y, cor, False, fonte)
        y += 20
    tela.set_clip(clip)
    base = rect.bottom - 26
    passo = max(8, (rect.w - 24) // 8)
    for i in range(8):
        altura_barra = 4 + int((0.5 + 0.5 * math.sin(agora * 0.004 + i * 0.6)) * 14)
        pygame.draw.rect(tela, (0, 120, 62), (rect.left + 12 + i * passo, base - altura_barra, 6, altura_barra))


def desenhar_colunas(tela, card, titulo_e, linhas_e, titulo_d, linhas_d):
    """Painéis nas margens. Não cobre o cartão central."""
    agora = pygame.time.get_ticks()
    altura = tela.get_height()
    largura_e = card.left - 26
    if largura_e >= 108:
        painel = pygame.Rect(12, card.top, largura_e, card.h)
        if painel.bottom > altura - 12:
            painel.h = altura - 12 - painel.top
        _painel_lateral(tela, painel, titulo_e, linhas_e, agora)
    x_d = card.right + 14
    largura_d = tela.get_width() - 12 - x_d
    if largura_d >= 108:
        painel = pygame.Rect(x_d, card.top, largura_d, card.h)
        if painel.bottom > altura - 12:
            painel.h = altura - 12 - painel.top
        _painel_lateral(tela, painel, titulo_d, linhas_d, agora)


def desenhar_rodape(tela, texto, x, y):
    desenhar_texto(tela, texto, x, y, MUTED, True, _fonte_coluna())


def desenhar_menu_principal(tela, rain_effect, largura, altura, fonte_titulo, fonte_botao, fonte_mono, t_ms=0):
    fundo_shell(tela, rain_effect)

    card = pygame.Rect(int(largura * 0.22), int(altura * 0.10), int(largura * 0.56), int(altura * 0.78))
    desenhar_colunas(
        tela, card,
        "SESSÃO",
        ("> mesmo aparelho", "> salas no firebase", "> manual da zion", "> áudio nas opções", "> 64 casas na rota", "> pílula no final"),
        "PROTOCOLO",
        ("> 2 a 4 operadores", "> teclas A G J L", "> só quem joga age", "> a saída é a hardline", "> não confie no smith", "> uplink instável"),
    )
    desenhar_glass(tela, card, alpha=170, radius=22)

    desenhar_titulo_neon(tela, "JOGO DA VIDA", largura // 2, card.top + 58, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "A MATRIX", largura // 2, card.top + 108, BRANCO, True, fonte_botao)
    desenhar_texto(
        tela,
        "Escolha como entrar na simulação.",
        largura // 2,
        card.top + 148,
        MUTED,
        True,
        fonte_mono,
    )

    btn_w, btn_h, gap = 420, 52, 14
    btn_x = largura // 2 - btn_w // 2
    y = card.top + 190
    rects = {}
    # Primário
    rects["local"] = desenhar_botao_neon(
        tela, "MODO LOCAL  ·  Pass-and-Play", btn_x, y, btn_w, btn_h, VERDE_BTN, VERDE_HOVER, fonte_botao, estilo="primary"
    )
    y += btn_h + gap
    rects["online"] = desenhar_botao_neon(
        tela, "SALAS ONLINE  ·  Multiplayer", btn_x, y, btn_w, btn_h, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline"
    )
    y += btn_h + gap
    rects["ajuda"] = desenhar_botao_neon(
        tela, "AJUDA  ·  Manual Zion", btn_x, y, btn_w, btn_h, ROXO_BTN, ROXO_HOVER, fonte_botao, estilo="outline"
    )
    y += btn_h + gap
    rects["opcoes"] = desenhar_botao_neon(
        tela, "OPÇÕES  ·  Áudio", btn_x, y, btn_w, btn_h, (18, 18, 42), (36, 36, 88), fonte_botao, estilo="outline"
    )
    y += btn_h + gap
    rects["sair"] = desenhar_botao_neon(
        tela, "SAIR  ·  Desconectar", btn_x, y, btn_w, btn_h, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger"
    )
    desenhar_rodape(tela, "zion na escuta   ·   escolha um acesso", largura // 2, card.bottom - 22)
    return rects


def desenhar_salas(tela, rain_effect, largura, altura, fonte_titulo, fonte_botao, fonte_mono, t_ms=0):
    fundo_shell(tela, rain_effect)
    card = pygame.Rect(int(largura * 0.24), int(altura * 0.16), int(largura * 0.52), int(altura * 0.64))
    desenhar_colunas(
        tela, card,
        "HOST",
        ("> criar gera o código", "> o QR fica no lobby", "> você dá o início", "> a sala guarda vitórias", "> revanche no mesmo código"),
        "CONVIDADO",
        ("> entre com o código", "> ou aponte o QR", "> marque pronto", "> só a sua vez joga", "> o host abre a fuga"),
    )
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "SALAS ONLINE", largura // 2, card.top + 56, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "Criar gera um código. Entrar usa o de quem hospeda.", largura // 2, card.top + 108, MUTED, True, fonte_mono)

    btn_w, btn_h, gap = 340, 54, 18
    btn_x = largura // 2 - btn_w // 2
    y = card.top + 160
    rects = {
        "criar": desenhar_botao_neon(tela, "CRIAR SALA", btn_x, y, btn_w, btn_h, VERDE_BTN, VERDE_HOVER, fonte_botao, estilo="primary"),
    }
    y += btn_h + gap
    rects["entrar"] = desenhar_botao_neon(tela, "ENTRAR EM SALA", btn_x, y, btn_w, btn_h, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
    y += btn_h + gap
    rects["voltar"] = desenhar_botao_neon(tela, "VOLTAR", btn_x, y, btn_w, btn_h, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger")
    desenhar_rodape(tela, "o código tem 4 a 6 caracteres", largura // 2, card.bottom - 36)
    desenhar_rodape(tela, "celular entra sem digitar, pelo QR", largura // 2, card.bottom - 16)
    return rects


def desenhar_entrar(tela, rain_effect, largura, altura, input_codigo, fonte_titulo, fonte_botao, fonte_mono, t_ms=0):
    fundo_shell(tela, rain_effect)
    card = pygame.Rect(int(largura * 0.22), int(altura * 0.16), int(largura * 0.56), int(altura * 0.62))
    desenhar_colunas(
        tela, card,
        "CÓDIGO",
        ("> letras e números", "> sem espaço", "> o host lê em voz", "> ou mostre o QR"),
        "LINK",
        ("> a sala já existe", "> você entra como convidado", "> o nome se edita no lobby", "> pronto libera o início"),
    )
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "ENTRAR NA SALA", largura // 2, card.top + 56, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "Quatro a seis caracteres", largura // 2, card.top + 108, MUTED, True, fonte_mono)

    codigo = (input_codigo or "")[:6]
    slot_w, slot_h, gap_s = 52, 64, 12
    total = 6 * slot_w + 5 * gap_s
    x0 = largura // 2 - total // 2
    y_slot = card.top + 150
    cursor_on = (t_ms // 400) % 2 == 0
    for i in range(6):
        slot = pygame.Rect(x0 + i * (slot_w + gap_s), y_slot, slot_w, slot_h)
        ativo = i == len(codigo)
        pygame.draw.rect(tela, (6, 16, 12), slot, border_radius=8)
        pygame.draw.rect(tela, NEON if ativo else BORDA, slot, 1, border_radius=8)
        glyph = codigo[i] if i < len(codigo) else ("_" if ativo and cursor_on else "")
        if glyph:
            desenhar_texto(tela, glyph, slot.centerx, slot.centery, BRANCO, True, fonte_botao)
    campo = pygame.Rect(x0, y_slot, total, slot_h)
    rects = {"campo": campo}
    bw, bh = 300, 52
    y = campo.bottom + 28
    rects["conectar"] = desenhar_botao_neon(
        tela, "CONECTAR", largura // 2 - bw // 2, y, bw, bh, VERDE_BTN, VERDE_HOVER, fonte_botao, estilo="primary"
    )
    y += bh + 14
    rects["voltar"] = desenhar_botao_neon(
        tela, "VOLTAR", largura // 2 - bw // 2, y, bw, bh, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger"
    )
    return rects


def desenhar_opcoes_shell(
    tela,
    rain_effect,
    largura,
    altura,
    fonte_titulo,
    fonte_botao,
    fonte_mono,
    vol_geral,
    vol_musica,
    vol_efeitos,
    texto_voltar,
    t_ms=0,
):
    fundo_shell(tela, rain_effect)
    card = pygame.Rect(int(largura * 0.20), int(altura * 0.08), int(largura * 0.60), int(altura * 0.84))
    desenhar_colunas(
        tela, card,
        "MIXER",
        ("> geral corta tudo", "> música de fundo", "> efeitos do dado", "> a pausa herda isso", "> nada muda a partida"),
        "OUVIDO",
        ("> exige um toque", "> no celular, volume alto", "> 0% deixa mudo", "> 100% é o teto", "> zion fica quieta"),
    )
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "OPÇÕES", largura // 2, card.top + 50, fonte_titulo, NEON, t_ms)

    rects = {}
    btn = 48
    y = card.top + 110
    for key, label, valor in (
        ("geral", "Volume Geral", vol_geral),
        ("musica", "Música", vol_musica),
        ("efeitos", "Efeitos Sonoros", vol_efeitos),
    ):
        desenhar_texto(tela, label, largura // 2, y, BRANCO, True, fonte_botao)
        rects[f"{key}-"] = desenhar_botao_neon(tela, "−", largura // 2 - 120, y + 26, btn, btn, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
        desenhar_texto(tela, f"{int(valor * 100)}%", largura // 2, y + 50, NEON, True, fonte_mono)
        bw = 240
        track = pygame.Rect(largura // 2 - bw // 2, y + 82, bw, 8)
        pygame.draw.rect(tela, (22, 34, 26), track, border_radius=4)
        cheio = int(bw * max(0.0, min(1.0, valor)))
        if cheio:
            pygame.draw.rect(tela, NEON_DIM, (track.x, track.y, cheio, 8), border_radius=4)
        pygame.draw.circle(tela, NEON, (track.x + cheio, track.centery), 7)
        rects[f"{key}+"] = desenhar_botao_neon(tela, "+", largura // 2 + 72, y + 26, btn, btn, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
        y += 125

    bw, bh = 340, 52
    desenhar_rodape(tela, "o som só acorda depois do primeiro toque", largura // 2, card.bottom - 96)
    rects["voltar"] = desenhar_botao_neon(
        tela, texto_voltar.upper(), largura // 2 - bw // 2, card.bottom - 70, bw, bh, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger"
    )
    return rects


def desenhar_ajuda(
    tela,
    rain_effect,
    largura,
    altura,
    fonte_titulo,
    fonte_botao,
    fonte_mono,
    fonte_corpo,
    pagina,
    t_ms=0,
):
    fundo_shell(tela, rain_effect)
    card = pygame.Rect(int(largura * 0.20), int(altura * 0.08), int(largura * 0.60), int(altura * 0.72))
    desenhar_colunas(
        tela, card,
        "ÍNDICE",
        ("> 01  o jogo", "> 02  modo local", "> 03  salas online", "> 04  controles"),
        "NOTA",
        ("> use as setas", "> não muda a partida", "> leia antes da fuga", "> zion assina"),
    )
    desenhar_glass(tela, card, alpha=180, radius=18)
    desenhar_titulo_neon(tela, "AJUDA // MANUAL ZION", largura // 2, card.top + 42, fonte_titulo, NEON, t_ms)

    titulo, corpo = AJUDA_PAGINAS[pagina % len(AJUDA_PAGINAS)]
    desenhar_texto(tela, f"> {titulo}", largura // 2, card.top + 95, NEON_SOFT, True, fonte_botao)
    area = pygame.Rect(card.left + 40, card.top + 130, card.w - 80, card.h - 180)
    desenhar_texto_formatado(tela, corpo, BRANCO, area, fonte_corpo)
    n = len(AJUDA_PAGINAS)
    dots_w = n * 16
    x_dot = largura // 2 - dots_w // 2
    for i in range(n):
        cx = x_dot + i * 16 + 6
        if i == pagina % n:
            pygame.draw.circle(tela, NEON, (cx, card.bottom - 28), 4)
        else:
            pygame.draw.circle(tela, BORDA, (cx, card.bottom - 28), 3, 1)
    desenhar_rodape(tela, f"pág {pagina % n + 1}/{n}   ·   manual de campo", card.right - 120, card.bottom - 28)

    rects = {}
    bw, bh = 160, 50
    y = altura - 70
    rects["prev"] = desenhar_botao_neon(tela, "ANTERIOR", 70, y, bw, bh, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
    rects["next"] = desenhar_botao_neon(tela, "PRÓXIMA", largura - 70 - bw, y, bw, bh, VERDE_BTN, VERDE_HOVER, fonte_botao, estilo="primary")
    rects["voltar"] = desenhar_botao_neon(
        tela, "VOLTAR AO MENU", largura // 2 - 150, y, 300, bh, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger"
    )
    return rects


def desenhar_painel_texto(tela, titulo, corpo, fonte_titulo, fonte_corpo, largura, altura):
    agora = pygame.time.get_ticks()
    dy = popup_offset(str(titulo), agora)
    w, h = int(largura * 0.7), int(altura * 0.58)
    rect = pygame.Rect((largura - w) // 2, (altura - h) // 2 - 24 + dy, w, h)
    desenhar_glass(tela, rect, radius=16)
    desenhar_titulo_neon(tela, titulo, largura // 2, rect.top + 42, fonte_titulo, NEON, agora)
    area = pygame.Rect(rect.left + 36, rect.top + 78, rect.w - 72, rect.h - 100)
    desenhar_texto_formatado(tela, corpo, BRANCO, area, fonte_corpo)
