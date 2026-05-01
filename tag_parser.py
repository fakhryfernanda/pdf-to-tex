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
