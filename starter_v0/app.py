from __future__ import annotations

import argparse
import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlparse

from chat import now_iso, run_model_tool_loop, safe_slug, trim_history, write_transcript
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from versioning import artifact_version_dict, build_artifact_version


ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
UI_DIR = REPO_ROOT / "agent-eval-ui-demo"
INDEX_PATH = UI_DIR / "index.html"
ARTIFACTS_DIR = ROOT / "artifacts"
TRANSCRIPTS_DIR = ROOT / "transcripts"
RUNS_DIR = ROOT / "runs"
PROVIDERS = {"openrouter", "openai", "anthropic", "gemini"}
MAX_REQUEST_BYTES = 1_000_000


@dataclass(frozen=True)
class AppSettings:
    provider: str
    model: str | None
    version: str
    history_window: int
    max_tool_rounds: int
    system_prompt_path: Path = ARTIFACTS_DIR / "system_prompt.md"
    tools_path: Path = ARTIFACTS_DIR / "tools.yaml"


@dataclass
class SessionState:
    session_id: str
    transcript_path: Path
    transcript: dict[str, Any]
    history: list[dict[str, str]] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)


class AgentService:
    def __init__(
        self,
        settings: AppSettings,
        *,
        provider_factory: Callable[[str], Any] = make_provider,
    ) -> None:
        self.settings = settings
        self.provider_factory = provider_factory
        self.sessions: dict[str, SessionState] = {}
        self.sessions_lock = threading.Lock()
        load_lab_env(ROOT)

    def _provider_and_model(self) -> tuple[Any, str | None]:
        provider = self.provider_factory(self.settings.provider)
        model = self.settings.model or getattr(provider, "default_model", None)
        return provider, model

    def config(self) -> dict[str, Any]:
        _, selected_model = self._provider_and_model()
        artifact = build_artifact_version(
            self.settings.version,
            self.settings.system_prompt_path,
            self.settings.tools_path,
        )
        return {
            "provider": self.settings.provider,
            "model": selected_model,
            **artifact_version_dict(artifact),
            "history_window": self.settings.history_window,
            "max_tool_rounds": self.settings.max_tool_rounds,
        }

    def list_runs(self) -> list[dict[str, Any]]:
        runs: list[dict[str, Any]] = []
        for path in RUNS_DIR.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                summary = data.get("summary") or {}
                total = int(summary.get("total_cases") or 0)
                passed = int(summary.get("passed_cases") or 0)
                provider_errors = int(summary.get("provider_error_cases") or 0)
                status = "ERROR" if provider_errors else ("PASS" if total and passed == total else "FAIL")
                runs.append({
                    "run_id": data.get("run_id") or path.stem,
                    "file": path.name,
                    "version": data.get("version") or "",
                    "artifact_version": data.get("artifact_version") or "",
                    "provider": data.get("provider") or "",
                    "model": data.get("model") or "",
                    "suite": data.get("suite") or "",
                    "generated_at": data.get("generated_at") or "",
                    "status": status,
                    "summary": summary,
                })
            except Exception:
                runs.append({
                    "run_id": path.stem,
                    "file": path.name,
                    "version": "",
                    "artifact_version": "",
                    "provider": "",
                    "model": "",
                    "suite": "",
                    "generated_at": "",
                    "status": "ERROR",
                    "summary": {},
                })
        return sorted(runs, key=lambda item: item["generated_at"], reverse=True)

    def get_run(self, filename: str) -> dict[str, Any]:
        safe_name = Path(unquote(filename)).name
        path = RUNS_DIR / safe_name
        if path.suffix != ".json" or not path.is_file():
            raise FileNotFoundError("Run JSON not found")
        return json.loads(path.read_text(encoding="utf-8"))

    def _new_session(self, selected_model: str | None) -> SessionState:
        artifact = build_artifact_version(
            self.settings.version,
            self.settings.system_prompt_path,
            self.settings.tools_path,
        )
        timestamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
        session_id = uuid.uuid4().hex[:12]
        transcript_id = "_".join([
            safe_slug(self.settings.version),
            safe_slug(self.settings.provider),
            "ui",
            timestamp,
            session_id,
        ])
        transcript_path = TRANSCRIPTS_DIR / f"{transcript_id}.transcript.json"
        transcript: dict[str, Any] = {
            "transcript_id": transcript_id,
            "session_id": session_id,
            **artifact_version_dict(artifact),
            "provider": self.settings.provider,
            "model": selected_model,
            "system_prompt": str(self.settings.system_prompt_path),
            "tools": str(self.settings.tools_path),
            "history_window": self.settings.history_window,
            "max_tool_rounds": self.settings.max_tool_rounds,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "turns": [],
        }
        state = SessionState(
            session_id=session_id,
            transcript_path=transcript_path,
            transcript=transcript,
        )
        with self.sessions_lock:
            self.sessions[session_id] = state
        return state

    def _session(self, session_id: str | None, selected_model: str | None) -> SessionState:
        if session_id:
            with self.sessions_lock:
                existing = self.sessions.get(session_id)
            if existing is not None:
                return existing
        return self._new_session(selected_model)

    def chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        user_text = str(payload.get("message") or "").strip()
        if not user_text:
            raise ValueError("message is required")

        provider, selected_model = self._provider_and_model()
        state = self._session(str(payload.get("session_id") or "").strip() or None, selected_model)

        with state.lock:
            system_prompt = self.settings.system_prompt_path.read_text(encoding="utf-8")
            declarations = load_tool_declarations(self.settings.tools_path)
            openai_tools = to_openai_tools(declarations)
            messages = [
                {"role": "system", "content": system_prompt},
                *trim_history(state.history, self.settings.history_window),
                {"role": "user", "content": user_text},
            ]
            turn_index = len(state.transcript["turns"]) + 1
            turn_record: dict[str, Any] = {
                "turn_index": turn_index,
                "started_at": now_iso(),
                "user": user_text,
                "status": "started",
                "assistant_text": None,
                "rounds": [],
                "tool_events": [],
            }
            started = time.perf_counter()

            try:
                result = run_model_tool_loop(
                    provider=provider,
                    messages=messages,
                    tools=openai_tools,
                    model=selected_model,
                    max_tool_rounds=self.settings.max_tool_rounds,
                )
                turn_record.update(result)
                assistant_text = str(result.get("assistant_text") or "")
                state.history.append({"role": "user", "content": user_text})
                state.history.append({"role": "assistant", "content": assistant_text})
            except Exception as exc:
                turn_record.update({
                    "status": "provider_error",
                    "assistant_text": "",
                    "error": f"{type(exc).__name__}: {str(exc)}",
                })

            turn_record["ended_at"] = now_iso()
            turn_record["elapsed_ms"] = round((time.perf_counter() - started) * 1000)
            state.transcript["turns"].append(turn_record)
            write_transcript(state.transcript_path, state.transcript)

            return {
                "session_id": state.session_id,
                "transcript_id": state.transcript["transcript_id"],
                "transcript_file": state.transcript_path.name,
                "provider": state.transcript["provider"],
                "model": state.transcript["model"],
                "version": state.transcript["version"],
                "artifact_version": state.transcript["artifact_version"],
                "prompt_hash": state.transcript["prompt_hash"],
                "tools_hash": state.transcript["tools_hash"],
                "turn": turn_record,
            }

    def transcript(self, session_id: str) -> dict[str, Any]:
        with self.sessions_lock:
            state = self.sessions.get(session_id)
        if state is None:
            raise FileNotFoundError("Session transcript not found")
        return state.transcript


