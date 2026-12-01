# ui_shell.py — telas iniciais estilo Matrix (glass + neon + CRT)
# Inspiração: painel glassmorphism, CTA verde sólido, chuva digital, terminal.

from __future__ import annotations

import math
import pygame

from utils import BRANCO, VERDE_MATRIX, PRETO_MATRIX, desenhar_texto, desenhar_texto_formatado

NEON = (0, 255, 70)
NEON_DIM = (0, 160, 50)
NEON_SOFT = (120, 255, 160)
CYAN = (80, 230, 210)
GLASS = (6, 14, 10)
PRETO_TXT = (5, 12, 8)
MUTED = (150, 190, 160)
BORDA = (0, 220, 90)
VERMELHO_OUT = (255, 80, 90)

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


def desenhar_vignette(tela, intensidade=140):
    return


def desenhar_scanlines(tela, espacamento=3, alpha=40):
    return


def desenhar_titulo_neon(tela, texto, x, y, fonte, cor=NEON, t_ms=0):
    desenhar_texto(tela, texto, x, y, cor, True, fonte)


def desenhar_texto_pulso(tela, texto, x, y, fonte, cor=BRANCO, t_ms=0):
    a = int(130 + 125 * pulse(t_ms, 0.0055))
    surf = fonte.render(texto, True, cor)
    surf.set_alpha(a)
    tela.blit(surf, surf.get_rect(center=(x, y)))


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


