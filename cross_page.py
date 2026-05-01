import re


def detect_dangling_line(last_line: str, first_line: str) -> bool:
    if not last_line or not first_line:
        return False
    if re.match(r"^\d+[\.\)]\s", first_line):
        return False
    if first_line.isupper() and len(first_line) > 2:
        return False
    if not last_line[-1] in ".?!:" and first_line[0].islower():
        return True
    if last_line[-1] == "-":
        return True
    return False


def merge_across_pages(
    pages_content: list[str],
    raw_pages: list[list[str]],
) -> list[str]:
    if len(pages_content) <= 1:
        return pages_content

    result = [pages_content[0]]
    for i in range(1, len(pages_content)):
        prev_raw = raw_pages[i - 1]
        curr_raw = raw_pages[i]
        prev_last = prev_raw[-1].strip() if prev_raw else ""
        curr_first = curr_raw[0].strip() if curr_raw else ""

        if detect_dangling_line(prev_last, curr_first):
            result[-1] += "\n\n" + pages_content[i]
        else:
            result.append(pages_content[i])

    return result
