import json
import sys
import re
from pathlib import Path

def clean_text(text: str) -> str:
    # Convert surya inline tags to markdown
    text = re.sub(r'<b>(.*?)</b>', r'**\1**', text)
    text = re.sub(r'<i>(.*?)</i>', r'*\1*', text)
    # Remove stray tags
    text = re.sub(r'<[^>]+>', '', text)
    return text.strip()

def convert(json_path: str, out_path: str | None = None):
    with open(json_path) as f:
        data = json.load(f)

    lines = []
    for doc_name, pages in data.items():
        lines.append(f"# {doc_name}\n")
        for page_idx, page in enumerate(pages, 1):
            lines.append(f"## Halaman {page_idx}\n")
            for line in page.get("text_lines", []):
                text = clean_text(line.get("text", ""))
                if text:
                    lines.append(text)
            lines.append("")

    output = "\n".join(lines)

    if out_path is None:
        out_path = Path(json_path).with_suffix(".md")

    Path(out_path).write_text(output, encoding="utf-8")
    print(f"Saved to {out_path}")

if __name__ == "__main__":
    json_file = sys.argv[1] if len(sys.argv) > 1 else "output/soal/results.json"
    out_file = sys.argv[2] if len(sys.argv) > 2 else None
    convert(json_file, out_file)
