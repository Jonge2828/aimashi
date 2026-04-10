"""Regression tests for failed gateway turns and transcript persistence."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from gateway.config import GatewayConfig, Platform, PlatformConfig
from gateway.platforms.base import MessageEvent
from gateway.session import SessionEntry, SessionSource, build_session_key


def _make_source() -> SessionSource:
    return SessionSource(
        platform=Platform.TELEGRAM,
        user_id="u1",
        chat_id="c1",
        user_name="tester",
        chat_type="dm",
    )


def _make_event(text: str) -> MessageEvent:
    return MessageEvent(text=text, source=_make_source(), message_id="m1")


def _make_runner(*, history):
    from gateway.run import GatewayRunner

    runner = object.__new__(GatewayRunner)
    runner.config = GatewayConfig(
        platforms={Platform.TELEGRAM: PlatformConfig(enabled=True, token="***")}
    )
    adapter = MagicMock()
    adapter.send = AsyncMock()
    adapter.stop_typing = AsyncMock()
    runner.adapters = {Platform.TELEGRAM: adapter}
    runner._voice_mode = {}
    runner.hooks = SimpleNamespace(emit=AsyncMock(), loaded_hooks=False)

    session_entry = SessionEntry(
        session_key=build_session_key(_make_source()),
        session_id="sess-1",
        created_at=datetime.now(),
        updated_at=datetime.now(),
        platform=Platform.TELEGRAM,
        chat_type="dm",
    )
    runner.session_store = MagicMock()
    runner.session_store.get_or_create_session.return_value = session_entry
    runner.session_store.load_transcript.return_value = history
    runner.session_store.has_any_sessions.return_value = True
    runner.session_store.append_to_transcript = MagicMock()
    runner.session_store.rewrite_transcript = MagicMock()
    runner.session_store.update_session = MagicMock()
    runner._running_agents = {}
    runner._running_agents_ts = {}
    runner._pending_messages = {}
    runner._pending_approvals = {}
    runner._session_db = None
    runner._reasoning_config = None
    runner._provider_routing = {}
    runner._fallback_model = None
    runner._show_reasoning = False
    runner._is_user_authorized = lambda _source: True
    runner._set_session_env = lambda _context: None
    runner._clear_session_env = lambda: None
    runner._should_send_voice_reply = lambda *_args, **_kwargs: False
    runner._send_voice_reply = AsyncMock()
    runner._capture_gateway_honcho_if_configured = lambda *args, **kwargs: None
    runner._emit_gateway_run_progress = AsyncMock()
    runner._deliver_media_from_response = AsyncMock()
    runner._enrich_message_with_vision = AsyncMock(side_effect=lambda text, *_a, **_kw: text)
    runner._enrich_message_with_transcription = AsyncMock(side_effect=lambda text, *_a, **_kw: text)
    runner._evict_cached_agent = lambda *_a, **_kw: None
    runner._effective_model = None
    runner._effective_provider = None
    runner._prefill_messages = []
    runner._ephemeral_system_prompt = None
    runner._smart_model_routing = None
    return runner


def _persisted_roles(runner):
    return [
        call.args[1]["role"]
        for call in runner.session_store.append_to_transcript.call_args_list
    ]


@pytest.mark.asyncio
async def test_auth_failure_persists_user_turn_and_surfaces_error():
    runner = _make_runner(history=[{"role": "user", "content": "earlier"}])
    runner._run_agent = AsyncMock(
        return_value={
            "failed": True,
            "final_response": None,
            "messages": [],
            "api_calls": 1,
            "error": "401 invalid api key",
            "error_reason": "auth",
        }
    )

    result = await runner._handle_message(_make_event("hello"))

    assert result == (
        "The request failed: 401 invalid api key\n"
        "Try again or use /reset to start a fresh session."
    )
    assert _persisted_roles(runner) == ["user", "assistant"]


@pytest.mark.asyncio
async def test_rate_limit_failure_persists_user_turn_and_does_not_show_compact_guidance():
    runner = _make_runner(history=[{"role": "user", "content": "earlier"}] * 60)
    runner._run_agent = AsyncMock(
        return_value={
            "failed": True,
            "final_response": None,
            "messages": [],
            "api_calls": 1,
            "error": "429 rate limit exceeded",
            "error_reason": "rate_limit",
        }
    )

    result = await runner._handle_message(_make_event("hello"))

    assert "Session too large for the model's context window." not in result
    assert "429 rate limit exceeded" in result
    assert _persisted_roles(runner) == ["user", "assistant"]


@pytest.mark.asyncio
async def test_context_overflow_skips_persistence_and_shows_compact_guidance():
    runner = _make_runner(history=[{"role": "user", "content": "earlier"}] * 60)
    runner._run_agent = AsyncMock(
        return_value={
            "final_response": None,
            "messages": [],
            "api_calls": 1,
            "error": "Context length exceeded: max compression attempts (3) reached.",
            "partial": True,
            "error_reason": "context_overflow",
        }
    )

    result = await runner._handle_message(_make_event("hello"))

    assert result == (
        "⚠️ Session too large for the model's context window.\n"
        "Use /compact to compress the conversation, or /reset to start fresh."
    )
    assert runner.session_store.append_to_transcript.call_count == 0
