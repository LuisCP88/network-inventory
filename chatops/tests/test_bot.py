"""Unit tests for ChatOps security and response formatting."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bot


@pytest.fixture
def settings():
    return bot.Settings(
        telegram_token="test-token",
        allowed_chat_ids=frozenset({123}),
        api_url="http://api.example:8000",
        aws_cli="aws",
        aws_instance_id="i-0123456789abcdef0",
        aws_region="eu-north-1",
    )


def test_only_authorized_chat_is_accepted(settings):
    assert bot.is_authorized(settings, {"chat": {"id": 123}})
    assert not bot.is_authorized(settings, {"chat": {"id": 456}})
    assert not bot.is_authorized(settings, {})


def test_command_accepts_telegram_bot_suffix():
    assert bot.command_name("/status@network_inventory_bot") == "/status"
    assert bot.command_name("  /HELP") == "/help"


def test_unknown_command_does_not_execute_anything(settings):
    response = bot.dispatch_command(settings, "/restart; rm -rf /")
    assert "Comando no reconocido" in response


def test_long_messages_are_split_without_losing_text():
    text = "\n".join(f"linea-{index}" for index in range(100))
    chunks = bot.split_message(text, limit=150)
    assert all(len(chunk) <= 150 for chunk in chunks)
    assert "\n".join(chunks) == text


def test_devices_include_network_details(settings, monkeypatch):
    monkeypatch.setattr(
        bot,
        "api_get",
        lambda _settings, path: [
            {
                "ip": "192.168.1.10",
                "mac": "AA:BB:CC:DD:EE:FF",
                "hostname": "test-host",
                "status": "up",
                "open_ports": [{"port": 443, "protocol": "tcp"}],
            }
        ],
    )
    response = bot.format_devices(settings)
    assert "192.168.1.10" in response
    assert "AA:BB:CC:DD:EE:FF" in response
    assert "test-host" in response
    assert "443/tcp" in response


def test_incident_requires_instance_configuration(settings):
    unconfigured = bot.Settings(
        telegram_token=settings.telegram_token,
        allowed_chat_ids=settings.allowed_chat_ids,
        api_url=settings.api_url,
        aws_cli=settings.aws_cli,
        aws_instance_id="",
        aws_region=settings.aws_region,
    )
    response = bot.format_incident(unconfigured)
    assert "AWS_INSTANCE_ID" in response
