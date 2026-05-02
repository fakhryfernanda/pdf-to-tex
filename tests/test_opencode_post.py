import os

import pytest

from pdf_to_latex.opencode_post import get_post_process_mode


class TestGetPostProcessMode:
    def test_default_is_code(self):
        old = os.environ.pop("POST_PROCESS_MODE", None)
        try:
            assert get_post_process_mode() == "code"
        finally:
            if old is not None:
                os.environ["POST_PROCESS_MODE"] = old

    def test_hybrid_from_env(self):
        os.environ["POST_PROCESS_MODE"] = "hybrid"
        assert get_post_process_mode() == "hybrid"

    def test_llm_from_env(self):
        os.environ["POST_PROCESS_MODE"] = "llm"
        assert get_post_process_mode() == "llm"


class TestPostProcessOpencode:
    def test_code_mode_fallback(self):
        from pdf_to_latex.opencode_post import post_process_opencode

        result = post_process_opencode("test\n\ntext", mode="code")
        assert "test text" in result

    def test_hybrid_mode_runs_and_cleans_up(self):
        from pdf_to_latex.opencode_post import post_process_opencode

        result = post_process_opencode("intro\n\n1. Soal\n\nlanjutan\n\n2. Soal kedua", mode="hybrid")
        assert "\\begin{enumerate}" in result
        assert "% Nomor 1" in result
        assert "\\item" in result

    def test_llm_mode_runs(self):
        from pdf_to_latex.opencode_post import post_process_opencode

        result = post_process_opencode("1. Tes\n\n2. Tes dua", mode="llm")
        assert "\\begin{enumerate}" in result or "1." in result
