import re


SECTION_KEYWORDS = ["PEMBAHASAN", "PENYELESAIAN", "KUNCI JAWABAN", "JAWABAN"]
GARBAGE_PATTERNS = [
    re.compile(r"^By \w+$", re.I),
    re.compile(r"^\d+ \| \d+$"),
    re.compile(r"^[A-Z]\d+ \| \d+$"),
    re.compile(r"^\d+\)$"),
    re.compile(r"^\d+\.$"),
    re.compile(r"^[A-E]\.\s*\d*$"),
    re.compile(r"^[A-E]\.\s*\d+\s+\d+$"),
    re.compile(r"^\d+\s+\d+$"),
]


def _segment_class(seg: str) -> str:
    if seg.startswith("\\["):
        return "formula"
    if seg.startswith("\\begin{center}"):
        return "placeholder"
    if seg.startswith("\\subsection*") or seg.startswith("\\section*"):
        return "section"
    if re.match(r"\d+[\.\)](\s|$)", seg):
        return "numbered"
    if re.match(r"[A-E][\.\)]\s", seg):
        return "mc"
    if _is_garbage(seg):
        return "garbage"
    if re.match(r"^[A-Z \./]+ \| \d{4}-\d{4} \| \d+$", seg.strip()):
        return "footer"
    return "text"


def _is_garbage(seg: str) -> bool:
    s = seg.strip()
    if not s:
        return True
    for pat in GARBAGE_PATTERNS:
        if pat.match(s):
            return True
    return False


def remove_footers(text: str) -> str:
    segments = text.split("\n\n")
    result = [s for s in segments if _segment_class(s) not in ("footer", "garbage")]
    return "\n\n".join(result)


def reposition_markers(text: str) -> str:
    paragraphs = text.split("\n\n")
    fixed = []
    carry = None
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        m = re.match(r"^(\d+)[\.\)]\s*(.*)$", para)
        if m:
            body = m.group(2).strip()
            if body:
                if carry:
                    fixed.append(carry)
                carry = None
                fixed.append(para)
            else:
                if carry:
                    fixed.append(carry)
                carry = para
            continue
        if carry:
            para = carry + " " + para
            carry = None
        fixed.append(para)
    if carry:
        fixed.append(carry)
    return "\n\n".join(fixed)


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
            # If current is garbage and prev is text, still keep separate
            # so reposition_markers can fix it later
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
    if curr_cls == "garbage":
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
    pending_num = None

    def flush_enum():
        nonlocal in_enum, enum_items, pending_num
        if pending_num is not None:
            if not in_enum:
                in_enum = True
            enum_items.append(f"% Nomor {pending_num}")
            enum_items.append("\\item ")
            pending_num = None
        if enum_items:
            result.append("\\begin{enumerate}")
            result.extend(enum_items)
            result.append("\\end{enumerate}")
            enum_items = []
        in_enum = False

    def start_item(num, body):
        nonlocal in_enum
        if not in_enum:
            in_enum = True
        enum_items.append(f"% Nomor {num}")
        enum_items.append(f"\\item {body}")

    for seg in segments:
        cls = _segment_class(seg)

        if cls == "numbered":
            m = re.match(r"(\d+)[\.\)]\s*(.*)", seg)
            num = m.group(1)
            body = m.group(2).strip()
            if pending_num is not None:
                flush_enum()
                pending_num = None
            if body:
                start_item(num, body)
            else:
                pending_num = num
            continue

        if pending_num is not None:
            if cls == "text":
                start_item(pending_num, seg)
                pending_num = None
                continue
            if cls == "mc":
                start_item(pending_num, "")
                enum_items.append(f"  {seg}")
                pending_num = None
                continue
            flush_enum()

        if cls == "mc" and in_enum:
            enum_items.append(f"  {seg}")
            continue

        if cls == "text" and in_enum:
            last = enum_items.pop()
            enum_items.append(last + " " + seg)
            continue

        flush_enum()
        result.append(seg)

    if pending_num is not None:
        start_item(pending_num, "")
    flush_enum()
    return "\n\n".join(result)


def post_process(text: str) -> str:
    text = remove_footers(text)
    text = join_lines(text)
    text = reposition_markers(text)
    sections = detect_sections(text)
    text = wrap_sections(sections)
    text = enumerate_numbered(text)
    return text
