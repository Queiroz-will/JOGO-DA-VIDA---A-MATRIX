# Multiplayer Online, Lobby e Firebase

## Como Funciona o Lobby (Estilo Among Us)

1. **Criar Sala (Host)**: gera um código de 4 caracteres alfanuméricos, cria `/salas/{codigo}` com `estado_jogo: "lobby"` e leva o Host direto para a tela de **Lobby**.
2. **Entrar em Sala (Cliente)**: valida o formato do código (`^[A-Z0-9]{4,6}$`), verifica se a sala existe, se ainda está em `"lobby"` e se há vaga (máximo 4 jogadores). Se aprovado, grava seu perfil em `/salas/{codigo}/jogadores/{meu_player_id}` e entra no **Lobby**.
3. **Personalização no Lobby**:
   - Cada jogador edita apenas o **próprio nome** e escolhe o **próprio avatar** (`1..4`).
   - Avatares escolhidos por outros jogadores ficam bloqueados em tempo real.
   - Botão **Copiar** copia o código da sala para a área de transferência.
4. **Início da Partida**:
   - Somente o **Host** tem o botão **`INICIAR PARTIDA`**.
   - O botão permanece **bloqueado enquanto houver menos de 2 jogadores** na sala.
   - Quando o Host inicia, `estado_jogo` muda para `"jogando"` e o nó `partida` é criado; todos os clientes no lobby detectam a mudança no sync (~800 ms) e entram juntos na partida.
5. **Desconexão e Promoção de Host**:
   - Cada cliente envia heartbeat (`ultimo_ping`) a cada ~4 segundos no lobby; jogadores sem ping por mais de 25 s deixam de ocupar vaga.
   - Se o Host sair do lobby, o próximo jogador conectado é promovido automaticamente a Host.

---

## Sincronização da Partida (Turn-Authoritative)

Durante o jogo (`JOGO`, `PILULA_FINAL`, `PILULA_FALHA`, `FIM`):

- Apenas o jogador da vez (`meu_idx == jogo.jogador_atual`) pode jogar o dado, dispensar a carta ou escolher a pílula final.
- A cada marco da jogada (carta sorteada, fim do movimento, troca de turno, pílula final, falha ou vitória), o jogador da vez publica um `PATCH` em `/salas/{codigo}.json` incrementando `versao`.
- Os demais jogadores fazem polling (`GET`) a cada ~1 segundo e aplicam o snapshot sempre que `versao_remota > versao_partida_local`, mantendo posições, cartas na tela, pílula final e tela de vitória sincronizados em todos os dispositivos.

---

## Estrutura no Firebase Realtime Database

```json
{
  "salas": {
    "ABCD": {
      "criado_em": 1764549000,
      "host_id": "p_ab12cd34",
      "max_jogadores": 4,
      "estado_jogo": "lobby",
      "versao": 0,
      "jogadores": {
        "p_ab12cd34": {
          "nome": "Will",
          "avatar": 1,
          "ordem": 0,
          "conectado_em": 1764549000,
          "ultimo_ping": 1764549015
        }
      },
      "partida": {
        "turno": 0,
        "peoes": [],
        "evento": null,
        "pilula": { "ativa": false, "jogador_idx": null, "opcoes": {}, "resultado": null },
        "vencedor_idx": null
      }
    }
  }
}
```

---

## Regras Recomendadas no Console do Firebase RTDB

Para evitar expiração do "modo teste" e restringir escrita/leitura apenas ao nó `/salas/$codigo` com validação básica:

```json
{
  "rules": {
    ".read": false,
    ".write": false,
    "salas": {
      "$codigo": {
        ".read": "$codigo.matches(/^[A-Z0-9]{4,6}$/)",
        ".write": "$codigo.matches(/^[A-Z0-9]{4,6}$/)",
        "max_jogadores": {
          ".validate": "newData.isNumber() && newData.val() >= 2 && newData.val() <= 4"
        },
        "estado_jogo": {
          ".validate": "newData.isString() && (newData.val() === 'lobby' || newData.val() === 'jogando' || newData.val() === 'fim')"
        },
        "jogadores": {
          "$pid": {
            "nome": { ".validate": "newData.isString() && newData.val().length <= 18" },
            "avatar": { ".validate": "newData.isNumber() && newData.val() >= 1 && newData.val() <= 4" }
          }
        }
      }
    }
  }
}
```

> **Nota de segurança:** Para exposição pública em larga escala, recomenda-se adicionar Firebase Auth anônimo e vincular `$pid === auth.uid` nas regras acima.
