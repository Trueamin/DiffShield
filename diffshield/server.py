"""Hardened localhost HTTP API & static Transformer Bay Console server for DiffShield."""

from __future__ import annotations

import json
import mimetypes
import os
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from . import __version__
from .busbar import simulate_busbar_87b
from .engine import analyze_scenario, run_all_scenarios_matrix
from .exporters import export_latex_table, export_markdown_report, export_matlab_script, export_sarif, export_trajectory_csv
from .relay87 import Relay87Config
from .scenarios import SCENARIO_CATALOG
from .store import ShieldStore

WEB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web"))
MAX_BODY = 128 * 1024

MIME_EXTRA = {
    ".svg": "image/svg+xml",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
}


def _safe_static(url_path: str) -> Optional[str]:
    clean = url_path.split("?", 1)[0].split("#", 1)[0]
    if clean in ("/", ""):
        clean = "/index.html"
    rel = os.path.normpath(urllib.parse.unquote(clean).lstrip("/" + chr(92)))
    if rel.startswith("..") or os.path.isabs(rel):
        return None
    full = os.path.abspath(os.path.join(WEB_DIR, rel))
    if not (full == WEB_DIR or full.startswith(WEB_DIR + os.sep)):
        return None
    if not os.path.isfile(full):
        return None
    return full


class DiffShieldState:
    def __init__(self, store: ShieldStore, initial_key: str = "external_through_ct_sat") -> None:
        self.store = store
        self.cfg = Relay87Config()
        self.current = analyze_scenario(initial_key, self.cfg)
        self.matrix = run_all_scenarios_matrix()
        self.store.record(self.current)


class _DSServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, addr, handler_cls, state: DiffShieldState):
        self.state = state
        super().__init__(addr, handler_cls)


class DiffShieldHandler(BaseHTTPRequestHandler):
    server_version = f"DiffShield/{__version__}"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _sec_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self';",
        )

    def _send(self, status: int, body: bytes, ctype: str, extra: Optional[dict] = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._sec_headers()
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: Dict[str, Any]) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _read_json(self) -> Dict[str, Any]:
        ln = int(self.headers.get("Content-Length") or "0")
        if ln <= 0:
            return {}
        if ln > MAX_BODY:
            raise ValueError("Payload exceeds 128 KB limit.")
        return json.loads(self.rfile.read(ln).decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        st: DiffShieldState = self.server.state  # type: ignore[attr-defined]

        if parsed.path == "/api/health":
            self._json(HTTPStatus.OK, {"ok": True, "service": "DiffShield", "version": __version__})
            return

        if parsed.path == "/api/bootstrap":
            self._json(HTTPStatus.OK, {
                "version": __version__,
                "scenarios": [{"key": k, "title": v["title"], "desc": v["desc"]} for k, v in SCENARIO_CATALOG.items()],
                "report": st.current,
                "matrix": st.matrix,
                "history": st.store.list_recent(20),
            })
            return

        if parsed.path == "/api/export":
            fmt = (qs.get("format") or ["json"])[0].lower()
            if fmt == "md":
                self._send(HTTPStatus.OK, export_markdown_report(st.current, st.matrix).encode("utf-8"), "text/markdown; charset=utf-8",
                           extra={"Content-Disposition": 'attachment; filename="diffshield-report.md"'})
                return
            if fmt == "matlab":
                self._send(HTTPStatus.OK, export_matlab_script(st.current).encode("utf-8"), "text/plain; charset=utf-8",
                           extra={"Content-Disposition": 'attachment; filename="diffshield_verify.m"'})
                return
            if fmt == "latex":
                self._send(HTTPStatus.OK, export_latex_table(st.matrix).encode("utf-8"), "text/plain; charset=utf-8",
                           extra={"Content-Disposition": 'attachment; filename="diffshield_table.tex"'})
                return
            if fmt == "csv":
                self._send(HTTPStatus.OK, export_trajectory_csv(st.current), "text/csv; charset=utf-8",
                           extra={"Content-Disposition": 'attachment; filename="diffshield-trajectory.csv"'})
                return
            if fmt == "sarif":
                self._send(HTTPStatus.OK, export_sarif(st.matrix), "application/json; charset=utf-8",
                           extra={"Content-Disposition": 'attachment; filename="diffshield.sarif.json"'})
                return
            self._send(HTTPStatus.OK, json.dumps({"report": st.current, "matrix": st.matrix}, indent=2).encode("utf-8"), "application/json; charset=utf-8",
                       extra={"Content-Disposition": 'attachment; filename="diffshield-analysis.json"'})
            return

        target = _safe_static(parsed.path)
        if target is None:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        ext = os.path.splitext(target)[1].lower()
        ctype = MIME_EXTRA.get(ext) or mimetypes.guess_type(target)[0] or "application/octet-stream"
        with open(target, "rb") as fh:
            self._send(HTTPStatus.OK, fh.read(), ctype)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        st: DiffShieldState = self.server.state  # type: ignore[attr-defined]
        try:
            body = self._read_json()
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if parsed.path == "/api/evaluate":
            key = str(body.get("scenario") or st.current["scenario_key"])
            if key not in SCENARIO_CATALOG:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "Unknown scenario."})
                return
            c = st.cfg
            new_cfg = Relay87Config(
                i_pickup_pu=max(0.10, min(1.0, float(body.get("i_pickup_pu", c.i_pickup_pu)))),
                k1_slope=max(0.10, min(0.60, float(body.get("k1_slope", c.k1_slope)))),
                k2_slope=max(0.30, min(1.20, float(body.get("k2_slope", c.k2_slope)))),
                knee_bias_pu=max(1.0, min(5.0, float(body.get("knee_bias_pu", c.knee_bias_pu)))),
                h2_block_pct=max(5.0, min(40.0, float(body.get("h2_block_pct", c.h2_block_pct)))),
                h5_block_pct=max(10.0, min(60.0, float(body.get("h5_block_pct", c.h5_block_pct)))),
                cross_block=bool(body.get("cross_block", c.cross_block)),
                use_slope2=bool(body.get("use_slope2", c.use_slope2)),
                use_harmonic_restraint=bool(body.get("use_harmonic_restraint", c.use_harmonic_restraint)),
                setting_vector_group=str(body.get("setting_vector_group", c.setting_vector_group)),
            )
            st.cfg = new_cfg
            st.current = analyze_scenario(key, new_cfg)
            st.store.record(st.current)
            self._json(HTTPStatus.OK, {"ok": True, "report": st.current, "history": st.store.list_recent(20)})
            return

        if parsed.path == "/api/busbar":
            sc = str(body.get("scenario") or "external_f3_sat")
            sl = max(0.15, min(0.95, float(body.get("slope_k") or 0.50)))
            cz = bool(body.get("check_zone_en", True))
            res = simulate_busbar_87b(sc, slope_k=sl, check_zone_en=cz)
            st.current["busbar_87b"] = res
            self._json(HTTPStatus.OK, res)
            return

        self._json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})


def create_server(state: DiffShieldState, host: str = "127.0.0.1", port: int = 8108) -> _DSServer:
    return _DSServer((host, int(port)), DiffShieldHandler, state)
