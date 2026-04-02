from __future__ import annotations

import argparse
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterable, List
from urllib.parse import parse_qs, urlparse

from .live_data import build_live_dataset
from .orchestrator import ClimateOrchestrator
from .repository import ClimateSignalRepository
from .scenario_lab import build_report_bundle, run_scenario_analysis_sync


WEB_DIR = Path(__file__).resolve().parent / "web"


def parse_country_codes(query: str) -> List[str] | None:
    params = parse_qs(query, keep_blank_values=False)
    codes: List[str] = []
    for key in ("country", "countries"):
        for raw_value in params.get(key, []):
            parts = [part.strip().upper() for part in raw_value.split(",")]
            codes.extend(part for part in parts if part)
    return codes or None


def make_handler(orchestrator: ClimateOrchestrator, repository: ClimateSignalRepository):
    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self._serve_asset("index.html", "text/html; charset=utf-8")
                return
            if parsed.path == "/styles.css":
                self._serve_asset("styles.css", "text/css; charset=utf-8")
                return
            if parsed.path == "/app.js":
                self._serve_asset("app.js", "application/javascript; charset=utf-8")
                return
            if parsed.path == "/api/countries":
                payload = [profile.to_dict() for profile in repository.profiles]
                self._send_json(payload)
                return
            if parsed.path == "/api/reports":
                country_codes = parse_country_codes(parsed.query)
                payload = run_async_bundle(orchestrator, repository, country_codes)
                self._send_json(payload)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Route not found.")

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/scenario":
                try:
                    payload = self._read_json_body()
                except ValueError as exc:
                    self.send_error(HTTPStatus.BAD_REQUEST, str(exc))
                    return
                response = run_scenario_analysis_sync(orchestrator, repository, payload)
                self._send_json(response)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Route not found.")

        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def _serve_asset(self, filename: str, content_type: str) -> None:
            path = WEB_DIR / filename
            if not path.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "Missing dashboard asset.")
                return

            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, payload: object) -> None:
            data = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict:
            raw_length = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_length)
            except ValueError as exc:  # noqa: PERF203
                raise ValueError("Invalid request body length.") from exc
            body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError as exc:
                raise ValueError("Request body must be valid JSON.") from exc
            if not isinstance(payload, dict):
                raise ValueError("Scenario request must be a JSON object.")
            return payload

    return DashboardHandler


def run_async_bundle(
    orchestrator: ClimateOrchestrator,
    repository: ClimateSignalRepository,
    country_codes: List[str] | None = None,
) -> dict:
    import asyncio

    return asyncio.run(build_report_bundle(orchestrator, repository, country_codes))


def build_server(
    host: str,
    port: int,
    profiles_path: str,
    signals_path: str,
    live_signals_path: str | None = None,
) -> ThreadingHTTPServer:
    repository = ClimateSignalRepository(profiles_path, signals_path, overlay_signals_path=live_signals_path)
    orchestrator = ClimateOrchestrator(repository)
    handler = make_handler(orchestrator, repository)
    return ThreadingHTTPServer((host, port), handler)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the local browser dashboard for the climate multi-agent scaffold."
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("CLIMATE_HOST", "127.0.0.1"),
        help="Host interface to bind.",
    )
    parser.add_argument(
        "--port",
        default=int(os.environ.get("PORT", "8000")),
        type=int,
        help="Port to bind.",
    )
    parser.add_argument(
        "--profiles",
        default="data/country_profiles.json",
        help="Path to country profile JSON.",
    )
    parser.add_argument(
        "--signals",
        default="data/sample_country_signals.json",
        help="Path to normalized signal JSON.",
    )
    parser.add_argument(
        "--live-signals",
        default="data/live_country_signals.json",
        help="Path to live overlay JSON.",
    )
    parser.add_argument(
        "--refresh-live",
        action="store_true",
        default=os.environ.get("CLIMATE_REFRESH_LIVE", "").lower() in {"1", "true", "yes"},
        help="Refresh the live overlay JSON before starting the server.",
    )
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()
    if args.refresh_live:
        try:
            build_live_dataset(
                profiles_path=args.profiles,
                base_signals_path=args.signals,
                output_path=args.live_signals,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Live refresh failed, continuing with available cache/fallback data: {exc}")

    live_overlay_path = args.live_signals if Path(args.live_signals).exists() else None
    server = build_server(
        args.host,
        args.port,
        args.profiles,
        args.signals,
        live_signals_path=live_overlay_path,
    )
    host, port = server.server_address[:2]
    print(f"Dashboard running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
