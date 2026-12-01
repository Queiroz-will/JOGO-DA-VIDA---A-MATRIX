# lobby_ui.py — lobby online (estilo Among Us) com shell visual Matrix

import pygame
from utils import desenhar_texto, BRANCO, VERDE_MATRIX, AMARELO, CINZA
import ui_shell

_qr_cache = {}


def _superficie_qr(url, tamanho=88):
    if not url:
        return None
    if url in _qr_cache:
        return _qr_cache[url]
    try:
        import qrcode
        codigo = qrcode.QRCode(border=1, box_size=1)
        codigo.add_data(url)
        codigo.make(fit=True)
        matrix = codigo.get_matrix()
    except Exception:
        return None
    n = len(matrix) or 1
    escala = max(2, tamanho // n)
    lado = n * escala
    surf = pygame.Surface((lado + 8, lado + 8))
    surf.fill((255, 255, 255))
    for y, linha in enumerate(matrix):
        for x, bit in enumerate(linha):
            if bit:
                pygame.draw.rect(surf, (0, 0, 0), (4 + x * escala, 4 + y * escala, escala, escala))
    _qr_cache[url] = surf
    return surf


def desenhar_lobby(
    tela,
    rain_effect,
    cursor_on,
    *,
    largura,
    altura,
    codigo_sala,
    lobby_jogadores,
    meu_player_id,
    host_id,
    max_jogadores,
    meu_nome,
    meu_avatar,
    editando_nome,
    papel,
    vitorias,
    url_sala,
    aviso_copia_ate,
    selecao_sprites,
    fonte_titulo,
    fonte_botao,
    fonte,
    fonte_mono,
    fonte_peao_nome,
):
    rects = {}
    ui_shell.fundo_shell(tela, rain_effect)
    ui_shell.desenhar_titulo_neon(tela, "LOBBY DA MATRIX", largura // 2, 42, fonte_titulo, VERDE_MATRIX, pygame.time.get_ticks())
    qr = _superficie_qr(url_sala)
    if qr is not None:
        tela.blit(qr, (16, 12))

    agora = pygame.time.get_ticks()
    box_cod = pygame.Rect(largura // 2 - 220, 82 + ui_shell.desloc(agora), 290, 50)
    pygame.draw.rect(tela, (8, 18, 12), box_cod, border_radius=8)
    pygame.draw.rect(tela, ui_shell.cor_pulso((176, 154, 72), agora, 0.85, 1.0), box_cod, 1, border_radius=8)
    desenhar_texto(tela, f"CÓDIGO: {codigo_sala}", box_cod.centerx, box_cod.centery, (214, 196, 120), True, fonte_botao)

    txt_copiar = "Copiado!" if pygame.time.get_ticks() < aviso_copia_ate else "Copiar"
    rects["copiar"] = ui_shell.desenhar_botao_neon(
        tela, txt_copiar, box_cod.right + 12, 82, 145, 50, ui_shell.AZUL_BTN, ui_shell.AZUL_HOVER, fonte, accent=ui_shell.CYAN
    )

    card_w, card_h, gap = 255, 195, 24
    total_w = 4 * card_w + 3 * gap
    start_x = (largura - total_w) // 2
    cards_y = 155

    for idx in range(max_jogadores):
        cx = start_x + idx * (card_w + gap)
        rect_card = pygame.Rect(cx, cards_y + ui_shell.desloc(agora), card_w, card_h)
        if idx < len(lobby_jogadores):
            jog = lobby_jogadores[idx]
            eh_eu = jog["player_id"] == meu_player_id
            eh_host = jog["player_id"] == host_id
            cor_borda = (196, 168, 72) if eh_host else ((0, 168, 84) if eh_eu else (0, 96, 52))
            pygame.draw.rect(tela, (8, 16, 12), rect_card, border_radius=10)
            pygame.draw.rect(tela, cor_borda, rect_card, 1, border_radius=10)

            av_id = jog.get("avatar", 1)
            if av_id in selecao_sprites:
                av_img = pygame.transform.scale(selecao_sprites[av_id], (96, 96))
                tela.blit(av_img, av_img.get_rect(center=(rect_card.centerx, rect_card.top + 68)))

            desenhar_texto(tela, jog["nome"][:16], rect_card.centerx, rect_card.top + 128, BRANCO, True, fonte)
            tags = []
            if eh_host:
                tags.append("HOST")
            if eh_eu:
                tags.append("VOCÊ")
            tag_txt = " | ".join(tags) if tags else "CONECTADO"
            tag_cor = (214, 196, 120) if eh_host else (150, 210, 168)
            desenhar_texto(tela, f"[{tag_txt}]", rect_card.centerx, rect_card.top + 150, tag_cor, True, fonte_mono)
            vitorias_n = int((vitorias or {}).get(jog["player_id"], 0))
            estado_pronto = "PRONTO" if jog.get("pronto") else "AGUARDANDO"
            cor_pronto = (150, 210, 168) if jog.get("pronto") else CINZA
            desenhar_texto(
                tela,
                f"{estado_pronto}  ·  {vitorias_n} vitória" + ("s" if vitorias_n != 1 else ""),
                rect_card.centerx,
                rect_card.top + 172,
                cor_pronto,
                True,
                fonte_mono,
            )
        else:
            pygame.draw.rect(tela, (12, 16, 12), rect_card, border_radius=10)
            pygame.draw.rect(tela, (45, 70, 45), rect_card, 2, border_radius=10)
            desenhar_texto(tela, f"Vaga {idx + 1}", rect_card.centerx, rect_card.top + 72, CINZA, True, fonte_botao)
            desenhar_texto(tela, "Aguardando jogador...", rect_card.centerx, rect_card.top + 115, (100, 120, 100), True, fonte_mono)

    painel_y = 375
    painel = pygame.Rect(start_x, painel_y, total_w, 130)
    pygame.draw.rect(tela, (6, 20, 8), painel, border_radius=10)
    pygame.draw.rect(tela, (0, 110, 40), painel, 2, border_radius=10)

    desenhar_texto(tela, "Seu Nome (clique para editar):", painel.left + 25, painel.top + 18, VERDE_MATRIX, False, fonte_mono)
    rect_nome = pygame.Rect(painel.left + 25, painel.top + 50, 360, 52)
    pygame.draw.rect(tela, (5, 30, 5), rect_nome, border_radius=8)
    pygame.draw.rect(tela, AMARELO if editando_nome else VERDE_MATRIX, rect_nome, 2, border_radius=8)
    txt_nome = meu_nome + ("_" if editando_nome and cursor_on else "")
    desenhar_texto(tela, txt_nome, rect_nome.left + 14, rect_nome.centery - 12, BRANCO, False, fonte_mono)
    rects["nome"] = rect_nome

    desenhar_texto(tela, "Escolha seu Avatar:", painel.left + 440, painel.top + 18, VERDE_MATRIX, False, fonte_mono)
    avatares_outros = {j["avatar"] for j in lobby_jogadores if j["player_id"] != meu_player_id}
    for av_id in range(1, 5):
        ax = painel.left + 440 + (av_id - 1) * 95
        ay = painel.top + 44
        rect_av = pygame.Rect(ax, ay, 72, 72)
        rects[f"avatar_{av_id}"] = rect_av
        pygame.draw.rect(tela, (10, 26, 10), rect_av, border_radius=8)
        if av_id in selecao_sprites:
            mini = pygame.transform.scale(selecao_sprites[av_id], (62, 62))
            tela.blit(mini, mini.get_rect(center=rect_av.center))
        if av_id in avatares_outros:
            faixa = pygame.Rect(rect_av.x, rect_av.bottom - 16, rect_av.w, 16)
            pygame.draw.rect(tela, (8, 10, 8), faixa)
            desenhar_texto(tela, "USO", rect_av.centerx, faixa.centery, CINZA, True, fonte_peao_nome)
        elif av_id == meu_avatar:
            pygame.draw.rect(tela, (0, 150, 74), rect_av, 2, border_radius=8)
        else:
            pygame.draw.rect(tela, (0, 80, 30), rect_av, 2, border_radius=8)

    qtd_atual = len(lobby_jogadores)
    prontos = sum(1 for j in lobby_jogadores if j.get("pronto"))
    todos_prontos = qtd_atual >= 2 and prontos == qtd_atual
    cor_qtd = (150, 210, 168) if todos_prontos else (214, 196, 120)
    desenhar_texto(
        tela,
        f"Conectados: {qtd_atual}/{max_jogadores}   Prontos: {prontos}/{qtd_atual}",
        largura // 2,
        530,
        cor_qtd,
        True,
        fonte,
    )
    desenhar_texto(
        tela,
        f"seu id: {meu_player_id}",
        largura // 2,
        552,
        (90, 120, 90),
        True,
        fonte_mono,
    )

    btn_y = 575
    rects["sair"] = ui_shell.desenhar_botao_neon(
        tela, "Sair da Sala", start_x, btn_y, 220, 60, ui_shell.VERMELHO_BTN, ui_shell.VERMELHO_HOVER, fonte_botao, accent=(255, 90, 90)
    )
    eu = next((j for j in lobby_jogadores if j["player_id"] == meu_player_id), None)
    txt_pronto = "CANCELAR" if eu and eu.get("pronto") else "PRONTO"
    rects["pronto"] = ui_shell.desenhar_botao_neon(
        tela,
        txt_pronto,
        start_x + 236,
        btn_y,
        220,
        60,
        ui_shell.AZUL_BTN,
        ui_shell.AZUL_HOVER,
        fonte_botao,
        accent=ui_shell.CYAN,
    )

    if papel == "host":
        btn_iniciar = pygame.Rect(painel.right - 390, btn_y, 390, 60)
        if todos_prontos:
            rects["iniciar"] = ui_shell.desenhar_botao_neon(
                tela,
                "INICIAR PARTIDA",
                btn_iniciar.x,
                btn_iniciar.y,
                btn_iniciar.w,
                btn_iniciar.h,
                ui_shell.VERDE_BTN,
                ui_shell.VERDE_HOVER,
                fonte_botao,
                accent=VERDE_MATRIX,
            )
        else:
            btn_iniciar.y += ui_shell.desloc(agora)
            pygame.draw.rect(tela, (22, 24, 22), btn_iniciar, border_radius=8)
            pygame.draw.rect(tela, (70, 74, 70), btn_iniciar, 1, border_radius=8)
            aviso = "Aguardando 2º jogador..." if qtd_atual < 2 else f"Aguardando prontos {prontos}/{qtd_atual}"
            desenhar_texto(tela, aviso, btn_iniciar.centerx, btn_iniciar.centery, CINZA, True, fonte_botao)
    else:
        banner = pygame.Rect(painel.right - 450, btn_y, 450, 60)
        pygame.draw.rect(tela, (10, 25, 40), banner, border_radius=4)
        pygame.draw.rect(tela, ui_shell.CYAN, banner, 2, border_radius=4)
        desenhar_texto(tela, "Aguardando o Host iniciar...", banner.centerx, banner.centery, BRANCO, True, fonte_botao)

    return rects