def desenhar_glass(tela, rect, alpha=165, radius=16):
    """Painel sólido escuro. Sem Surface alpha: no Pygbag isso vira verde estourado."""
    pygame.draw.rect(tela, (8, 16, 12), rect, border_radius=radius)
    pygame.draw.rect(tela, (0, 140, 60), rect, 2, border_radius=radius)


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
    mouse = pygame.mouse.get_pos()
    ret = pygame.Rect(x, y, w, h)
    hover = ret.collidepoint(mouse)

    if estilo == "primary":
        fill = (0, 200, 70) if hover else (0, 150, 50)
        pygame.draw.rect(tela, fill, ret, border_radius=10)
        desenhar_texto(tela, texto, x + w // 2, y + h // 2, PRETO_TXT, True, fonte)
        return ret

    if estilo == "danger":
        fill = (70, 16, 20) if hover else (28, 8, 10)
        pygame.draw.rect(tela, fill, ret, border_radius=10)
        pygame.draw.rect(tela, (160, 40, 48) if hover else (100, 30, 36), ret, 2, border_radius=10)
        desenhar_texto(tela, texto, x + w // 2, y + h // 2, BRANCO, True, fonte)
        return ret

    fill = (18, 36, 24) if hover else (10, 16, 14)
    pygame.draw.rect(tela, fill, ret, border_radius=10)
    pygame.draw.rect(tela, (0, 180, 70) if hover else (0, 90, 40), ret, 2, border_radius=10)
    desenhar_texto(tela, texto, x + w // 2, y + h // 2, BRANCO, True, fonte)
    return ret


def fundo_shell(tela, rain_effect):
    tela.fill((0, 0, 0))
    rain_effect.update_and_draw(tela)


def _top_nav(tela, largura, fonte_mono, t_ms=0):
    pill = pygame.Rect(largura // 2 - 260, 18, 520, 40)
    pygame.draw.rect(tela, (6, 14, 10), pill, border_radius=20)
    pygame.draw.rect(tela, (0, 90, 40), pill, 1, border_radius=20)
    desenhar_texto(tela, "ABOUT  //  PLAY  //  ONLINE  //  HELP", pill.centerx, pill.centery, MUTED, True, fonte_mono)


def desenhar_loading(tela, progresso, total, rain_effect, fonte_titulo, fonte_mono, largura, altura, t_ms=0):
    tela.fill((0, 0, 0))
    if hasattr(rain_effect, "desenhar"):
        rain_effect.desenhar(tela)
    else:
        rain_effect.update_and_draw(tela)
    card = pygame.Rect(int(largura * 0.22), int(altura * 0.28), int(largura * 0.56), int(altura * 0.38))
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "ENTRANDO NA MATRIX", largura // 2, card.top + 70, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "prepare-se para o despertar", largura // 2, card.top + 120, MUTED, True, fonte_mono)

    percent = 0.0 if total <= 0 else progresso / total
    bar_w, bar_h = int(card.w * 0.7), 14
    bar = pygame.Rect(largura // 2 - bar_w // 2, card.bottom - 70, bar_w, bar_h)
    pygame.draw.rect(tela, (20, 35, 25), bar, border_radius=8)
    if percent > 0:
        pygame.draw.rect(tela, NEON, (bar.x, bar.y, int(bar_w * _clamp(percent, 0, 1)), bar_h), border_radius=8)
    pygame.draw.rect(tela, BORDA, bar, 1, border_radius=8)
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


def desenhar_menu_principal(tela, rain_effect, largura, altura, fonte_titulo, fonte_botao, fonte_mono, t_ms=0):
    fundo_shell(tela, rain_effect)
    _top_nav(tela, largura, fonte_mono, t_ms)

    card = pygame.Rect(int(largura * 0.20), int(altura * 0.12), int(largura * 0.60), int(altura * 0.78))
    desenhar_glass(tela, card, alpha=170, radius=22)

    desenhar_titulo_neon(tela, "JOGO DA VIDA", largura // 2, card.top + 58, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "A MATRIX", largura // 2, card.top + 108, BRANCO, True, fonte_botao)
    desenhar_texto(
        tela,
        "Escolha como entrar na simulação. Você pode voltar a qualquer momento.",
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
    return rects


def desenhar_salas(tela, rain_effect, largura, altura, fonte_titulo, fonte_botao, fonte_mono, t_ms=0):
    fundo_shell(tela, rain_effect)
    card = pygame.Rect(int(largura * 0.24), int(altura * 0.16), int(largura * 0.52), int(altura * 0.64))
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "SALAS ONLINE", largura // 2, card.top + 56, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "Multiplayer via hardline Firebase", largura // 2, card.top + 105, MUTED, True, fonte_mono)

    btn_w, btn_h, gap = 340, 54, 16
    btn_x = largura // 2 - btn_w // 2
    y = card.top + 160
    rects = {
        "criar": desenhar_botao_neon(tela, "CRIAR SALA", btn_x, y, btn_w, btn_h, VERDE_BTN, VERDE_HOVER, fonte_botao, estilo="primary"),
    }
    y += btn_h + gap
    rects["entrar"] = desenhar_botao_neon(tela, "ENTRAR EM SALA", btn_x, y, btn_w, btn_h, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
    y += btn_h + gap
    rects["voltar"] = desenhar_botao_neon(tela, "VOLTAR", btn_x, y, btn_w, btn_h, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger")
    return rects


def desenhar_entrar(tela, rain_effect, largura, altura, input_codigo, fonte_titulo, fonte_botao, fonte_mono, t_ms=0):
    fundo_shell(tela, rain_effect)
    card = pygame.Rect(int(largura * 0.22), int(altura * 0.16), int(largura * 0.56), int(altura * 0.62))
    desenhar_glass(tela, card, alpha=175, radius=20)
    desenhar_titulo_neon(tela, "ENTRAR NA SALA", largura // 2, card.top + 56, fonte_titulo, NEON, t_ms)
    desenhar_texto(tela, "Digite o código de 4 caracteres", largura // 2, card.top + 105, MUTED, True, fonte_mono)

    campo = pygame.Rect(largura // 2 - 180, card.top + 150, 360, 64)
    pygame.draw.rect(tela, (0, 20, 10), campo, border_radius=12)
    pygame.draw.rect(tela, NEON, campo, 2, border_radius=12)
    cursor = "_" if (t_ms // 400) % 2 == 0 else " "
    desenhar_texto(tela, (input_codigo or "") + cursor, campo.centerx, campo.centery, NEON, True, fonte_mono)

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
        track = pygame.Rect(largura // 2 - bw // 2, y + 78, bw, 10)
        pygame.draw.rect(tela, (25, 40, 30), track, border_radius=5)
        pygame.draw.rect(tela, NEON, (track.x, track.y, int(bw * valor), 10), border_radius=5)
        rects[f"{key}+"] = desenhar_botao_neon(tela, "+", largura // 2 + 72, y + 26, btn, btn, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
        y += 125

    bw, bh = 340, 52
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
    card = pygame.Rect(int(largura * 0.12), int(altura * 0.08), int(largura * 0.76), int(altura * 0.72))
    desenhar_glass(tela, card, alpha=180, radius=18)
    desenhar_titulo_neon(tela, "AJUDA // MANUAL ZION", largura // 2, card.top + 42, fonte_titulo, NEON, t_ms)

    titulo, corpo = AJUDA_PAGINAS[pagina % len(AJUDA_PAGINAS)]
    desenhar_texto(tela, f"> {titulo}", largura // 2, card.top + 95, NEON_SOFT, True, fonte_botao)
    area = pygame.Rect(card.left + 40, card.top + 130, card.w - 80, card.h - 180)
    desenhar_texto_formatado(tela, corpo, BRANCO, area, fonte_corpo)
    desenhar_texto(
        tela,
        f"página {pagina + 1}/{len(AJUDA_PAGINAS)}",
        largura // 2,
        card.bottom - 28,
        MUTED,
        True,
        fonte_mono,
    )

    rects = {}
    bw, bh = 160, 50
    y = altura - 70
    rects["prev"] = desenhar_botao_neon(tela, "ANTERIOR", 70, y, bw, bh, AZUL_BTN, AZUL_HOVER, fonte_botao, estilo="outline")
    rects["next"] = desenhar_botao_neon(tela, "PRÓXIMA", largura - 70 - bw, y, bw, bh, VERDE_BTN, VERDE_HOVER, fonte_botao, estilo="primary")
    rects["voltar"] = desenhar_botao_neon(
        tela, "VOLTAR AO MENU", largura // 2 - 150, y, 300, bh, VERMELHO_BTN, VERMELHO_HOVER, fonte_botao, estilo="danger"
    )
    return rects
