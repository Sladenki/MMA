"""Скачивание протоколов: Word (.doc, HTML для Word) и PDF (Edge/Chrome)."""

from __future__ import annotations

import base64
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

from mma_secretary.paths import photos_dir, static_dir
from mma_secretary.services.documents import _photo_file, render_print_document
from mma_secretary.services.engine import TournamentService

_SMALL_LOGO: tuple[str, int, int] | None = None
_LOGO_SUPERSAMPLE = 3

_SRC_RE = re.compile(
    r"""(src|href)=(["'])(/(?:photos|static)[^"']*|/favicon\.ico)\2""",
    re.I,
)


def export_document(svc: TournamentService, kind: str, fmt: str) -> tuple[bytes, str, str]:
    fmt = (fmt or "").lower().lstrip(".")
    if fmt in {"word", "doc", "docx"}:
        fmt = "doc"
    if fmt not in {"doc", "pdf"}:
        raise ValueError("Формат только Word или PDF")
    if fmt == "doc":
        uri, lw, lh = _small_logo()
        title, html = render_print_document(
            svc, kind, for_word=True, word_logo=uri, word_logo_size=(lw, lh)
        )
        return html.encode("utf-8-sig"), f"{_safe_filename(title)}.doc", "application/msword"
    title, html = render_print_document(svc, kind)
    return _to_pdf(html), f"{_safe_filename(title)}.pdf", "application/pdf"


def content_disposition(filename: str) -> str:
    stem, dot, ext = filename.rpartition(".")
    ascii_stem = stem.encode("ascii", "ignore").decode("ascii")
    ascii_stem = "".join(c for c in ascii_stem if c.isalnum() or c in "-_ ").strip(" .")
    ascii_name = f"{ascii_stem or 'document'}{dot}{ext}".replace('"', "")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def _safe_filename(title: str) -> str:
    bad = '\\/:*?"<>|'
    s = "".join("_" if c in bad else c for c in (title or "")).strip(" .")
    return s or "document"


def _url_to_path(url: str) -> Path | None:
    if url.startswith("/photos/"):
        return photos_dir() / url.split("/", 2)[-1]
    if url.startswith("/static/"):
        return static_dir() / url.split("/", 2)[-1]
    if url == "/favicon.ico":
        return static_dir() / "favicon.ico"
    return None


def _embed_local_files(html: str) -> str:
    def repl(m: re.Match) -> str:
        attr, q, url = m.group(1), m.group(2), m.group(3)
        path = _url_to_path(url)
        if not path or not path.is_file():
            return m.group(0)
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        raw = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"{attr}={q}data:{mime};base64,{raw}{q}"

    return _SRC_RE.sub(repl, html)


def _file_urls(html: str) -> str:
    def repl(m: re.Match) -> str:
        attr, q, url = m.group(1), m.group(2), m.group(3)
        path = _url_to_path(url)
        if not path or not path.is_file():
            return m.group(0)
        return f"{attr}={q}{path.resolve().as_uri()}{q}"

    return _SRC_RE.sub(repl, html)


def _no_screen_zoom(html: str) -> str:
    return re.sub(
        r"@media screen \{\s*html \{ zoom: 1\.5; \}\s*\}",
        "html { zoom: 1; }",
        html,
    )


