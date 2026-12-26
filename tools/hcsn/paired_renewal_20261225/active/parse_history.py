"""Locate the exact two parser failures over the captured Git tree DAG."""

from hashlib import sha256
from functools import cache
from pathlib import Path
import json, subprocess, ast
from refresh import snapshot, fingerprint
from audit import git


def inventory():
    refs = "refs/remotes/review-hcsn-9"
    a = json.loads(Path("ninth_across.json").read_text())
    base = json.loads(Path("ninth_census.json").read_text())
    heads = snapshot(refs)
    assert fingerprint(heads) == base["refs_sha256"]
    keys = {x["oid"] for x in a["parse_errors"]}
    found = {k: {} for k in keys}
    for row in a["parse_errors"]:
        try:
            ast.parse(git("cat-file", "blob", row["oid"]))
        except SyntaxError as err:
            assert type(err).__name__ == row["kind"] and err.lineno == row["line"]
        else:
            raise AssertionError("error no longer reproduced")
    with subprocess.Popen(
        ["git", "--no-lazy-fetch", "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as r:

        @cache
        def locate(tree):
            r.stdin.write(tree + b"\n")
            r.stdin.flush()
            obj, kind, s = r.stdout.readline().split()
            assert obj == tree and kind == b"tree"
            data = r.stdout.read(int(s))
            assert r.stdout.read(1) == b"\n" and len(data) == int(s)
            z = []
            i = 0
            while i < len(data):
                q = data.index(0, i)
                mode, path = data[i:q].split(b" ", 1)
                oid = data[q + 1 : q + 21].hex()
                i = q + 21
                if mode == b"40000":
                    z.extend(
                        (oid2, path + b"/" + suffix)
                        for oid2, suffix in locate(oid.encode())
                    )
                elif oid in keys:
                    z.append((oid, path))
            return z

        for line in git(
            "for-each-ref", "--format=%(tree) %(refname)", refs
        ).splitlines():
            tree, ref = line.split(b" ", 1)
            label = ref[len(refs) + 1 :]
            for oid, path in locate(tree):
                found[oid].setdefault(path.decode(), []).append(label.decode())
        trees = locate.cache_info().currsize
        r.stdin.close()
        assert r.wait() == 0
    assert trees == base["tree_objects"] and all(found.values())
    out = {}
    for key, paths in sorted(found.items()):
        out[key] = {}
        for p, labels in paths.items():
            assert "main" not in labels
            ls = git("ls-tree", "--full-tree", base["base"], "--", p)
            out[key][p] = dict(
                count=len(labels),
                head=labels[0],
                sha=heads[labels[0].encode()].decode(),
                last=labels[-1],
                matched=sha256("\n".join(sorted(labels)).encode()).hexdigest(),
                main=ls.decode().strip(),
            )
    return dict(
        source=sha256(Path(__file__).read_bytes()).hexdigest(),
        trees=trees,
        refs=base["refs_sha256"],
        occurrences=out,
    )


if __name__ == "__main__":
    print(json.dumps(inventory(), separators=(",", ":"), allow_nan=False))
