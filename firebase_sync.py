# firebase_sync.py — protocolo multiplayer (Lobby + partida Turn-Authoritative)

from __future__ import annotations

import asyncio
import json
import os
import random
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import jogo

FIREBASE_URL = os.environ.get(
    "FIREBASE_URL",
    "https://jogo-matrix-284c6-default-rtdb.firebaseio.com/",
).rstrip("/") + "/"
FIREBASE_API_KEY = os.environ.get("FIREBASE_API_KEY", "").strip()
ROOM_CODE_RE = re.compile(r"^[A-Z0-9]{4,6}$")
LOBBY_TIMEOUT_S = 25
SALA_TTL_S = 4 * 3600
TS = {".sv": "timestamp"}
_PLAYER_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
_ROOM_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

Hooks = dict[str, Optional[Callable[..., Any]]]


def _bytes_entropicos(n: int) -> bytes:
    """Entropia forte: secrets/os.urandom no desktop; crypto.getRandomValues no Pygbag/WASM."""
    n = max(1, int(n))
    try:
        import secrets

        return secrets.token_bytes(n)
    except Exception:
        pass
    try:
        return os.urandom(n)
    except Exception:
        pass
    if sys.platform == "emscripten":
        try:
            import platform

            raw = str(
                platform.window.eval(
                    "(function(n){var a=new Uint8Array(n);crypto.getRandomValues(a);"
                    "return Array.prototype.join.call(a,',');})(%d)" % n
                )
            )
            parts = [p for p in raw.split(",") if p != ""]
            if len(parts) >= n:
                return bytes(int(p) & 0xFF for p in parts[:n])
        except Exception:
            pass
    # Último recurso: mistura relógio (nunca usar só random do WASM sem seed)
    acc = bytearray()
    t = time.time_ns() if hasattr(time, "time_ns") else int(time.time() * 1e9)
    while len(acc) < n:
        t = (t * 6364136223846793005 + 1) & ((1 << 64) - 1)
        acc.extend(int(t).to_bytes(8, "little"))
    return bytes(acc[:n])


def inicializar_rng() -> None:
    """Re-semeia random do Python — no Pygbag o seed padrão é determinístico entre abas/devices."""
    blob = bytearray(_bytes_entropicos(32))
    if hasattr(time, "time_ns"):
        blob.extend(time.time_ns().to_bytes(8, "little"))
    else:
        blob.extend(int(time.time() * 1e9).to_bytes(8, "little"))
    blob.extend(os.getpid().to_bytes(4, "little", signed=False) if hasattr(os, "getpid") else b"\0\0\0\0")
    if sys.platform == "emscripten":
        try:
            import platform

            perf = float(platform.window.eval("performance.now()"))
            blob.extend(int(perf * 1000).to_bytes(8, "little", signed=False))
            href = str(platform.window.eval("location.href || ''"))
            blob.extend(href.encode("utf-8", errors="ignore")[:64])
        except Exception:
            pass
    random.seed(int.from_bytes(bytes(blob), "little") ^ time.time_ns() if hasattr(time, "time_ns") else int.from_bytes(bytes(blob), "little"))


def gerar_player_id() -> str:
    """ID único por sessão/dispositivo — NÃO usa random.choices (quebrado no WASM sem seed)."""
    raw = _bytes_entropicos(8)
    return "p_" + "".join(_PLAYER_ALPHABET[b % len(_PLAYER_ALPHABET)] for b in raw)


def gerar_codigo_sala(tamanho: int = 4) -> str:
    raw = _bytes_entropicos(tamanho)
    return "".join(_ROOM_ALPHABET[b % len(_ROOM_ALPHABET)] for b in raw)


def garantir_identidade_unica(forcar: bool = False) -> str:
    """Garante player_id criptográfico e RNG re-semeado (chamar no boot e antes de criar/entrar sala)."""
    inicializar_rng()
    if forcar or not session.meu_player_id or not re.fullmatch(r"p_[a-z0-9]{8}", session.meu_player_id):
        session.meu_player_id = gerar_player_id()
        if not session.meu_nome or session.meu_nome.startswith("Prog_"):
            session.meu_nome = f"Prog_{session.meu_player_id[-4:].upper()}"
    return session.meu_player_id


@dataclass
class OnlineSession:
    codigo_sala: str = ""
    papel: Optional[str] = None
    meu_player_id: str = ""
    meu_nome: str = ""
    meu_avatar: int = 1
    meu_idx: Optional[int] = None
    host_id: str = ""
    max_jogadores: int = 4
    lobby_jogadores: list = field(default_factory=list)
    vitorias: dict = field(default_factory=dict)
    eu_pronto: bool = False
    editando_nome: bool = False
    versao_partida: int = 0
    ultimo_ping_enviado: float = 0.0
    aviso_copia_ate: int = 0
    msg_rede: str = ""
    auth_id_token: str = ""
    auth_uid: str = ""
    auth_expira_em: float = 0.0
    tarefa_sync: Any = None
    _ping_visto: dict = field(default_factory=dict)
    _js_pronto: bool = False
    _req_id: int = 0
    _etag_sala: Optional[str] = None


