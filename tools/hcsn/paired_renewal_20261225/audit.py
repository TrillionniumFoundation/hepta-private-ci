"""Content scan of pinned main, structural census of every captured branch tip."""

import collections
import functools
import hashlib
import json
import re
import subprocess
import sys

BASE = "c85ff8b89a7111f5deb37e0c42434ab78dac2026"
TERMS = rb"hcsn|hepta[ _-]*continuous[ _-]*spik|free[ _-]*boundary|he[ _-]*xiong|rollover[ _-]*risk|hx_strip"
match = re.compile(TERMS, re.I).search


def git(*args):
    return subprocess.check_output(["git", "--no-lazy-fetch", *args])


def audit(ref):
    heads = git(
        "for-each-ref", "--format=%(objectname) %(tree) %(refname)", ref
    ).splitlines()
    if not heads:
        raise ValueError("capture the remote heads before running this command")
    commits, trees, names = zip(*(r.split(b" ", 2) for r in heads))
    prefix = ref.rstrip("/").encode() + b"/"
    if not all(n.startswith(prefix) for n in names):
        raise ValueError("use a single refs/remotes/<name> prefix")
    short = [n[len(prefix) :] for n in names]
    manifest = sorted(c + b" " + n for c, n in zip(commits, short))
    with subprocess.Popen(
        ["git", "--no-lazy-fetch", "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as batch:

        def read(sha, kind):
            batch.stdin.write(sha + b"\n")
            batch.stdin.flush()
            ident, actual, size = batch.stdout.readline().split()
            if ident != sha or actual != kind:
                raise ValueError((ident, actual))
            data = batch.stdout.read(int(size))
            if len(data) != int(size) or batch.stdout.read(1) != b"\n":
                raise IOError("truncated git object")
            return data

        @functools.cache
        def summarize(sha):
            raw, i, leaves, relevant, modules = read(sha, b"tree"), 0, 0, 0, 0
            while i < len(raw):
                j = raw.index(0, i)
                mode, name = raw[i:j].split(b" ", 1)
                oid = raw[j + 1 : j + 21].hex().encode()
                i = j + 21
                if mode == b"160000":
                    modules += 1
                    continue
                n, k, m = summarize(oid) if mode == b"40000" else (1, 0, 0)
                leaves += n
                relevant += n if match(name) else k
                modules += m
            return leaves, relevant, modules

        census = [summarize(t) for t in trees]
        by_name = [b"hcsn" in n.lower() for n in short]
        base_tree = git("rev-parse", BASE + "^{tree}").strip()
        main = collections.Counter()
        grouped = collections.Counter()
        selected = []
        for row in git("ls-tree", "-rz", BASE).split(b"\0")[:-1]:
            fields, path = row.split(b"\t", 1)
            mode, kind, sha = fields.split()
            if kind != b"blob":
                raise ValueError("review non-blob in main")
            content = read(sha, kind)
            main["paths"] += 1
            main["bytes"] += len(content)
            main["symlinks_as_link_text"] += mode == b"120000"
            main["contains_nul"] += b"\0" in content
            main["hcsn_path"] += b"hcsn" in path.lower()
            p, c = bool(match(path)), bool(match(content))
            main["path_match"] += p
            main["content_match"] += c
            main["content_only"] += c and not p
            if p or c:
                group = path.split(b"/")
                key = b"/".join(group[:2] if group[0] == b"codex-rs" else group[:1])
                grouped[key.decode()] += 1
                selected.append(row)
        batch.stdin.close()
        if batch.wait():
            raise RuntimeError("batch failed")
        assert summarize(base_tree) == (main["paths"], main["path_match"], 0)
        return dict(
            base=BASE,
            tree=base_tree.decode(),
            regex=TERMS.decode(),
            main=main,
            selected=len(selected),
            grouped=grouped,
            matching_manifest_sha256=hashlib.sha256(b"\0".join(selected)).hexdigest(),
            heads=len(heads),
            distinct_commits=len(set(commits)),
            distinct_trees=len(set(trees)),
            tree_objects=summarize.cache_info().currsize,
            named=sum(by_name),
            heads_with_matches=sum(k > 0 for n, k, m in census),
            matches_outside_named=sum(
                k > 0 and not flag for (_, k, _), flag in zip(census, by_name)
            ),
            leaf_occurrences=sum(n for n, _, _ in census),
            matching_occurrences=sum(k for _, k, _ in census),
            gitlinks_not_descended=sum(m for _, _, m in census),
            refs_sha256=hashlib.sha256(b"\n".join(manifest)).hexdigest(),
        )


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), indent=2, sort_keys=True))
