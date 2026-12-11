"""Local primary-document parsing only. No model, sampling or scientific runs."""
from pathlib import Path
from html.parser import HTMLParser
import difflib
import hashlib
import json

ROOT = Path(__file__).resolve().parent


class TextAndLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.omit = 0
        self.text = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.omit += 1
        if tag == "a":
            attrs = dict(attrs)
            if attrs.get("href"):
                self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.omit -= 1

    def handle_data(self, data):
        if not self.omit:
            cleaned = " ".join(data.split())
            if cleaned:
                self.text.append(cleaned)


def pin(path):
    raw = path.read_bytes()
    return {"path": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    texts, links, pins = {}, {}, []
    for name in ("v1", "v2", "author_project"):
        path = ROOT / (name + ".html")
        if not path.exists():
            continue
        p = TextAndLinks()
        p.feed(path.read_text())
        text = "\n".join(p.text) + "\n"
        texts[name] = text
        target = ROOT / (name + "_extracted.txt")
        target.write_text(text)
        pins.extend([pin(path), pin(target)])
        links[name] = sorted(set(h for h in p.links if not h.startswith("#")))
    (ROOT / "PRIMARY_LINKS.json").write_text(json.dumps(links, indent=2, ensure_ascii=False) + "\n")
    a, b = texts["v1"], texts["v2"]
    aa, bb = a[a.rfind("\nAbstract\n"):], b[b.rfind("\nAbstract\n"):]
    if not aa.startswith("\nAbstract\n") or not bb.startswith("\nAbstract\n"):
        raise ValueError("actual Abstract body marker unavailable")
    diff = "".join(difflib.unified_diff(a.splitlines(True), b.splitlines(True), fromfile="v1", tofile="v2", n=3))
    (ROOT / "v1_to_v2.diff").write_text(diff)
    comparison = {
        "scope": "HTML text extraction; not TeX or figure-pixel identity",
        "v1_official_utc": "2026-11-23 17:53:12 UTC",
        "v2_official_utc": "2026-12-02 04:34:56 UTC",
        "body_from_last_standalone_Abstract_equal": aa == bb,
        "v1_body_sha256": hashlib.sha256(aa.encode()).hexdigest(),
        "v2_body_sha256": hashlib.sha256(bb.encode()).hexdigest(),
        "text_diff_bytes": len(diff.encode()),
        "inputs_and_extracted": pins,
        "scientific_execution": False,
    }
    (ROOT / "PRIMARY_VERSION_COMPARISON.json").write_text(json.dumps(comparison, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(comparison, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
