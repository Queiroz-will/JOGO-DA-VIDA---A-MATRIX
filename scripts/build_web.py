#!/usr/bin/env python3
"""Gera a build web (Pygbag) em build/web/ a partir de uma cópia limpa.

Por que usar staging temporário?
O Pygbag 0.9.3 empacota subpastas de diretórios locais (como .venv/, docs/, scripts/).
Copiar apenas os arquivos de runtime garante um pacote enxuto (~15 MB) e reproduzível
tanto no Linux quanto no Windows.
"""

from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "jogo-da-vida---a-matrix"
RUNTIME_FILES = [
    "main.py",
    "jogo.py",
    "utils.py",
    "firebase_sync.py",
    "lobby_ui.py",
    "ui_shell.py",
    "README.md",
]
OUTPUT_FILES = [
    "index.html",
    "favicon.png",
    f"{APP_NAME}.apk",
    f"{APP_NAME}.tar.gz",
]


MATRIX_LOADER_CSS = """
<style id="matrix-loader-theme">
  html, body {
    background: #000 !important;
    color: #00ff46 !important;
    font-family: Consolas, "Courier New", monospace !important;
  }
  #infobox {
    background: rgba(0, 24, 10, 0.92) !important;
    color: #7CFFB2 !important;
    border: 1px solid #00ff46 !important;
    border-radius: 6px !important;
    box-shadow: 0 0 24px rgba(0, 255, 70, 0.35) !important;
    padding: 18px 28px !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
  }
</style>
"""


def _estilizar_index_web(index_path: Path) -> None:
    """Troca o loading ciano padrão do Pygbag por tema Matrix preto/verde."""
    if not index_path.exists():
        return
    html = index_path.read_text(encoding="utf-8", errors="ignore")
    html = html.replace('platform.document.body.style.background = "#7f7f7f"',
                        'platform.document.body.style.background = "#000000"')
    html = html.replace(
        "Loading, please wait ...",
        "Entrando na Matrix...<br><small>o primeiro acesso pode levar um minuto</small>",
    )
    if 'id="matrix-loader-theme"' not in html:
        if "</head>" in html:
            html = html.replace("</head>", MATRIX_LOADER_CSS + "\n</head>", 1)
        else:
            html = MATRIX_LOADER_CSS + html
    index_path.write_text(html, encoding="utf-8")


def main() -> int:
    build_web_dir = ROOT / "build" / "web"
    web_cache_dir = ROOT / "build" / "web-cache"
    build_web_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="matrix_web_build_") as tmp:
        stage = Path(tmp) / APP_NAME
        stage.mkdir(parents=True, exist_ok=True)

        for fname in RUNTIME_FILES:
            src = ROOT / fname
            if src.exists():
                shutil.copy2(src, stage / fname)

        shutil.copytree(ROOT / "assets", stage / "assets")
        if (ROOT / "qrcode").is_dir():
            shutil.copytree(
                ROOT / "qrcode",
                stage / "qrcode",
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )

        if web_cache_dir.exists():
            shutil.copytree(web_cache_dir, stage / "build" / "web-cache")

        cmd = [sys.executable, "-m", "pygbag", "--build", str(stage)]
        print(f"[build_web] Executando: {' '.join(cmd)}")
        result = subprocess.run(cmd, check=False)
        if result.returncode != 0:
            print(f"[build_web] ERRO: pygbag saiu com código {result.returncode}", file=sys.stderr)
            return result.returncode

        stage_out = stage / "build" / "web"
        for out_name in OUTPUT_FILES:
            src = stage_out / out_name
            if not src.exists():
                print(f"[build_web] ERRO: arquivo esperado não encontrado: {src}", file=sys.stderr)
                return 1
            shutil.copy2(src, build_web_dir / out_name)

        _estilizar_index_web(build_web_dir / "index.html")
        token = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip() or "1"
        index_html = (build_web_dir / "index.html").read_text(encoding="utf-8", errors="ignore")
        index_html = index_html.replace(f"{APP_NAME}.tar.gz", f"{APP_NAME}.tar.gz?v={token}")
        index_html = index_html.replace(f"{APP_NAME}.apk", f"{APP_NAME}.apk?v={token}")
        (build_web_dir / "index.html").write_text(index_html, encoding="utf-8")

        # Atualiza cache local se o Pygbag baixou algo novo
        stage_cache = stage / "build" / "web-cache"
        if stage_cache.exists() and not web_cache_dir.exists():
            shutil.copytree(stage_cache, web_cache_dir)

    tar_path = build_web_dir / f"{APP_NAME}.tar.gz"
    with tarfile.open(tar_path, "r:gz") as tf:
        members = tf.getnames()

    leaked = [m for m in members if ".venv" in m or "/docs/" in m or "/scripts/" in m]
    if leaked:
        print(f"[build_web] ERRO: arquivos indesejados no pacote: {leaked[:5]}", file=sys.stderr)
        return 1

    apk_mb = (build_web_dir / f"{APP_NAME}.apk").stat().st_size / (1024 * 1024)
    tar_mb = tar_path.stat().st_size / (1024 * 1024)
    print(f"[build_web] Build concluída com sucesso em: {build_web_dir}")
    print(f"[build_web] Arquivos empacotados: {len(members)} | APK: {apk_mb:.1f} MB | TAR.GZ: {tar_mb:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
