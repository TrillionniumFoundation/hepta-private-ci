"""Whole main object inventory by subsystem and syntax checks without executing sources."""

import ast
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import warnings

from audit import BASE, match

ROOT = Path(__file__).resolve().parents[3]


def sections():
    rows = subprocess.check_output(
        ["git", "--no-lazy-fetch", "ls-tree", "-rz", BASE], cwd=ROOT
    )
    groups = collections.defaultdict(collections.Counter)
    extensions = collections.Counter()
    packages = collections.defaultdict(collections.Counter)
    python = []
    parsed = 0
    files = 0
    total = 0
    matched = 0
    with subprocess.Popen(
        ["git", "--no-lazy-fetch", "cat-file", "--batch"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as p:
        for r in rows.split(b"\0")[:-1]:
            meta, path = r.split(b"\t", 1)
            sha = meta.split()[-1]
            p.stdin.write(sha + b"\n")
            p.stdin.flush()
            head, kind, size = p.stdout.readline().split()
            if head != sha or kind != b"blob":
                raise RuntimeError("missing object")
            x = p.stdout.read(int(size))
            if p.stdout.read(1) != b"\n":
                raise ValueError("object stream")
            name = path.decode()
            selected = bool(match(path) or match(x))
            files += 1
            total += len(x)
            matched += int(selected)
            subs = name.split("/")
            stats = dict(files=1, bytes=len(x), selected=int(selected))
            groups[subs[0] if len(subs) > 1 else "(root)"].update(stats)
            if subs[0] == "codex-rs" and len(subs) > 2:
                packages[subs[1]].update(stats)
            ext = Path(name).suffix.lower() or "(none)"
            extensions[ext] += 1
            if ext == ".py":
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", SyntaxWarning)
                        ast.parse(x, filename=name)
                    parsed += 1
                except (SyntaxError, UnicodeError, ValueError) as e:
                    python.append(
                        dict(
                            path=name,
                            kind=type(e).__name__,
                            line=getattr(e, "lineno", None),
                        )
                    )
        p.stdin.close()
        if p.wait():
            raise RuntimeError("git batch")
    main = json.loads(Path(__file__).with_name("census.json").read_bytes())
    if (files, total, matched) != (
        main["main"]["paths"],
        main["main"]["bytes"],
        main["selected"],
    ):
        raise ValueError("different census")
    return dict(
        base=BASE,
        paths=files,
        bytes=total,
        matched=matched,
        ls_tree_sha256=hashlib.sha256(rows).hexdigest(),
        python=sys.version.split()[0],
        parsed=parsed,
        syntax=python,
        groups=groups,
        extensions=extensions,
        codex=packages,
    )


if __name__ == "__main__":
    print(json.dumps(sections(), indent=2, sort_keys=True, allow_nan=False))