session = OnlineSession()
inicializar_rng()
session.meu_player_id = gerar_player_id()
session.meu_nome = f"Prog_{session.meu_player_id[-4:].upper()}"

hooks: Hooks = {
    "get_estado": None,
    "set_estado": None,
    "on_entrar_partida": None,
    "on_voltar_lobby": None,
    "on_falha_pilula": None,
    "esta_animando_local": None,
    "iniciar_animacao_remota": None,
    "serializar_peoes": None,
}


_JS_HELPER = """
window.__fb = window.__fb || {};
window.__fbreq = function(id, url, method, body, extraHeaders) {
  var o = {method: method, headers: {}};
  if (extraHeaders) {
    Object.keys(extraHeaders).forEach(function(k){ o.headers[k] = extraHeaders[k]; });
  }
  if (body) { o.body = body; o.headers['Content-Type'] = 'application/json'; }
  fetch(url, o).then(function(r){
    var etag = r.headers.get('ETag') || '';
    return r.text().then(function(t){
      window.__fb[id] = {ok: true, text: t, status: r.status, etag: etag};
    });
  }).catch(function(e){ window.__fb[id] = {ok: false, text: String(e), status: 0, etag: ''}; });
};
"""


def validar_codigo_sala(codigo: str) -> bool:
    return bool(codigo and ROOM_CODE_RE.fullmatch(codigo))


def sanitizar_nome(nome, fallback="Programador") -> str:
    limpo = "".join(ch for ch in str(nome or "") if ch.isprintable()).strip()[:18]
    return limpo or fallback


def e_minha_vez() -> bool:
    if not session.codigo_sala:
        return True
    return session.meu_idx is not None and session.meu_idx == jogo.jogador_atual


def _erro_firebase(resp) -> bool:
    return isinstance(resp, dict) and "error" in resp and len(resp) == 1


def _auth_query() -> str:
    if session.auth_id_token:
        return f"?auth={session.auth_id_token}"
    return ""


def _sala_url(codigo: str, *parts: str) -> str:
    path = "/".join(("salas", codigo) + parts)
    return f"{FIREBASE_URL.rstrip('/')}/{path}.json{_auth_query()}"


def _http_sync(url, method, data, headers=None):
    import urllib.request

    body = json.dumps(data).encode("utf-8") if data is not None else None
    hdrs = {"Content-Type": "application/json"} if data is not None else {}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            etag = resp.headers.get("ETag")
            text = resp.read().decode("utf-8")
            return text, getattr(resp, "status", 200), etag
    except Exception as exc:
        # urllib.error.HTTPError carrega status/etag em falhas CAS (412)
        status = getattr(exc, "code", None)
        etag = None
        headers_obj = getattr(exc, "headers", None)
        if headers_obj is not None:
            etag = headers_obj.get("ETag")
        if status == 412:
            return None, 412, etag
        raise


# Testes podem substituir por um mock: async (url, method, data, timeout, headers) -> (payload, status, etag)
_test_override_http = None


async def firebase_http(url, method="GET", data=None, timeout=8.0, headers=None):
    """HTTP Firebase (desktop thread ou fetch JS no Pygbag). Retorna (payload, status, etag)."""
    if _test_override_http is not None:
        return await _test_override_http(url, method=method, data=data, timeout=timeout, headers=headers)
    base = FIREBASE_URL
    # Aceita URL com ou sem query ?auth=
    if not url.startswith(base.rstrip("/")):
        raise ValueError("URL fora do host Firebase configurado")
    headers = dict(headers or {})

    if sys.platform == "emscripten":
        import platform

        window = platform.window
        if not session._js_pronto:
            window.eval(_JS_HELPER)
            session._js_pronto = True
        session._req_id += 1
        rid = json.dumps(f"r{session._req_id}")
        body = json.dumps(data) if data is not None else ""
        window.eval(
            f"window.__fbreq({rid}, {json.dumps(url)}, {json.dumps(method)}, "
            f"{json.dumps(body)}, {json.dumps(headers)});"
        )
        t0 = time.time()
        while time.time() - t0 < timeout:
            await asyncio.sleep(0.1)
            raw = str(
                window.eval(
                    f"(window.__fb[{rid}] ? (window.__fb[{rid}].ok + '|' + window.__fb[{rid}].status + '|' "
                    f"+ (window.__fb[{rid}].etag||'') + '|' + window.__fb[{rid}].text) : '')"
                )
            )
            if raw and raw not in ("None", "undefined", "null"):
                window.eval(f"delete window.__fb[{rid}];")
                ok, _, rest = raw.partition("|")
                status_s, _, rest2 = rest.partition("|")
                etag, _, text = rest2.partition("|")
                status = int(status_s) if status_s.isdigit() else 0
                if ok != "true":
                    raise RuntimeError(text)
                payload = json.loads(text) if text and text != "null" else None
                return payload, status, etag or None
        raise TimeoutError("o Firebase não respondeu em %ds" % int(timeout))

    text, status, etag = await asyncio.wait_for(
        asyncio.to_thread(_http_sync, url, method, data, headers),
        timeout,
    )
    if status == 412:
        return None, 412, etag
    payload = json.loads(text) if text and text != "null" else None
    return payload, status, etag


