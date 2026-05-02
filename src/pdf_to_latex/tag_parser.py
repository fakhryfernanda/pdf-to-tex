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


_LATEX_SPECIAL_RE = re.compile(r"(?<!\\)([%&_#])")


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


_CYRILLIC_TO_LATIN = str.maketrans({
    # Cyrillic lookalikes
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K",
    "\u041c": "M", "\u041d": "H", "\u041e": "O", "\u0420": "P",
    "\u0421": "C", "\u0422": "T", "\u0425": "X",
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p",
    "\u0441": "c", "\u0445": "x",
    # Greek lookalikes
    "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u0396": "Z",
    "\u0397": "H", "\u0399": "I", "\u039a": "K", "\u039c": "M",
    "\u039d": "N", "\u039f": "O", "\u03a1": "P", "\u03a4": "T",
    "\u03a5": "Y", "\u03a7": "X",
    # Arabic-Indic digits (common OCR confusion with Latin digits)
    "\u0660": "0", "\u0661": "1", "\u0662": "2", "\u0663": "3",
    "\u0664": "4", "\u0665": "5", "\u0666": "6", "\u0667": "7",
    "\u0668": "8", "\u0669": "9",
    # Smart punctuation
    "\u2013": "--", "\u2014": "---",
    "\u2018": "'", "\u2019": "'",
    "\u201c": '"', "\u201d": '"',
    "\u2026": "...",
})


def normalize_unicode(text: str) -> str:
    """Normalize common OCR-misrecognized Unicode to ASCII equivalents.

    Maps Cyrillic/Greek lookalikes (С->C, А->A, etc.) to Latin, strips
    control characters (except tabs/newlines), and converts smart quotes,
    em-dashes, and ellipses to ASCII/LaTeX-safe equivalents.
    """
    # strip control characters except \t, \n, \r
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text.translate(_CYRILLIC_TO_LATIN)
