"""Static file serving from a local directory."""

from __future__ import annotations

import mimetypes
import os
import posixpath
from email.utils import formatdate
from pathlib import Path
from urllib.parse import unquote

from lumiview.serve.base import Request, RespondFn, Serve

_WEB_MIME_TYPES = {
    ".html": "text/html",
    ".htm": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".cjs": "text/javascript",
    ".json": "application/json",
    ".map": "application/json",
    ".webmanifest": "application/manifest+json",
    ".wasm": "application/wasm",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".txt": "text/plain",
    ".xml": "application/xml",
}


class Static(Serve):
    """Serve files from a local directory.

    ``spa=True`` serves ``index.html`` for extension-less paths that accept HTML.
    """

    def __init__(
        self,
        root: str | Path,
        *,
        spa: bool = True,
        scheme: str = "lumiview",
    ) -> None:
        super().__init__(scheme=scheme)
        self._root = Path(root).resolve(strict=True)
        self._spa = spa

    # Serve interface

    def __call__(self, request: Request, respond: RespondFn) -> None:
        """Handle one request (sync — file I/O is fast enough for GUI thread)."""
        path = request.path or "/"

        safe_path = self._safe_path(path)
        if safe_path is None:
            respond(400, [], b"Bad Request")
            return

        content, mtime = self._read_file(safe_path)
        if content is not None:
            status, headers = self._file_response(safe_path, content, mtime)
            respond(status, headers, content)
            return

        # SPA fallback: client-side routes → index.html
        if self._spa and _is_spa_candidate(path):
            content, mtime = self._read_file("index.html")
            if content is not None:
                status, headers = self._file_response("index.html", content, mtime)
                respond(status, headers, content)
                return

        respond(404, [], b"Not Found")

    # Internal

    def _safe_path(self, path: str) -> str | None:
        """Normalize and validate a request path. Returns a relative path
        string like ``"index.html"`` or ``"js/app.js"``, or ``None``."""
        try:
            decoded = unquote(path)
        except Exception:
            return

        normalized = posixpath.normpath(decoded).lstrip("/")
        if normalized.startswith("..") or os.path.isabs(normalized):
            return
        if not normalized:
            return "index.html"
        return normalized

    def _read_file(self, rel_path: str) -> tuple[bytes | None, int | None]:
        """Read a file from disk. Returns ``(content, mtime)`` or ``(None, None)``."""
        full = self._root / rel_path
        try:
            full = full.resolve(strict=False)
            full.relative_to(self._root)
        except ValueError:
            return None, None

        if not full.is_file():
            return None, None

        try:
            mtime = int(full.stat().st_mtime)
            return full.read_bytes(), mtime
        except OSError:
            return None, None

    def _file_response(
        self,
        rel_path: str,
        content: bytes,
        mtime: int | None,
    ) -> tuple[int, list[tuple[str, str]]]:
        """Build status + headers with Content-Type and caching."""
        # The Windows registry often maps .js to text/plain, which breaks ES
        # modules. Prefer a deterministic table for web assets.
        mime_type = _WEB_MIME_TYPES.get(posixpath.splitext(rel_path)[1].lower())
        if mime_type is None:
            mime_type, _ = mimetypes.guess_type(rel_path)
        headers: list[tuple[str, str]] = [
            ("Content-Type", mime_type or "application/octet-stream"),
            ("Content-Length", str(len(content))),
        ]
        if mtime:
            headers.append(("ETag", f'"{mtime:x}"'))
            headers.append(("Last-Modified", formatdate(mtime, usegmt=True)))
        return 200, headers


# Helpers


def _is_spa_candidate(path: str) -> bool:
    """True if the path looks like a client-side route (no file extension)."""
    clean = path.split("?")[0].split("#")[0]
    _, ext = posixpath.splitext(clean)
    return not ext