async def garantir_auth_anonima() -> bool:
    """Firebase Anonymous Auth (REST). No-op se FIREBASE_API_KEY estiver vazio."""
    if not FIREBASE_API_KEY:
        return False
    agora = time.time()
    if session.auth_id_token and agora < session.auth_expira_em - 60:
        return True
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={FIREBASE_API_KEY}"
    try:
        if sys.platform == "emscripten":
            # Reusa helper JS contra host do Identity Toolkit
            import platform

            window = platform.window
            if not session._js_pronto:
                window.eval(_JS_HELPER)
                session._js_pronto = True
            session._req_id += 1
            rid = json.dumps(f"r{session._req_id}")
            body = json.dumps({"returnSecureToken": True})
            window.eval(
                f"window.__fbreq({rid}, {json.dumps(url)}, 'POST', {json.dumps(body)}, {{}});"
            )
            t0 = time.time()
            dados = None
            while time.time() - t0 < 8.0:
                await asyncio.sleep(0.1)
                raw = str(
                    window.eval(
                        f"(window.__fb[{rid}] ? (window.__fb[{rid}].ok + '|' + window.__fb[{rid}].text) : '')"
                    )
                )
                if raw and raw not in ("None", "undefined", "null"):
                    window.eval(f"delete window.__fb[{rid}];")
                    ok, _, text = raw.partition("|")
                    if ok != "true":
                        raise RuntimeError(text)
                    dados = json.loads(text) if text else None
                    break
            if dados is None:
                raise TimeoutError("auth timeout")
        else:
            text, status, _ = await asyncio.wait_for(
                asyncio.to_thread(_http_sync, url, "POST", {"returnSecureToken": True}, None),
                8.0,
            )
            if status and status >= 400:
                return False
            dados = json.loads(text) if text else None
        if not isinstance(dados, dict) or "idToken" not in dados:
            return False
        session.auth_id_token = dados["idToken"]
        session.auth_uid = dados.get("localId", "")
        expires = int(dados.get("expiresIn", "3600"))
        session.auth_expira_em = time.time() + expires
        return True
    except Exception as exc:
        session.msg_rede = f"Auth anônima indisponível: {exc}"
        return False


