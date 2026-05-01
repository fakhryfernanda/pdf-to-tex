import re


SECTION_KEYWORDS = ["PEMBAHASAN", "PENYELESAIAN", "KUNCI JAWABAN", "JAWABAN"]


def _segment_class(seg: str) -> str:
    if seg.startswith("\\["):
        return "formula"
    if seg.startswith("\\begin{center}"):
        return "placeholder"
    if seg.startswith("\\subsection*"):
        return "section"
    if re.match(r"\d+[\.\)]\s", seg):
        return "numbered"
    if re.match(r"[A-E][\.\)]\s", seg):
        return "mc"
    if re.match(r"^[A-Z \./]+ \| \d{4}-\d{4} \| \d+$", seg.strip()):
        return "footer"
    return "text"


def remove_footers(text: str) -> str:
    segments = text.split("\n\n")
    result = [s for s in segments if _segment_class(s) != "footer"]
    return "\n\n".join(result)


def join_lines(text: str) -> str:
    segments = text.split("\n\n")
    result = []
    for seg in segments:
        seg = seg.strip()
        if not seg:
            continue
        cls = _segment_class(seg)
        if cls == "footer":
            continue
        if result:
            prev = result[-1]
            prev_cls = _segment_class(prev)
            should = _should_join(prev_cls, cls, prev, seg)
            if should:
                result[-1] += " " + seg
                continue
        result.append(seg)
    return "\n\n".join(result)


def _should_join(prev_cls: str, curr_cls: str, prev: str, curr: str) -> bool:
    if prev_cls == "formula" or curr_cls == "formula":
        return False
    if prev_cls == "placeholder" or curr_cls == "placeholder":
        return False
    if prev_cls == "section" or curr_cls == "section":
        return False
    if curr_cls in ("numbered", "mc"):
        return False
    if prev.rstrip()[-1:] in ".?!":
        return False
    if curr[0].isupper():
        return False
    if curr.isupper() and len(curr) > 3:
        return False
    return True


def detect_sections(text: str) -> list[tuple[str, str]]:
    segments = text.split("\n\n")
    sections = []
    current = []
    current_label = "Soal"

    for seg in segments:
        stripped = seg.strip()
        is_keyword = stripped.upper() in SECTION_KEYWORDS or stripped in SECTION_KEYWORDS
        if is_keyword:
            if current:
                sections.append((current_label, "\n\n".join(current)))
                current = []
            current_label = "Pembahasan"
            continue
        current.append(seg)

    if current:
        sections.append((current_label, "\n\n".join(current)))

    if len(sections) <= 1:
        return [(sections[0][0], sections[0][1])] if sections else []

    return sections


def wrap_sections(sections: list[tuple[str, str]]) -> str:
    if len(sections) <= 1:
        return sections[0][1] if sections else ""

    parts = []
    for label, content in sections:
        parts.append(f"\\section*{{{label}}}")
        parts.append(content)
    return "\n\n".join(parts)


def enumerate_numbered(text: str) -> str:
    segments = text.split("\n\n")
    result = []
    in_enum = False
    enum_items = []

    def flush_enum():
        nonlocal in_enum, enum_items
        if enum_items:
            result.append("\\begin{enumerate}")
            result.extend(enum_items)
            result.append("\\end{enumerate}")
            enum_items = []
        in_enum = False

    for seg in segments:
        cls = _segment_class(seg)
        if cls == "numbered":
            flush_enum()
            in_enum = True
            num = re.match(r"(\d+)[\.\)]", seg).group(1)
            body = re.sub(r"^\d+[\.\)]\s*", "", seg)
            enum_items.append(f"% Nomor {num}")
            enum_items.append(f"\\item {body}")
        elif cls == "mc" and in_enum:
            enum_items.append(f"  {seg}")
        else:
            flush_enum()
            result.append(seg)

    flush_enum()
    return "\n\n".join(result)


def post_process(text: str) -> str:
    text = remove_footers(text)
    text = join_lines(text)
    sections = detect_sections(text)
    text = wrap_sections(sections)
    text = enumerate_numbered(text)
    return text
