"""ChatOps bot for Network Inventory.

Uses Telegram long polling, so no public webhook or inbound ports are needed.
Only explicitly authorized chats can use it. The /incident command executes a
fixed, read-only Docker logs command through AWS SSM; arbitrary commands are
never accepted.
"""

from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any

import requests

LOGGER = logging.getLogger("network-inventory-chatops")
MAX_TELEGRAM_MESSAGE = 3900
SSM_TERMINAL_STATES = {"Success", "Failed", "Cancelled", "TimedOut"}


class ChatOpsError(Exception):
    """Expected operational error, safe to show without secrets."""


@dataclass(frozen=True)
class Settings:
    telegram_token: str
    allowed_chat_ids: frozenset[int]
    api_url: str
    aws_cli: str
    aws_instance_id: str
    aws_region: str

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        raw_chat_ids = os.getenv("TELEGRAM_ALLOWED_CHAT_IDS") or os.getenv(
            "TELEGRAM_CHAT_ID", ""
        )
        if not token:
            raise ChatOpsError("Falta TELEGRAM_BOT_TOKEN en .env")
        try:
            chat_ids = frozenset(
                int(item.strip()) for item in raw_chat_ids.split(",") if item.strip()
            )
        except ValueError as exc:
            raise ChatOpsError("El ID de chat de Telegram no es válido") from exc
        if not chat_ids:
            raise ChatOpsError(
                "Configura TELEGRAM_ALLOWED_CHAT_IDS o TELEGRAM_CHAT_ID en .env"
            )

        instance_id = os.getenv("AWS_INSTANCE_ID", "").strip()
        if instance_id and not re.fullmatch(r"i-[a-f0-9]{8,17}", instance_id):
            raise ChatOpsError("AWS_INSTANCE_ID no tiene un formato válido")

        return cls(
            telegram_token=token,
            allowed_chat_ids=chat_ids,
            api_url=os.getenv("API_URL", "http://localhost:8000").rstrip("/"),
            aws_cli=os.getenv("AWS_CLI", "aws"),
            aws_instance_id=instance_id,
            aws_region=os.getenv("AWS_REGION", "eu-north-1"),
        )


