import re
from html.parser import HTMLParser


class _TagStripper(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self) -> str:
        return "".join(self.parts)


def strip_surya_tags(text: str) -> str:
    """Strip Surya HTML-like tags, preserving inner text content.

    Uses html.parser.HTMLParser to handle valid, malformed, and nested tags.
    Unknown/invalid tags are stripped; inner text is always preserved.
    """
    stripper = _TagStripper()
    stripper.feed(text)
    return stripper.get_text()


_TAG_MAP = {
    "math": ("$", "$"),
    "b": ("\\textbf{", "}"),
    "i": ("\\textit{", "}"),
}


class _TagConverter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []
        self._open_stack = []  # (tag, index_in_parts)

    def handle_starttag(self, tag, attrs):
        if tag in _TAG_MAP:
            open_delim, _close_delim = _TAG_MAP[tag]
            self._open_stack.append((tag, len(self.parts)))
            self.parts.append(open_delim)

    def handle_endtag(self, tag):
        if tag in _TAG_MAP:
            _open_delim, close_delim = _TAG_MAP[tag]
            if self._open_stack and self._open_stack[-1][0] == tag:
                self._open_stack.pop()
                self.parts.append(close_delim)
            else:
                self.parts.append(close_delim)

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self) -> str:
        # remove unmatched opening delimiters
        bad_indices = {idx for _tag, idx in self._open_stack}
        return "".join(p for i, p in enumerate(self.parts) if i not in bad_indices)


def convert_surya_tags_to_latex(text: str) -> str:
    """Convert Surya HTML-like tags to LaTeX equivalents.

    Mapping:
      <math>...</math> → $...$
      <b>...</b>       → \\textbf{...}
      <i>...</i>       → \\textit{...}
      Unknown tags     → stripped, content preserved.
    """
    converter = _TagConverter()
    converter.feed(text)
    return converter.get_text()


_LATEX_SPECIAL_RE = re.compile(r"(?<!\\)([%&_#{}])")


def _escape_non_math(segment: str) -> str:
    return _LATEX_SPECIAL_RE.sub(r"\\\1", segment)


def escape_latex_outside_math(text: str) -> str:
    """Escape LaTeX special characters only outside $...$ inline math blocks.

    Characters escaped (only in non-math segments):
      % & _ # { }
    Content inside $...$ blocks is left unchanged.
    Already-escaped characters (preceded by \\) are not double-escaped.
    """
    segments = text.split("$")
    parts = [_escape_non_math(seg) if i % 2 == 0 else seg for i, seg in enumerate(segments)]
    return "$".join(parts)
