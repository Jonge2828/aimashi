"""Tests for _is_inside_code_context and stream tag filtering with code spans.

Covers issue #6442: <think> tags inside backticks should not trigger
reasoning mode in the TUI stream parser.
"""
import pytest

from cli import _is_inside_code_context


class TestIsInsideCodeContext:
    """Unit tests for the _is_inside_code_context helper."""

    def test_not_in_code(self):
        assert _is_inside_code_context("hello <think> world", 6) is False

    def test_inside_inline_code(self):
        assert _is_inside_code_context("hello `<think>` world", 7) is True

    def test_inside_fenced_code_block(self):
        text = "some text\n```\n<think>\n```\nmore"
        idx = text.find("<think>")
        assert _is_inside_code_context(text, idx) is True

    def test_after_closed_inline_code(self):
        text = "`code` <think> outside"
        idx = text.find("<think>")
        assert _is_inside_code_context(text, idx) is False

    def test_after_closed_fenced_block(self):
        text = "```\ncode\n```\n<think> outside"
        idx = text.find("<think>")
        assert _is_inside_code_context(text, idx) is False

    def test_nested_backtick_in_fenced(self):
        text = "```\n`inner` <think>\n```"
        idx = text.find("<think>")
        assert _is_inside_code_context(text, idx) is True

    def test_empty_string(self):
        assert _is_inside_code_context("", 0) is False

    def test_position_at_start(self):
        assert _is_inside_code_context("<think>hello", 0) is False

    def test_multiple_inline_code_spans(self):
        text = "`a` normal `<think>` end"
        idx = text.find("<think>")
        assert _is_inside_code_context(text, idx) is True

    def test_close_tag_inside_backticks(self):
        text = "hello `</think>` world"
        idx = text.find("</think>")
        assert _is_inside_code_context(text, idx) is True
