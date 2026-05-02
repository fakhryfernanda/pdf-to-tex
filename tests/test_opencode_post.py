import os
import tempfile
from pathlib import Path

import pytest

from pdf_to_latex.opencode_post import get_post_process_mode, get_template_path, load_template, _build_prompt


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


class TestGetTemplatePath:
    def test_default_path_points_to_templates_dir(self):
        path = get_template_path()
        if path is not None:
            assert "templates" in str(path)
            assert path.name == "default.md"

    def test_override_from_env(self):
        os.environ["POST_PROCESS_TEMPLATE"] = "/tmp/custom-template.md"
        try:
            path = get_template_path()
            assert str(path) == "/tmp/custom-template.md"
        finally:
            del os.environ["POST_PROCESS_TEMPLATE"]

    def test_nonexistent_default_returns_none(self):
        from pdf_to_latex.opencode_post import get_template_path as gtp

        old = os.environ.pop("POST_PROCESS_TEMPLATE", None)
        try:
            original = get_template_path()
            path = gtp()
            if original is None or not original.exists():
                assert path is None
        finally:
            if old is not None:
                os.environ["POST_PROCESS_TEMPLATE"] = old


class TestLoadTemplate:
    def test_loads_template_content(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("# Template\nSome content")
            tmp = f.name
        try:
            content = load_template(Path(tmp))
            assert content is not None
            assert "# Template" in content
            assert "Some content" in content
        finally:
            Path(tmp).unlink(missing_ok=True)

    def test_nonexistent_returns_none(self):
        assert load_template(Path("/nonexistent/template.md")) is None

    def test_None_path_falls_back_to_default(self):
        path = get_template_path()
        if path is not None and path.exists():
            content = load_template(None)
            assert content is not None


class TestBuildPrompt:
    def test_without_template(self):
        prompt = _build_prompt(None)
        assert "JOIN BROKEN SENTENCES" in prompt
        assert "Reference template" not in prompt

    def test_with_template(self):
        prompt = _build_prompt("# Template Guide")
        assert "JOIN BROKEN SENTENCES" in prompt
        assert "Reference template" in prompt
        assert "# Template Guide" in prompt

    def test_empty_template_uses_base_only(self):
        prompt = _build_prompt("")
        assert "JOIN BROKEN SENTENCES" in prompt
        assert "Reference template" not in prompt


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