def _png_wh(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _fit_wh(w: int, h: int, max_w: int, max_h: int) -> tuple[int, int]:
    w, h = max(1, w), max(1, h)
    scale = min(max_w / w, max_h / h, 1.0)
    return max(1, round(w * scale)), max(1, round(h * scale))


def _small_logo() -> tuple[str, int, int]:
    """Логотип для Word: пиксели в 3× от размера на странице, иначе печать мылит."""
    global _SMALL_LOGO
    if _SMALL_LOGO is not None:
        return _SMALL_LOGO
    icon = static_dir() / "icon.png"
    path = _photo_file()
    max_w, max_h = 180, 64
    if path and path.is_file():
        raw = path.read_bytes()
        src_w, src_h = _png_wh(raw) or (max_w, max_h)
        w, h = _fit_wh(src_w, src_h, max_w, max_h)
        png = _raster_png(path, w * _LOGO_SUPERSAMPLE, h * _LOGO_SUPERSAMPLE)
        if png:
            uri = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
            _SMALL_LOGO = (uri, w, h)
            return _SMALL_LOGO
        if path.stat().st_size <= 400_000:
            mime = mimetypes.guess_type(path.name)[0] or "image/png"
            uri = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
            _SMALL_LOGO = (uri, w, h)
            return _SMALL_LOGO
    if icon.is_file():
        raw = icon.read_bytes()
        src_w, src_h = _png_wh(raw) or (64, 64)
        w, h = _fit_wh(src_w, src_h, 64, 64)
        uri = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
        _SMALL_LOGO = (uri, w, h)
        return _SMALL_LOGO
    _SMALL_LOGO = ("", 0, 0)
    return _SMALL_LOGO


def _raster_png(src: Path, width: int, height: int) -> bytes | None:
    browser = find_browser()
    if not browser:
        return None
    with tempfile.TemporaryDirectory(prefix="mma_logo_") as raw:
        td = Path(raw)
        html_path = td / "i.html"
        png_path = td / "i.png"
        profile = td / "p"
        profile.mkdir()
        html_path.write_text(
            "<!doctype html><html><head><style>"
            "html,body{margin:0;padding:0;background:#fff}"
            "</style></head><body>"
            f'<img src="{src.resolve().as_uri()}" width="{width}" height="{height}" '
            f'style="display:block;width:{width}px;height:{height}px;border:0">'
            "</body></html>",
            encoding="utf-8",
        )
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            "--force-device-scale-factor=1",
            f"--user-data-dir={profile}",
            f"--window-size={width},{height}",
            f"--screenshot={png_path}",
            html_path.resolve().as_uri(),
        ]
        try:
            subprocess.run(
                cmd,
                capture_output=True,
                timeout=25,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if png_path.is_file() and png_path.stat().st_size > 80:
            return png_path.read_bytes()
    return None


def find_browser() -> Path | None:
    names = ("msedge.exe", "chrome.exe")
    if sys.platform == "win32":
        import winreg

        for name in names:
            for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(
                        root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name}"
                    ) as key:
                        val, _ = winreg.QueryValueEx(key, "")
                    path = Path(val)
                    if path.is_file():
                        return path
                except OSError:
                    pass
        pf = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        pf86 = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        local = Path.home() / "AppData" / "Local"
        for path in (
            pf / "Microsoft/Edge/Application/msedge.exe",
            pf86 / "Microsoft/Edge/Application/msedge.exe",
            pf / "Google/Chrome/Application/chrome.exe",
            pf86 / "Google/Chrome/Application/chrome.exe",
            local / "Google/Chrome/Application/chrome.exe",
        ):
            if path.is_file():
                return path
    for name in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def _to_pdf(html: str) -> bytes:
    browser = find_browser()
    if not browser:
        raise ValueError(
            "Не найден Edge или Chrome. Откройте документ и сохраните через Ctrl+P → PDF."
        )
    html = _no_screen_zoom(_file_urls(html))
    with tempfile.TemporaryDirectory(prefix="mma_pdf_") as raw:
        td = Path(raw)
        html_path = td / "doc.html"
        pdf_path = td / "doc.pdf"
        profile = td / "profile"
        profile.mkdir()
        html_path.write_text(html, encoding="utf-8")
        url = html_path.resolve().as_uri()
        last_err = ""
        for headless in ("--headless=new", "--headless"):
            cmd = [
                str(browser),
                headless,
                "--disable-gpu",
                "--disable-extensions",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={profile}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path}",
                url,
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=120,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except subprocess.TimeoutExpired as e:
                last_err = "PDF собирался слишком долго"
                raise ValueError(last_err) from e
            if pdf_path.is_file() and pdf_path.stat().st_size > 200:
                return pdf_path.read_bytes()
            err = (proc.stderr or b"").decode("utf-8", "ignore")[-400:]
            last_err = err or f"браузер вернул код {proc.returncode}"
        raise ValueError(f"Не удалось собрать PDF: {last_err}")