def load_env_file(path: Path) -> None:
    """Load simple KEY=VALUE pairs without overriding existing environment."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


def split_message(text: str, limit: int = MAX_TELEGRAM_MESSAGE) -> list[str]:
    """Split long responses, preferably at line boundaries."""
    if limit < 100:
        raise ValueError("El límite debe ser de al menos 100 caracteres")
    chunks = []
    remaining = text
    while len(remaining) > limit:
        cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip("\n")
    if remaining:
        chunks.append(remaining)
    return chunks or [""]


class TelegramClient:
    def __init__(self, token: str):
        self._base_url = f"https://api.telegram.org/bot{token}"
        self._session = requests.Session()

    def _call(self, method: str, payload: dict[str, Any], timeout: int = 15) -> Any:
        try:
            response = self._session.post(
                f"{self._base_url}/{method}", data=payload, timeout=timeout
            )
        except requests.RequestException as exc:
            raise ChatOpsError(f"Telegram {method}: error de conexión") from exc
        if response.status_code != 200:
            raise ChatOpsError(
                f"Telegram {method}: HTTP {response.status_code}"
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise ChatOpsError(f"Telegram {method}: respuesta no válida") from exc
        if not data.get("ok"):
            description = data.get("description", "error desconocido")
            raise ChatOpsError(f"Telegram {method}: {description}")
        return data.get("result")

    def get_updates(self, offset: int | None) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "timeout": 30,
            "allowed_updates": json.dumps(["message"]),
        }
        if offset is not None:
            payload["offset"] = offset
        return self._call("getUpdates", payload, timeout=40)

    def send_message(self, chat_id: int, text: str) -> None:
        for chunk in split_message(text):
            self._call(
                "sendMessage",
                {
                    "chat_id": chat_id,
                    "text": chunk,
                    "disable_web_page_preview": True,
                },
            )


def api_get(settings: Settings, path: str) -> Any:
    try:
        response = requests.get(f"{settings.api_url}{path}", timeout=12)
    except requests.RequestException as exc:
        raise ChatOpsError("No se puede conectar con la API") from exc
    if response.status_code != 200:
        raise ChatOpsError(f"La API respondió HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError as exc:
        raise ChatOpsError("La API devolvió una respuesta no válida") from exc


def format_status(settings: Settings) -> str:
    try:
        health = api_get(settings, "/health")
        if health.get("status") != "ok":
            raise ChatOpsError("Health check no saludable")
    except (ChatOpsError, AttributeError):
        return "🔴 API: DOWN\n\nNo se puede obtener el estado del inventario."

    try:
        devices = api_get(settings, "/devices")
    except ChatOpsError as exc:
        return f"🟢 API: UP\n\n⚠️ Inventario no disponible: {exc}"

    up = sum(device.get("status") == "up" for device in devices)
    down = sum(device.get("status") == "down" for device in devices)
    return (
        "🟢 API: UP\n\n"
        f"📦 Dispositivos totales: {len(devices)}\n"
        f"🟢 Activos: {up}\n"
        f"🔴 Caídos: {down}\n\n"
        "Usa /devices para ver el detalle."
    )


def device_sort_key(device: dict[str, Any]) -> tuple[int, int | str]:
    try:
        return (0, int(ipaddress.ip_address(device.get("ip", ""))))
    except ValueError:
        return (1, device.get("ip", ""))


def format_ports(ports: list[dict[str, Any]]) -> str:
    values = [
        f"{port.get('port')}/{port.get('protocol', 'tcp')}" for port in ports[:5]
    ]
    if len(ports) > 5:
        values.append(f"+{len(ports) - 5} más")
    return ", ".join(values) if values else "ninguno detectado"


def format_devices(settings: Settings) -> str:
    try:
        devices = api_get(settings, "/devices")
    except ChatOpsError as exc:
        return f"🔴 No se puede obtener el inventario: {exc}"
    if not devices:
        return "No hay dispositivos registrados todavía."

    lines = [f"📦 Inventario: {len(devices)} dispositivos\n"]
    for device in sorted(devices, key=device_sort_key):
        status = "🟢" if device.get("status") == "up" else "🔴"
        hostname = device.get("hostname") or "sin nombre"
        mac = device.get("mac") or "MAC no disponible"
        lines.append(
            f"{status} {device.get('ip')} — {hostname}\n"
            f"   {mac}\n"
            f"   Puertos: {format_ports(device.get('open_ports') or [])}"
        )
    return "\n".join(lines)


def run_aws(settings: Settings, arguments: list[str], timeout: int = 30) -> dict[str, Any]:
    command = [
        settings.aws_cli,
        *arguments,
        "--region",
        settings.aws_region,
        "--output",
        "json",
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ChatOpsError("No se encuentra AWS CLI") from exc
    except subprocess.TimeoutExpired as exc:
        raise ChatOpsError("AWS CLI excedió el tiempo de espera") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-700:]
        raise ChatOpsError(f"AWS CLI devolvió un error: {detail}")
    try:
        return json.loads(result.stdout)
    except ValueError as exc:
        raise ChatOpsError("AWS CLI devolvió JSON no válido") from exc


def fetch_backend_logs(settings: Settings) -> str:
    if not settings.aws_instance_id:
        raise ChatOpsError("Falta AWS_INSTANCE_ID en .env")

    # Fixed read-only command. No user input is interpolated into the shell.
    payload = {
        "InstanceIds": [settings.aws_instance_id],
        "DocumentName": "AWS-RunShellScript",
        "Parameters": {
            "commands": ["docker logs --tail 80 network-inventory-backend-1"]
        },
        "TimeoutSeconds": 60,
    }
    result = run_aws(
        settings,
        ["ssm", "send-command", "--cli-input-json", json.dumps(payload)],
    )
    try:
        command_id = result["Command"]["CommandId"]
    except (KeyError, TypeError) as exc:
        raise ChatOpsError("AWS no devolvió un CommandId válido") from exc

    for _ in range(30):
        time.sleep(2)
        invocation = run_aws(
            settings,
            [
                "ssm",
                "get-command-invocation",
                "--command-id",
                command_id,
                "--instance-id",
                settings.aws_instance_id,
            ],
        )
        status = invocation.get("Status")
        if status not in SSM_TERMINAL_STATES:
            continue
        output = "\n".join(
            part.strip()
            for part in [
                invocation.get("StandardOutputContent", ""),
                invocation.get("StandardErrorContent", ""),
            ]
            if part.strip()
        )
        if status != "Success":
            raise ChatOpsError(f"SSM terminó con estado {status}: {output}")
        return output or "El backend no tiene logs recientes."
    raise ChatOpsError("SSM no terminó dentro del tiempo esperado")


def format_incident(settings: Settings) -> str:
    try:
        logs = fetch_backend_logs(settings)
    except ChatOpsError as exc:
        return f"🔴 No se pudieron recuperar los logs: {exc}"
    return f"🧾 Últimos logs del backend (máximo 80 líneas):\n\n{logs}"


def help_text() -> str:
    return (
        "🤖 Network Inventory ChatOps\n\n"
        "Comandos disponibles:\n"
        "/status — Estado de la API y resumen de dispositivos\n"
        "/devices — IP, MAC, hostname, estado y puertos\n"
        "/incident — Últimos 80 logs del backend en AWS\n"
        "/help — Mostrar esta ayuda\n\n"
        "Solo los chats autorizados pueden usar este bot."
    )


def command_name(text: str) -> str:
    return text.strip().split(maxsplit=1)[0].split("@", 1)[0].lower()


def dispatch_command(settings: Settings, text: str) -> str:
    command = command_name(text)
    if command in {"/start", "/help"}:
        return help_text()
    if command == "/status":
        return format_status(settings)
    if command == "/devices":
        return format_devices(settings)
    if command == "/incident":
        return format_incident(settings)
    return "Comando no reconocido. Usa /help para ver los comandos disponibles."


def is_authorized(settings: Settings, message: dict[str, Any]) -> bool:
    chat = message.get("chat") or {}
    return chat.get("id") in settings.allowed_chat_ids


def main() -> int:
    load_env_file(Path(__file__).resolve().parent.parent / ".env")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    settings = Settings.from_env()
    telegram = TelegramClient(settings.telegram_token)
    offset = None
    LOGGER.info(
        "ChatOps iniciado; API=%s; chats autorizados=%d",
        settings.api_url,
        len(settings.allowed_chat_ids),
    )

    while True:
        try:
            updates = telegram.get_updates(offset)
            for update in updates:
                offset = update["update_id"] + 1
                message = update.get("message") or {}
                if not is_authorized(settings, message):
                    LOGGER.warning("Mensaje ignorado de un chat no autorizado")
                    continue
                text = message.get("text", "").strip()
                if not text:
                    continue
                chat_id = message["chat"]["id"]
                try:
                    response = dispatch_command(settings, text)
                except Exception:
                    LOGGER.exception("Error inesperado procesando un comando")
                    response = "🔴 Error interno procesando el comando."
                telegram.send_message(chat_id, response)
        except ChatOpsError as exc:
            LOGGER.error("%s", exc)
            time.sleep(5)
        except requests.RequestException:
            LOGGER.error("Error de red; reintentando en 5 segundos")
            time.sleep(5)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        LOGGER.info("ChatOps detenido por el usuario")
    except ChatOpsError as exc:
        raise SystemExit(f"Error de configuración: {exc}")