def _as_epoch(value, fallback=0.0) -> float:
    """Converte timestamp RTDB (número ou sentinel {'.sv':'timestamp'}) para epoch local."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict) and value.get(".sv") == "timestamp":
        return float(time.time())
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(fallback)


def extrair_jogadores_ativos(jogadores_dict, agora=None):
    if not isinstance(jogadores_dict, dict):
        return []
    agora = time.time()
    ativos = []
    for pid, info in jogadores_dict.items():
        if not isinstance(info, dict):
            continue
        ping = info.get("ultimo_ping")
        if isinstance(ping, dict) and ping.get(".sv") == "timestamp":
            ping = agora
        visto = session._ping_visto.get(pid)
        if visto is None or visto[0] != ping:
            visto = (ping, agora)
            session._ping_visto[pid] = visto
        if pid == session.meu_player_id or (agora - visto[1]) <= LOBBY_TIMEOUT_S:
            ativos.append(
                {
                    "player_id": pid,
                    "nome": sanitizar_nome(info.get("nome"), f"Prog_{pid[-4:].upper()}"),
                    "avatar": int(info.get("avatar", 1)) if str(info.get("avatar", "")).isdigit() else 1,
                    "ordem": int(info.get("ordem", 0)),
                    "conectado_em": _as_epoch(info.get("conectado_em")),
                    "ultimo_ping": ping,
                    "pronto": bool(info.get("pronto")),
                }
            )
    ativos.sort(key=lambda j: (j["ordem"], j["conectado_em"], j["player_id"]))
    return ativos


def escolher_avatar_livre(ativos, preferido=None) -> int:
    usados = {j["avatar"] for j in ativos if j["player_id"] != session.meu_player_id}
    if preferido in (1, 2, 3, 4) and preferido not in usados:
        return preferido
    for av in (1, 2, 3, 4):
        if av not in usados:
            return av
    return 1


def serializar_peoes_padrao():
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


def _serializar_peoes():
    fn = hooks.get("serializar_peoes")
    return fn() if callable(fn) else serializar_peoes_padrao()


def _vitorias_norm(raw) -> dict:
    out = {}
    if not isinstance(raw, dict):
        return out
    for k, v in raw.items():
        try:
            out[str(k)] = int(v)
        except (TypeError, ValueError):
            continue
    return out


URL_PUBLICA_PADRAO = "https://queiroz-will.github.io/JOGO-DA-VIDA---A-MATRIX/"


def url_da_sala(codigo: str) -> str:
    base = os.environ.get("PUBLIC_GAME_URL", "").strip()
    if sys.platform == "emscripten":
        try:
            import platform
            loc = platform.window.location
            base = f"{loc.origin}{loc.pathname}"
        except Exception:
            base = base or URL_PUBLICA_PADRAO
    if not base:
        base = URL_PUBLICA_PADRAO
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}sala={codigo}"


def codigo_da_url() -> str:
    if sys.platform != "emscripten":
        return ""
    try:
        import platform
        search = str(platform.window.location.search or "")
    except Exception:
        return ""
    achado = re.search(r"[?&]sala=([A-Za-z0-9]{4,6})", search)
    return achado.group(1).upper() if achado else ""


def limpar_estado_online_local(extra_reset: Optional[Callable] = None):
    session.codigo_sala = ""
    session.papel = None
    session.meu_idx = None
    session.host_id = ""
    session.lobby_jogadores = []
    session.vitorias = {}
    session.eu_pronto = False
    session.editando_nome = False
    session.versao_partida = 0
    session.msg_rede = ""
    session._etag_sala = None
    if callable(extra_reset):
        extra_reset()


async def _get_sala(codigo: str):
    payload, status, etag = await firebase_http(_sala_url(codigo), method="GET", headers={"X-Firebase-ETag": "true"})
    if etag:
        session._etag_sala = etag
    return payload, status


async def sala_expirada(dados: dict) -> bool:
    if not isinstance(dados, dict):
        return False
    agora = int(time.time())
    expira = dados.get("expira_em")
    if isinstance(expira, (int, float)) and agora > int(expira):
        return True
    criado = dados.get("criado_em")
    if isinstance(criado, (int, float)) and agora - int(criado) > SALA_TTL_S:
        return True
    return False


async def limpar_sala_se_orfa(codigo: str, dados: Optional[dict] = None) -> bool:
    """Remove sala expirada ou sem jogadores ativos."""
    if not validar_codigo_sala(codigo):
        return False
    try:
        if dados is None:
            dados, _ = await _get_sala(codigo)
        if not isinstance(dados, dict):
            return False
        ativos = extrair_jogadores_ativos(dados.get("jogadores"))
        if await sala_expirada(dados) or not ativos:
            await firebase_http(_sala_url(codigo), method="DELETE")
            return True
    except Exception:
        return False
    return False


async def firebase_criar_sala(codigo: str) -> bool:
    garantir_identidade_unica()
    await garantir_auth_anonima()
    if not validar_codigo_sala(codigo):
        session.msg_rede = "Código de sala inválido."
        return False
    try:
        existentes, _ = await _get_sala(codigo)
        if isinstance(existentes, dict):
            if not await sala_expirada(existentes) and existentes.get("estado_jogo") == "lobby":
                ativos = extrair_jogadores_ativos(existentes.get("jogadores"))
                if ativos:
                    session.msg_rede = "Código já em uso. Tente outro."
                    return False
            await firebase_http(_sala_url(codigo), method="DELETE")
    except Exception:
        pass

    agora = int(time.time())
    session.codigo_sala = codigo
    session.papel = "host"
    session.host_id = session.meu_player_id
    session.meu_avatar = 1
    session.max_jogadores = 4
    session.versao_partida = 0
    session.vitorias = {}
    session.eu_pronto = False
    session.ultimo_ping_enviado = float(agora)
    meu_no = {
        "nome": sanitizar_nome(session.meu_nome),
        "avatar": session.meu_avatar,
        "ordem": 0,
        "conectado_em": agora,
        "ultimo_ping": agora,
        "pronto": False,
    }
    session.lobby_jogadores = [{"player_id": session.meu_player_id, **meu_no}]
    session.msg_rede = "Criando sala online..."
    dados = {
        "criado_em": agora,
        "expira_em": agora + SALA_TTL_S,
        "host_id": session.meu_player_id,
        "max_jogadores": session.max_jogadores,
        "estado_jogo": "lobby",
        "versao": 0,
        "vitorias": {},
        "jogadores": {session.meu_player_id: {**meu_no, "conectado_em": TS, "ultimo_ping": TS}},
    }
    try:
        resp, _, etag = await firebase_http(_sala_url(codigo), method="PUT", data=dados)
        if etag:
            session._etag_sala = etag
        if _erro_firebase(resp):
            session.msg_rede = f"Firebase recusou: {resp['error']} (veja as regras do banco)"
            return False
        session.msg_rede = ""
        return True
    except Exception as e:
        session.msg_rede = f"Falha ao criar sala online: {e}"
        print(session.msg_rede)
        return False


async def firebase_entrar_sala(codigo: str) -> bool:
    garantir_identidade_unica()
    await garantir_auth_anonima()
    codigo = codigo.strip().upper()
    if not validar_codigo_sala(codigo):
        session.msg_rede = "Código inválido (use 4 a 6 letras/números)."
        return False
    session.msg_rede = "Conectando..."
    try:
        dados, _ = await _get_sala(codigo)
        if _erro_firebase(dados):
            session.msg_rede = f"Firebase recusou: {dados['error']} (veja as regras do banco)"
            return False
        if not isinstance(dados, dict) or "estado_jogo" not in dados:
            session.msg_rede = "Sala não encontrada."
            return False
        if await sala_expirada(dados):
            await firebase_http(_sala_url(codigo), method="DELETE")
            session.msg_rede = "Sala expirada."
            return False
        if dados.get("estado_jogo") != "lobby":
            session.msg_rede = "Esta partida já começou!"
            return False
        agora = int(time.time())
        ativos = extrair_jogadores_ativos(dados.get("jogadores"), agora)
        max_j = int(dados.get("max_jogadores", 4))
        ja_na_sala = any(j["player_id"] == session.meu_player_id for j in ativos)
        if not ja_na_sala and len(ativos) >= max_j:
            session.msg_rede = f"Sala cheia ({max_j}/{max_j} jogadores)."
            return False
        avatar = escolher_avatar_livre(ativos, session.meu_avatar)
        ordem = max((j["ordem"] for j in ativos), default=-1) + 1
        meu_no = {
            "nome": sanitizar_nome(session.meu_nome),
            "avatar": avatar,
            "ordem": ordem,
            "conectado_em": agora,
            "ultimo_ping": agora,
            "pronto": False,
        }
        resp, _, _ = await firebase_http(
            _sala_url(codigo, "jogadores", session.meu_player_id),
            method="PUT",
            data={**meu_no, "conectado_em": TS, "ultimo_ping": TS},
        )
        if _erro_firebase(resp):
            session.msg_rede = f"Firebase recusou: {resp['error']}"
            return False
        session.codigo_sala = codigo
        session.host_id = dados.get("host_id", "")
        session.papel = "host" if session.host_id == session.meu_player_id else "cliente"
        session.meu_avatar = avatar
        session.max_jogadores = max_j
        session.versao_partida = int(dados.get("versao", 0))
        session.vitorias = _vitorias_norm(dados.get("vitorias"))
        session.eu_pronto = False
        session.ultimo_ping_enviado = float(agora)
        ativos = [j for j in ativos if j["player_id"] != session.meu_player_id]
        ativos.append({"player_id": session.meu_player_id, **meu_no})
        ativos.sort(key=lambda j: (j["ordem"], j["conectado_em"], j["player_id"]))
        session.lobby_jogadores = ativos
        session.msg_rede = ""
        return True
    except Exception as e:
        session.msg_rede = f"Erro de conexão: {e}"
        print(session.msg_rede)
        return False


async def firebase_atualizar_perfil_lobby():
    if not validar_codigo_sala(session.codigo_sala):
        return
    await garantir_auth_anonima()
    agora = int(time.time())
    session.ultimo_ping_enviado = float(agora)
    payload = {
        "nome": sanitizar_nome(session.meu_nome),
        "avatar": session.meu_avatar,
        "ultimo_ping": TS,
    }
    try:
        await firebase_http(
            _sala_url(session.codigo_sala, "jogadores", session.meu_player_id),
            method="PATCH",
            data=payload,
        )
        for j in session.lobby_jogadores:
            if j["player_id"] == session.meu_player_id:
                j["nome"] = payload["nome"]
                j["avatar"] = payload["avatar"]
                j["ultimo_ping"] = agora
        session.msg_rede = ""
    except Exception as e:
        session.msg_rede = f"Erro ao atualizar perfil: {e}"


async def firebase_definir_pronto(pronto: bool):
    session.eu_pronto = bool(pronto)
    for j in session.lobby_jogadores:
        if j["player_id"] == session.meu_player_id:
            j["pronto"] = session.eu_pronto
    if not validar_codigo_sala(session.codigo_sala):
        return
    await garantir_auth_anonima()
    try:
        await firebase_http(
            _sala_url(session.codigo_sala, "jogadores", session.meu_player_id),
            method="PATCH",
            data={"pronto": session.eu_pronto},
        )
    except Exception as e:
        session.msg_rede = f"Erro ao marcar pronto: {e}"


async def firebase_iniciar_partida_lobby() -> bool:
    if not validar_codigo_sala(session.codigo_sala) or session.papel != "host":
        return False
    if len(session.lobby_jogadores) < 2:
        session.msg_rede = "É preciso pelo menos 2 jogadores no lobby para iniciar!"
        return False
    if not all(j.get("pronto") for j in session.lobby_jogadores):
        session.msg_rede = "Todos precisam apertar Pronto."
        return False
    session.msg_rede = "Iniciando partida..."
    usados = set()
    lista_inicial = []
    for j in session.lobby_jogadores[: session.max_jogadores]:
        av = j.get("avatar", 1)
        if av not in (1, 2, 3, 4) or av in usados:
            av = next((a for a in (1, 2, 3, 4) if a not in usados), 1)
        usados.add(av)
        lista_inicial.append(
            {
                "player_id": j["player_id"],
                "nome": j["nome"],
                "personagem_id": av,
                "pos": 0,
                "pos_anterior": 0,
                "buff_ativo": False,
                "ignorar_proxima_negativa": False,
            }
        )
    try:
        ok = await publicar_estado_cas(
            lambda nova_versao: {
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
        )
        if not ok:
            return False
        payload = {
            "estado_jogo": "jogando",
            "versao": session.versao_partida,
            "partida": {
                "turno": 0,
                "peoes": lista_inicial,
                "evento": None,
                "pilula": {"ativa": False, "jogador_idx": None, "opcoes": {}, "resultado": None},
                "vencedor_idx": None,
            },
        }
        session.msg_rede = ""
        on_entrar = hooks.get("on_entrar_partida")
        if callable(on_entrar):
            on_entrar(payload)
        return True
    except Exception as e:
        session.msg_rede = f"Erro ao iniciar partida: {e}"
        return False


async def firebase_sync_lobby():
    if not validar_codigo_sala(session.codigo_sala):
        return
    await garantir_auth_anonima()
    try:
        agora = time.time()
        if agora - session.ultimo_ping_enviado >= 4.0:
            session.ultimo_ping_enviado = agora
            await firebase_http(
                _sala_url(session.codigo_sala, "jogadores", session.meu_player_id),
                method="PATCH",
                data={"ultimo_ping": TS},
            )
        dados, _ = await _get_sala(session.codigo_sala)
        if not isinstance(dados, dict):
            return
        if await sala_expirada(dados):
            await firebase_http(_sala_url(session.codigo_sala), method="DELETE")
            session.msg_rede = "Sala expirada."
            limpar_estado_online_local(hooks.get("extra_reset_local"))
            set_estado = hooks.get("set_estado")
            if callable(set_estado):
                set_estado("salas_menu")
            return
        ativos = extrair_jogadores_ativos(dados.get("jogadores"), agora)
        session.lobby_jogadores = ativos
        session.vitorias = _vitorias_norm(dados.get("vitorias"))
        for j in ativos:
            if j["player_id"] == session.meu_player_id:
                session.eu_pronto = bool(j.get("pronto"))
        host_remoto = dados.get("host_id", "")
        if ativos and not any(j["player_id"] == host_remoto for j in ativos):
            novo_host = ativos[0]["player_id"]
            host_remoto = novo_host
            if novo_host == session.meu_player_id:
                await firebase_http(_sala_url(session.codigo_sala), method="PATCH", data={"host_id": session.meu_player_id})
        session.host_id = host_remoto
        session.papel = "host" if session.host_id == session.meu_player_id else "cliente"
        session.msg_rede = ""
        get_estado = hooks.get("get_estado")
        estado_atual = get_estado() if callable(get_estado) else None
        if dados.get("estado_jogo") == "jogando" and estado_atual == "lobby":
            on_entrar = hooks.get("on_entrar_partida")
            if callable(on_entrar):
                on_entrar(dados)
    except Exception as e:
        session.msg_rede = f"Sem conexão com o lobby: {e}"


async def firebase_sair_sala(extra_reset: Optional[Callable] = None):
    codigo = session.codigo_sala
    era_host = session.papel == "host"
    restantes = [j for j in session.lobby_jogadores if j["player_id"] != session.meu_player_id]
    limpar_estado_online_local(extra_reset)
    if not validar_codigo_sala(codigo):
        return
    try:
        await garantir_auth_anonima()
        await firebase_http(_sala_url(codigo, "jogadores", session.meu_player_id), method="DELETE")
        if era_host and restantes:
            await firebase_http(_sala_url(codigo), method="PATCH", data={"host_id": restantes[0]["player_id"]})
        elif not restantes:
            await firebase_http(_sala_url(codigo), method="DELETE")
    except Exception:
        pass


async def publicar_estado_cas(payload_builder: Callable[[int], dict], tentativas: int = 3) -> bool:
    """CAS: lê versão remota (+ ETag) e só publica se ninguém avançou a versão."""
    if not validar_codigo_sala(session.codigo_sala):
        return False
    await garantir_auth_anonima()
    for _ in range(tentativas):
        dados, _ = await _get_sala(session.codigo_sala)
        if isinstance(dados, dict):
            remota = int(dados.get("versao", 0))
            if remota > session.versao_partida:
                aplicar_snapshot_partida(dados)
                session.msg_rede = "Estado remoto mais novo; jogada re-sincronizada."
                return False
            base = remota
        else:
            base = session.versao_partida
        nova = base + 1
        payload = payload_builder(nova)
        headers = {}
        if session._etag_sala:
            headers["if-match"] = session._etag_sala
        resp, status, etag = await firebase_http(
            _sala_url(session.codigo_sala),
            method="PATCH",
            data=payload,
            headers=headers or None,
        )
        if status == 412:
            continue
        if _erro_firebase(resp):
            session.msg_rede = f"Erro ao sincronizar: {resp['error']}"
            return False
        if etag:
            session._etag_sala = etag
        session.versao_partida = nova
        return True
    session.msg_rede = "Conflito de versão; tente novamente."
    return False


def firebase_publicar_estado_partida(estado_jogo_override="jogando", evento=None, pilula=None, vencedor_idx=None):
    if not validar_codigo_sala(session.codigo_sala):
        return

    vitorias_envio = None
    if estado_jogo_override == "fim" and isinstance(vencedor_idx, int) and 0 <= vencedor_idx < len(jogo.peoes):
        pid = jogo.peoes[vencedor_idx].get("player_id")
        if pid:
            session.vitorias[str(pid)] = int(session.vitorias.get(str(pid), 0)) + 1
            vitorias_envio = dict(session.vitorias)

    def builder(nova_versao: int):
        payload = {
            "estado_jogo": estado_jogo_override,
            "versao": nova_versao,
            "num_jogadores": len(jogo.peoes),
            "partida": {
                "turno": jogo.jogador_atual,
                "peoes": _serializar_peoes(),
                "evento": evento,
                "pilula": pilula or {"ativa": False, "jogador_idx": None, "opcoes": {}, "resultado": None},
                "vencedor_idx": vencedor_idx,
            },
        }
        if vitorias_envio is not None:
            payload["vitorias"] = vitorias_envio
        return payload

    async def _enviar():
        try:
            ok = await publicar_estado_cas(builder)
            if ok:
                session.msg_rede = ""
        except Exception as e:
            session.msg_rede = f"Erro ao sincronizar jogada: {e}"

    session.tarefa_sync = asyncio.create_task(_enviar())


async def firebase_voltar_ao_lobby_online():
    if not validar_codigo_sala(session.codigo_sala) or session.papel != "host":
        return
    try:
        ok = await publicar_estado_cas(
            lambda nova: {"estado_jogo": "lobby", "versao": nova, "partida": None}
        )
        if not ok:
            return
        session.eu_pronto = False
        for j in session.lobby_jogadores:
            j["pronto"] = False
            await firebase_http(
                _sala_url(session.codigo_sala, "jogadores", j["player_id"]),
                method="PATCH",
                data={"pronto": False},
            )
        jogo.resetar_partida()
        on_voltar = hooks.get("on_voltar_lobby")
        if callable(on_voltar):
            on_voltar()
        else:
            set_estado = hooks.get("set_estado")
            if callable(set_estado):
                set_estado("lobby")
        session.msg_rede = ""
    except Exception as e:
        session.msg_rede = f"Erro ao retornar ao lobby: {e}"


def aplicar_snapshot_partida(dados: dict):
    estado_remoto = dados.get("estado_jogo")
    versao_remota = int(dados.get("versao", 0))
    if versao_remota <= session.versao_partida:
        return
    if estado_remoto == "lobby":
        session.versao_partida = versao_remota
        session.vitorias = _vitorias_norm(dados.get("vitorias"))
        session.eu_pronto = False
        for j in session.lobby_jogadores:
            j["pronto"] = False
        jogo.resetar_partida()
        set_estado = hooks.get("set_estado")
        if callable(set_estado):
            set_estado("lobby")

        async def _zerar_pronto():
            try:
                await firebase_http(
                    _sala_url(session.codigo_sala, "jogadores", session.meu_player_id),
                    method="PATCH",
                    data={"pronto": False},
                )
            except Exception:
                pass

        if validar_codigo_sala(session.codigo_sala):
            asyncio.create_task(_zerar_pronto())
        return
    partida = dados.get("partida")
    if not isinstance(partida, dict):
        return
    session.versao_partida = versao_remota
    peoes_remotos = partida.get("peoes") or []
    if len(peoes_remotos) != len(jogo.peoes) and peoes_remotos:
        jogo.criar_jogadores_online(peoes_remotos)
        session.meu_idx = next(
            (i for i, p in enumerate(jogo.peoes) if p.get("player_id") == session.meu_player_id),
            session.meu_idx,
        )
    else:
        for i, p_dados in enumerate(peoes_remotos):
            if i >= len(jogo.peoes) or not isinstance(p_dados, dict):
                continue
            alvo = max(0, min(jogo.NUM_CASAS - 1, int(p_dados.get("pos", 0))))
            atual = jogo.peoes[i]["pos"]
            jogo.peoes[i]["pos_anterior"] = int(p_dados.get("pos_anterior", 0))
            jogo.peoes[i]["nome"] = str(p_dados.get("nome", jogo.peoes[i]["nome"]))[:18]
            jogo.peoes[i]["personagem_id"] = p_dados.get("personagem_id")
            jogo.peoes[i]["buff_ativo"] = bool(p_dados.get("buff_ativo", False))
            jogo.peoes[i]["ignorar_proxima_negativa"] = bool(p_dados.get("ignorar_proxima_negativa", False))
            eh_remoto = session.meu_idx is None or i != session.meu_idx
            iniciar = hooks.get("iniciar_animacao_remota")
            if eh_remoto and alvo != atual and callable(iniciar):
                iniciar(i, alvo)
            else:
                jogo.peoes[i]["pos"] = alvo

    if jogo.peoes:
        jogo.jogador_atual = int(partida.get("turno", 0)) % len(jogo.peoes)

    evento = partida.get("evento")
    if isinstance(evento, dict) and evento.get("tipo") == "movimento":
        p_idx = evento.get("peao_idx")
        destino = evento.get("destino")
        iniciar = hooks.get("iniciar_animacao_remota")
        if (
            isinstance(p_idx, int)
            and isinstance(destino, int)
            and (session.meu_idx is None or p_idx != session.meu_idx)
            and callable(iniciar)
        ):
            iniciar(p_idx, max(0, min(jogo.NUM_CASAS - 1, destino)))

    if isinstance(evento, dict) and evento.get("aguardando_carta"):
        jogo.mensagem_carta = evento.get("mensagem_carta")
        jogo.personagem_carta = evento.get("personagem_carta")
        jogo.aguardando_carta = True
    elif not (isinstance(evento, dict) and evento.get("tipo") == "movimento"):
        jogo.mensagem_carta = None
        jogo.personagem_carta = None
        jogo.aguardando_carta = False

    pilula = partida.get("pilula") or {}
    vencedor_idx = partida.get("vencedor_idx")
    set_estado = hooks.get("set_estado")
    get_estado = hooks.get("get_estado")
    estado_atual = get_estado() if callable(get_estado) else None

    if estado_remoto == "fim" or vencedor_idx is not None:
        on_fim = hooks.get("on_fim")
        if callable(on_fim):
            on_fim(vencedor_idx)
        elif callable(set_estado):
            set_estado("fim")
    elif pilula.get("ativa"):
        on_pilula = hooks.get("on_pilula_final")
        if callable(on_pilula):
            on_pilula(pilula)
        elif callable(set_estado):
            set_estado("pilula_final")
    else:
        if pilula.get("resultado") == "falha":
            on_falha = hooks.get("on_falha_pilula")
            if callable(on_falha):
                on_falha(pilula.get("jogador_idx"))
        if estado_atual in ("pilula_final", "pilula_falha") and callable(set_estado):
            set_estado("jogo")


async def firebase_sync_partida():
    if not validar_codigo_sala(session.codigo_sala):
        return
    esta_anim = hooks.get("esta_animando_local")
    if e_minha_vez() and callable(esta_anim) and esta_anim():
        return
    try:
        await garantir_auth_anonima()
        dados, _ = await _get_sala(session.codigo_sala)
        if isinstance(dados, dict):
            aplicar_snapshot_partida(dados)
        if session.msg_rede.startswith("Sem conexão"):
            session.msg_rede = ""
    except Exception as e:
        session.msg_rede = f"Sem conexão com a sala: {e}"
