"""Select unique implementation and documentation blobs under HCSN-related paths."""

import ast
from collections import Counter
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from inventory import ROOT

TARGET = re.compile(
    rb"hcsn|rrsnn|continuous[-_]?spik|hepta[-_]neuron|hepta[-_]wsp|weight[-_]space|rollover",
    re.I,
)
TYPES = {
    b"rs",
    b"py",
    b"md",
    b"rst",
    b"hepta",
    b"hia",
    b"hiaasm",
    b"cu",
    b"cpp",
    b"c",
    b"h",
    b"tex",
}
TERMS = {
    "smooth": r"smooth.{0,6}past|smooth.{0,4}fit|光滑[粘拼]贴|光滑拼接".encode(),
    "erlang": r"erlang|爱尔朗".encode(),
    "erlang_maturity": r"(?:erlang|爱尔朗).{0,60}(?:到期|期限|maturit)|(?:到期|期限|maturit).{0,60}(?:erlang|爱尔朗)".encode(),
    "first_passage": r"first.?passage|first.?hit|首达".encode(),
    "editing": r"weight.?edit|weight.?space|改权|权重编辑".encode(),
    "surrogate": r"surrogate|替代梯度".encode(),
    "transformer": r"transformer".encode(),
}


def select(stream, snapshot):
    def read(sha):
        stream.stdin.write(sha + b"\n")
        stream.stdin.flush()
        parts = stream.stdout.readline().split()
        if len(parts) != 3 or parts[0] != sha:
            raise ValueError("missing commit or tree")
        buf = stream.stdout.read(int(parts[2]))
        if stream.stdout.read(1) != b"\n":
            raise ValueError("framing error")
        return buf

    sources = {}

    @cache
    def visit(tree, active):
        data = read(tree)
        i = 0
        while i < len(data):
            j = data.index(0, i)
            mode, name = data[i:j].split(b" ", 1)
            oid = data[j + 1 : j + 21].hex().encode()
            i = j + 21
            matched = active or bool(TARGET.search(name))
            if mode == b"40000":
                visit(oid, matched)
            elif matched and mode in (b"100644", b"100755"):
                ext = name.lower().rsplit(b".", 1)[-1]
                if ext in TYPES:
                    sources.setdefault(oid, set()).add(ext.decode())

    for tip in sorted({s.split()[0] for s in snapshot.read_bytes().splitlines() if s}):
        visit(read(tip).splitlines()[0].split()[1], False)
    return sources


def inspect(stream, sources):
    counts, kinds = Counter(), Counter()
    failures = []
    keywords = {k: re.compile(v, re.I) for k, v in TERMS.items()}
    for sha, suffixes in sorted(sources.items()):
        stream.stdin.write(sha + b"\n")
        stream.stdin.flush()
        header = stream.stdout.readline().split()
        if len(header) != 3 or header[0] != sha or header[1] != b"blob":
            raise ValueError("missing source blob")
        data = stream.stdout.read(int(header[2]))
        if stream.stdout.read(1) != b"\n":
            raise ValueError("framing error")
        counts["bytes"] += len(data)
        kinds.update(suffixes)
        try:
            s = data.decode()
        except UnicodeError:
            counts["nonutf8"] += 1
            continue
        counts["texts"] += 1
        if "py" in suffixes:
            try:
                ast.parse(s)
                counts["python_parse"] += 1
            except (SyntaxError, ValueError, RecursionError) as error:
                failures.append(
                    dict(
                        oid=sha.decode(),
                        kind=type(error).__name__,
                        line=getattr(error, "lineno", None),
                    )
                )
                counts["python_parse_failed"] += 1
        for k, rx in keywords.items():
            counts[k] += int(bool(rx.search(data)))
    return dict(
        sources=len(sources),
        parse_errors=failures,
        types=dict(kinds),
        metrics=dict(counts),
        selection_sha256=hashlib.sha256(
            b"\n".join(sorted(sources)) + b"\n"
        ).hexdigest(),
    )


if __name__ == "__main__":
    with subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
    ) as cat:
        src = select(cat, Path(sys.argv[1]))
        if len(sys.argv) == 3:
            Path(sys.argv[2]).write_bytes(b"\n".join(sorted(src)) + b"\n")
        else:
            print(json.dumps(inspect(cat, src), indent=2))
        cat.stdin.close()
