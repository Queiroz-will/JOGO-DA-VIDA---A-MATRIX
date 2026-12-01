# Multiplayer Online, Lobby e Firebase

## Como Funciona o Lobby (Estilo Among Us)

1. **Criar Sala (Host)**: gera um código de 4 caracteres com entropia forte (`secrets` / `crypto.getRandomValues` no navegador), cria `/salas/{codigo}` com `estado_jogo: "lobby"` e leva o Host direto para a tela de **Lobby**.
2. **Entrar em Sala (Cliente)**: valida o formato do código (`^[A-Z0-9]{4,6}$`), verifica se a sala existe, se ainda está em `"lobby"` e se há vaga (máximo 4 jogadores). Se aprovado, grava seu perfil em `/salas/{codigo}/jogadores/{meu_player_id}` e entra no **Lobby**.
3. **Identidade por aparelho**: `meu_player_id` (`p_` + 8 chars) é gerado com entropia criptográfica e o `random` do Python é re-semeado no boot. No Pygbag/WASM o seed padrão é determinístico — sem essa correção, PC e celular podiam gerar o **mesmo** id e um sobrescrevia o outro no Firebase.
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

## Sincronização da Partida (Turn-Authoritative + CAS)

Durante o jogo (`JOGO`, `PILULA_FINAL`, `PILULA_FALHA`, `FIM`):

- Apenas o jogador da vez (`meu_idx == jogo.jogador_atual`) pode jogar o dado, dispensar a carta ou escolher a pílula final.
- No início do movimento, o jogador da vez publica um evento `tipo: "movimento"` (destino/dado) para os espectadores iniciarem a animação casa a casa (sem teleporte).
- Nos demais marcos (carta, fim do movimento, pílula, falha, vitória) publica `PATCH` em `/salas/{codigo}.json`.
- **Versão:** antes do `PATCH`, o cliente lê a `versao` remota e só grava se ninguém avançou. O Firebase não aceita `if-match` em `PATCH`, então a trava é o número `versao`. Se a remota estiver maior, reaplica o snapshot e aborta a escrita.
- Espectadores fazem polling (~1 s) e aplicam snapshot quando `versao_remota > versao_local`, interpolando peões remotos.

## Auth anônima, TTL e limpeza

- Defina `FIREBASE_API_KEY` (env) para habilitar Anonymous Auth via Identity Toolkit; o token é enviado como `?auth=` nas requisições RTDB.
- Toda sala grava `expira_em` (`criado_em + 4h`). Lobby sync e entrada removem salas expiradas; ao sair o último jogador a sala é apagada.
- Regras versionadas no repositório: [`database.rules.json`](../database.rules.json).

---

## Estrutura no Firebase Realtime Database

```json
{
  "salas": {
    "ABCD": {
      "criado_em": 1764549000,
      "expira_em": 1764563400,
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

Publique o arquivo [`database.rules.json`](../database.rules.json) no console do Firebase (Realtime Database → Rules).

Com `FIREBASE_API_KEY` configurada, o cliente obtém Auth anônima automaticamente. Para amarrar `player_id` ao `auth.uid` em produção, alinhe o gerador de ID ao `localId` do Identity Toolkit e restrinja writes de `/jogadores/$pid` com `auth != null && $pid === 'p_' + auth.uid` (ou equivalente).