class AgentUIHandler(BaseHTTPRequestHandler):
    server: "AgentHTTPServer"

    def _json(self, value: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _html(self) -> None:
        body = INDEX_PATH.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _javascript(self) -> None:
        body = (UI_DIR / "app.js").read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/javascript; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, exc: Exception, status: int) -> None:
        self._json({"error": type(exc).__name__, "message": str(exc)}, status)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        try:
            if parsed.path in {"/", "/index.html"}:
                self._html()
            elif parsed.path == "/app.js":
                self._javascript()
            elif parsed.path == "/favicon.ico":
                self.send_response(HTTPStatus.NO_CONTENT)
                self.end_headers()
            elif parsed.path == "/api/health":
                self._json({"status": "ok"})
            elif parsed.path == "/api/config":
                self._json(self.server.service.config())
            elif parsed.path == "/api/runs":
                self._json({"runs": self.server.service.list_runs()})
            elif parsed.path.startswith("/api/runs/"):
                self._json(self.server.service.get_run(parsed.path.removeprefix("/api/runs/")))
            elif parsed.path == "/api/transcript":
                session_id = (parse_qs(parsed.query).get("session_id") or [""])[0]
                self._json(self.server.service.transcript(session_id))
            else:
                self._json({"error": "not_found", "message": "Route not found"}, HTTPStatus.NOT_FOUND)
        except FileNotFoundError as exc:
            self._error(exc, HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._error(exc, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/chat":
            self._json({"error": "not_found", "message": "Route not found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_REQUEST_BYTES:
                raise ValueError("Invalid request body size")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            self._json(self.server.service.chat(payload))
        except (ValueError, json.JSONDecodeError) as exc:
            self._error(exc, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._error(exc, HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, message_format: str, *args: Any) -> None:
        print(f"UI {self.address_string()} - {message_format % args}")


class AgentHTTPServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], service: AgentService) -> None:
        super().__init__(address, AgentUIHandler)
        self.service = service


def main() -> None:
    parser = argparse.ArgumentParser(description="Local web UI for the research agent.")
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="openai")
    parser.add_argument("--model", default=None)
    parser.add_argument("--version", default="v2")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--history-window", type=int, default=5)
    parser.add_argument("--max-tool-rounds", type=int, default=4)
    args = parser.parse_args()

    if not INDEX_PATH.is_file():
        raise FileNotFoundError(f"UI file not found: {INDEX_PATH}")

    settings = AppSettings(
        provider=args.provider,
        model=args.model,
        version=args.version,
        history_window=args.history_window,
        max_tool_rounds=args.max_tool_rounds,
    )
    server = AgentHTTPServer((args.host, args.port), AgentService(settings))
    print(f"Research Agent UI: http://{args.host}:{args.port}")
    print(f"Serving UI from: {INDEX_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping UI server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
