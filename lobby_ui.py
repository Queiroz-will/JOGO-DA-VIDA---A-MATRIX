# lobby_ui.py — telas de salas online e lobby estilo Among Us

import pygame
from utils import (
    desenhar_texto,
    desenhar_botao,
    BRANCO,
    VERDE_MATRIX,
    PRETO_MATRIX,
    AMARELO,
    CINZA,
)


def desenhar_salas_menu(tela, rain_effect, largura, altura, fonte_titulo, fonte_botao):
    rects = {}
    tela.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(tela)
    desenhar_texto(tela, "Salas Online - Multiplayer", largura // 2, altura * 0.2, VERDE_MATRIX, True, fonte_titulo)
    btn_w, btn_h = 350, 60
    btn_x = largura // 2 - btn_w // 2
    y_start = altura * 0.4
    desenhar_botao(tela, "Criar Sala", btn_x, y_start, btn_w, btn_h, (10, 40, 10), (20, 80, 20), fonte_botao)
    rects["criar"] = pygame.Rect(btn_x, y_start, btn_w, btn_h)
    desenhar_botao(tela, "Entrar em Sala", btn_x, y_start + btn_h + 20, btn_w, btn_h, (10, 30, 60), (20, 60, 120), fonte_botao)
    rects["entrar"] = pygame.Rect(btn_x, y_start + btn_h + 20, btn_w, btn_h)
    desenhar_botao(tela, "Voltar", btn_x, y_start + 2 * (btn_h + 20), btn_w, btn_h, (40, 10, 10), (80, 20, 20), fonte_botao)
    rects["voltar"] = pygame.Rect(btn_x, y_start + 2 * (btn_h + 20), btn_w, btn_h)
    return rects


def desenhar_entrar_sala(
    tela,
    rain_effect,
    largura,
    altura,
    input_codigo,
    fonte_titulo,
    fonte_botao,
    fonte_mono,
):
    rects = {}
    tela.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(tela)
    desenhar_texto(tela, "Digite o Código da Sala", largura // 2, altura * 0.2, VERDE_MATRIX, True, fonte_titulo)

    campo_w, campo_h = 350, 60
    campo_x = largura // 2 - campo_w // 2
    campo_y = altura * 0.4
    pygame.draw.rect(tela, (5, 25, 5), (campo_x, campo_y, campo_w, campo_h), border_radius=8)
    pygame.draw.rect(tela, VERDE_MATRIX, (campo_x, campo_y, campo_w, campo_h), 2, border_radius=8)
    rects["campo"] = pygame.Rect(campo_x, campo_y, campo_w, campo_h)
    desenhar_texto(tela, input_codigo + "_", campo_x + 20, campo_y + campo_h // 2 - 12, VERDE_MATRIX, False, fonte_mono)

    btn_w, btn_h = 280, 60
    btn_y = campo_y + campo_h + 30
    desenhar_botao(tela, "Conectar à Sala", largura // 2 - btn_w // 2, btn_y, btn_w, btn_h, (10, 40, 10), (20, 80, 20), fonte_botao)
    rects["conectar"] = pygame.Rect(largura // 2 - btn_w // 2, btn_y, btn_w, btn_h)
    desenhar_botao(tela, "Voltar", largura // 2 - btn_w // 2, btn_y + btn_h + 15, btn_w, btn_h, (40, 10, 10), (80, 20, 20), fonte_botao)
    rects["voltar"] = pygame.Rect(largura // 2 - btn_w // 2, btn_y + btn_h + 15, btn_w, btn_h)
    return rects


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
    aviso_copia_ate,
    selecao_sprites,
    fonte_titulo,
    fonte_botao,
    fonte,
    fonte_mono,
    fonte_peao_nome,
):
    rects = {}
    tela.fill(PRETO_MATRIX)
    rain_effect.update_and_draw(tela)

    desenhar_texto(tela, "LOBBY DA MATRIX", largura // 2, 42, VERDE_MATRIX, True, fonte_titulo)

    box_cod = pygame.Rect(largura // 2 - 220, 82, 290, 50)
    pygame.draw.rect(tela, (8, 30, 8), box_cod, border_radius=8)
    pygame.draw.rect(tela, AMARELO, box_cod, 2, border_radius=8)
    desenhar_texto(tela, f"CÓDIGO: {codigo_sala}", box_cod.centerx, box_cod.centery, AMARELO, True, fonte_botao)

    btn_copiar = pygame.Rect(box_cod.right + 12, 82, 145, 50)
    txt_copiar = "Copiado!" if pygame.time.get_ticks() < aviso_copia_ate else "Copiar"
    desenhar_botao(tela, txt_copiar, btn_copiar.x, btn_copiar.y, btn_copiar.w, btn_copiar.h, (15, 45, 70), (25, 80, 130), fonte)
    rects["copiar"] = btn_copiar

    card_w, card_h, gap = 255, 195, 24
    total_w = 4 * card_w + 3 * gap
    start_x = (largura - total_w) // 2
    cards_y = 155

    for idx in range(max_jogadores):
        cx = start_x + idx * (card_w + gap)
        rect_card = pygame.Rect(cx, cards_y, card_w, card_h)
        if idx < len(lobby_jogadores):
            jog = lobby_jogadores[idx]
            eh_eu = jog["player_id"] == meu_player_id
            eh_host = jog["player_id"] == host_id
            cor_borda = AMARELO if eh_host else (VERDE_MATRIX if eh_eu else (0, 140, 60))
            pygame.draw.rect(tela, (8, 28, 12), rect_card, border_radius=10)
            pygame.draw.rect(tela, cor_borda, rect_card, 3, border_radius=10)

            av_id = jog.get("avatar", 1)
            if av_id in selecao_sprites:
                av_img = pygame.transform.scale(selecao_sprites[av_id], (96, 96))
                tela.blit(av_img, av_img.get_rect(center=(rect_card.centerx, rect_card.top + 68)))

            desenhar_texto(tela, jog["nome"][:16], rect_card.centerx, rect_card.top + 135, BRANCO, True, fonte)
            tags = []
            if eh_host:
                tags.append("HOST")
            if eh_eu:
                tags.append("VOCÊ")
            tag_txt = " | ".join(tags) if tags else "CONECTADO"
            tag_cor = AMARELO if eh_host else VERDE_MATRIX
            desenhar_texto(tela, f"[{tag_txt}]", rect_card.centerx, rect_card.top + 168, tag_cor, True, fonte_mono)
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
            ov = pygame.Surface(rect_av.size, pygame.SRCALPHA)
            ov.fill((30, 30, 30, 185))
            tela.blit(ov, rect_av)
            desenhar_texto(tela, "Uso", rect_av.centerx, rect_av.centery, CINZA, True, fonte_peao_nome)
        elif av_id == meu_avatar:
            pygame.draw.rect(tela, VERDE_MATRIX, rect_av, 3, border_radius=8)
        else:
            pygame.draw.rect(tela, (0, 80, 30), rect_av, 2, border_radius=8)

    qtd_atual = len(lobby_jogadores)
    cor_qtd = VERDE_MATRIX if qtd_atual >= 2 else AMARELO
    desenhar_texto(
        tela,
        f"Jogadores conectados: {qtd_atual}/{max_jogadores}  (mínimo 2 para iniciar)",
        largura // 2,
        530,
        cor_qtd,
        True,
        fonte,
    )
    # Rodapé de diagnóstico: confirma que cada aparelho tem ID distinto
    desenhar_texto(
        tela,
        f"seu id: {meu_player_id}  |  jogadores na sala: {', '.join(j['player_id'][-4:] for j in lobby_jogadores) or '-'}",
        largura // 2,
        552,
        (90, 120, 90),
        True,
        fonte_mono,
    )

    btn_y = 575
    btn_sair = pygame.Rect(start_x, btn_y, 240, 60)
    desenhar_botao(tela, "Sair da Sala", btn_sair.x, btn_sair.y, btn_sair.w, btn_sair.h, (55, 12, 12), (105, 22, 22), fonte_botao)
    rects["sair"] = btn_sair

    if papel == "host":
        btn_iniciar = pygame.Rect(painel.right - 390, btn_y, 390, 60)
        if qtd_atual >= 2:
            desenhar_botao(
                tela,
                "INICIAR PARTIDA",
                btn_iniciar.x,
                btn_iniciar.y,
                btn_iniciar.w,
                btn_iniciar.h,
                (10, 75, 20),
                (20, 130, 35),
                fonte_botao,
            )
            rects["iniciar"] = btn_iniciar
        else:
            pygame.draw.rect(tela, (35, 35, 35), btn_iniciar, border_radius=8)
            pygame.draw.rect(tela, (90, 90, 90), btn_iniciar, 2, border_radius=8)
            desenhar_texto(tela, "Aguardando 2º jogador...", btn_iniciar.centerx, btn_iniciar.centery, CINZA, True, fonte_botao)
    else:
        banner = pygame.Rect(painel.right - 450, btn_y, 450, 60)
        pygame.draw.rect(tela, (10, 25, 40), banner, border_radius=8)
        pygame.draw.rect(tela, (40, 120, 200), banner, 2, border_radius=8)
        desenhar_texto(tela, "Aguardando o Host iniciar...", banner.centerx, banner.centery, BRANCO, True, fonte_botao)

    return rects
