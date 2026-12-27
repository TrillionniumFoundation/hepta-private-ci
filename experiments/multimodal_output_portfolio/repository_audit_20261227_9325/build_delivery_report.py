#!/usr/bin/env python3
"""Combine the five current audit chapters; never modify their originals.

The caller supplies the exact published commit containing the source chapters.
This offline builder pins relative evidence links to that commit. It does not
fetch or certify a remote publication. Output is create-only and deterministic.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import posixpath
import re
from urllib.parse import quote, urlsplit, urlunsplit


REPORT_DIR = Path(__file__).resolve().parent
REPO_ROOT = REPORT_DIR.parents[2]
REPOSITORY = "https://github.com/TrillionniumFoundation/hepta-private-ci"
CHAPTERS = (
    "01_SCOPE_ZH.md", "02_MODEL_ZH.md", "03_RESULTS_ZH.md",
    "04_ARCHITECTURE_ZH.md", "05_EXECUTION_AND_GAPS_ZH.md",
)
TITLE = "Hepta 全模态输出组合：全仓审计、数学模型与训练推理实施报告"
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
ATX = re.compile(r"^( {0,3})(#{1,6})(?=\s|$)")


def commit_argument(value: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise argparse.ArgumentTypeError("--commit requires exactly 40 lowercase hexadecimal digits")
    return value


def pinned_link(destination: str, chapter: Path, commit: str) -> str:
    """Keep external URLs fixed; resolve repository links from their chapter."""
    if not destination or SCHEME.match(destination) or destination.startswith("//"):
        return destination
    decoded = re.sub(r"\\([\\() ])", r"\1", destination)
    parsed = urlsplit(decoded)
    source = chapter.relative_to(REPO_ROOT).as_posix()
    if not parsed.path:
        relative = source
    elif parsed.path.startswith("/"):
        relative = posixpath.normpath(parsed.path.lstrip("/"))
    else:
        relative = posixpath.normpath(posixpath.join(posixpath.dirname(source), parsed.path))
    if relative == ".." or relative.startswith("../"):
        raise ValueError("Evidence link escapes the repository: " + destination)
    local = REPO_ROOT / relative
    is_directory = (parsed.path.endswith("/") or local.is_dir()
                    or (not local.exists() and not PurePosixPath(relative).suffix))
    kind = "tree" if is_directory else "blob"
    path = "/TrillionniumFoundation/hepta-private-ci/" + kind + "/" + commit
    if relative != ".":
        path += "/" + quote(relative, safe="/%:@!$&'()*+,;=-._~")
    return urlunsplit(("https", "github.com", path, parsed.query, parsed.fragment))


def destination_span(text: str, start: int) -> tuple[int, int] | None:
    """Locate one Markdown destination, leaving brackets and optional title intact."""
    while start < len(text) and text[start] in " \t":
        start += 1
    if start >= len(text):
        return None
    if text[start] == "<":
        end = text.find(">", start + 1)
        return (start + 1, end) if end >= 0 else None
    depth = 0
    i = start
    while i < len(text):
        char = text[i]
        if char == "\\" and i + 1 < len(text):
            i += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                break
            depth -= 1
        elif char.isspace() and depth == 0:
            break
        i += 1
    return start, i


def rewrite_links(line: str, chapter: Path, commit: str) -> str:
    spans: list[tuple[int, int]] = []
    reference = re.match(r"^ {0,3}\[[^\]\n]+\]:[ \t]*", line)
    if reference:
        span = destination_span(line, reference.end())
        if span:
            spans.append(span)
    else:
        i = 0
        while i < len(line):
            if line[i] == "`":
                end = i + 1
                while end < len(line) and line[end] == "`":
                    end += 1
                delimiter = line[i:end]
                closing = line.find(delimiter, end)
                i = closing + len(delimiter) if closing >= 0 else end
                continue
            if line.startswith("](", i):
                span = destination_span(line, i + 2)
                if span:
                    spans.append(span)
                    i = max(i + 2, span[1])
                    continue
            i += 1
    for begin, end in reversed(spans):
        line = line[:begin] + pinned_link(line[begin:end], chapter, commit) + line[end:]
    return line


def render_chapter(text: str, chapter: Path, commit: str) -> str:
    """Demote Markdown headings once, preserving complete fenced code verbatim."""
    lines = text.splitlines(keepends=True)
    output: list[str] = []
    fence: tuple[str, int] | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        marker = FENCE.match(line)
        if fence is not None:
            output.append(line)
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
            i += 1
            continue
        if marker:
            fence = marker[1][0], len(marker[1])
            output.append(line)
            i += 1
            continue
        if line.startswith(("    ", "\t")):
            output.append(line)
            i += 1
            continue
        heading = ATX.match(line)
        if heading:
            if len(heading[2]) == 6:
                raise ValueError("A sixth-level heading cannot be demoted within Markdown: " + str(chapter))
            line = line[:heading.end(1)] + "#" + line[heading.end(1):]
        elif line.strip() and i + 1 < len(lines) and not line.lstrip().startswith((">", "- ", "* ", "+ ")):
            underline = re.fullmatch(r" {0,3}(=+|-+)[ \t]*\r?\n?", lines[i + 1])
            if underline:
                level = "##" if underline[1][0] == "=" else "###"
                line = level + " " + line.strip() + "\n"
                i += 1
        output.append(rewrite_links(line, chapter, commit))
        i += 1
    if fence is not None:
        raise ValueError("Unclosed Markdown code fence: " + str(chapter))
    return "".join(output).rstrip() + "\n"


def build_document(commit: str) -> str:
    commit_argument(commit)
    chapters = [(REPORT_DIR / name, (REPORT_DIR / name).read_bytes()) for name in CHAPTERS]
    intro = ["# " + TITLE, "", "交付链接快照：[" + commit + "](" + REPOSITORY + "/commit/" + commit + ")。",
        "", "## 阅读范围与证据索引", "",
        "本报告完整汇集五个原始章节，依次说明审计范围、正式模型、实际结果、实施架构及剩余缺口。"
        "全仓路径覆盖、重点源码审查、有限工作负载资格和模型能力评价按正文各自的范围解释。"
        "所有结果以对应的原始记录与独立读回为依据；未完成事项保留在第五章。",
        "", "相对证据链接固定到上述交付提交；正文已有的历史提交和外部文献链接保留原址。"
        "以下 SHA-256 对应构建时读取的五份完整章节原字节。", "",
        "| 章节来源 | SHA-256 |", "|---|---|"]
    rendered = []
    for chapter, raw in chapters:
        text = raw.decode("utf-8")
        first = text.splitlines()[0]
        if not first.startswith("# "):
            raise ValueError("Each source chapter must begin with a first-level title: " + chapter.name)
        url = pinned_link(chapter.name, chapter, commit)
        intro.append("| [" + chapter.name + "](" + url + ") | `" + hashlib.sha256(raw).hexdigest() + "` |")
        rendered.append(render_chapter(text, chapter, commit))
    return "\n".join(intro) + "\n\n" + "\n".join(rendered)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True, type=commit_argument)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.output.is_absolute():
        parser.error("--output must be an absolute path")
    protected = {REPORT_DIR / name for name in CHAPTERS} | {Path(__file__).resolve()}
    if args.output.resolve() in protected:
        parser.error("The deliverable cannot replace a source chapter or this builder")
    result = build_document(args.commit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(result)
    print(str(args.output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
