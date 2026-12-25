"""Read-only structural census at pinned branch tips and a byte scan of main."""
import collections
import functools
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

MAIN = "c85ff8b89a7111f5deb37e0c42434ab78dac2026"
ROOT = Path(__file__).resolve().parents[3]
HEAD = re.compile("hcsn|rrsnn|rollover|continuous[-_]?spik", re.I)
CONTENT = re.compile(rb"hcsn|rrsnn|continuous[ _-]?spik|he[ -](?:and )?xiong|rollover risk", re.I)
SOURCE = {".rs", ".py", ".c", ".cpp", ".h", ".hepta", ".hia", ".hiaasm", ".ts", ".js"}


def census(snapshot):
    refs = [line.split() for line in snapshot.read_bytes().splitlines() if line]
    tips = {sha for sha, _ in refs}
    if (MAIN.encode(), b"refs/heads/main") not in map(tuple, refs):
        raise ValueError("expected the original main ref")
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    stream = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def get(sha):
        stream.stdin.write(sha + b"\n")
        stream.stdin.flush()
        fields = stream.stdout.readline().split()
        if len(fields) != 3 or fields[0] != sha:
            raise ValueError(f"missing Git object {sha!r}")
        size = int(fields[-1])
        data = stream.stdout.read(size)
        if len(data) != size or stream.stdout.read(1) != b"\n":
            raise ValueError("truncated Git output")
        return data

    @functools.cache
    def tally(tree):
        data = get(tree)
        entries = hits = links = i = 0
        while i < len(data):
            j = data.index(0, i)
            mode, name = data[i:j].split(b" ", 1)
            sha = data[j+1:j+21].hex().encode()
            i = j + 21
            if mode == b"40000":
                n, h, l = tally(sha)
            elif mode == b"160000":
                n, h, l = 0, 0, 1
            else:
                n, h, l = 1, 0, 0
            entries += n
            hits += n if b"hcsn" in name.lower() else h
            links += l
        return entries, hits, links

    try:
        trees = {sha: get(sha).splitlines()[0].split()[1] for sha in sorted(tips)}
        sizes = {t: tally(t) for t in sorted(set(trees.values()))}
        main = trees[MAIN.encode()]
        paths = subprocess.check_output(["git", "ls-tree", "-rz", MAIN], cwd=ROOT, env=env)
        top, code, text = (collections.Counter() for _ in range(3))
        blobs, binary, total_size, utf8 = set(), 0, 0, 0
        for item in paths.split(b"\0")[:-1]:
            info, raw_path = item.split(b"\t", 1)
            _, kind, oid = info.split()
            if kind != b"blob":
                continue
            buf = get(oid)
            top[raw_path.split(b"/")[0].decode()] += 1
            total_size += len(buf)
            blobs.add(oid)
            try:
                if b"\0" in buf:
                    binary += 1
                    continue
                buf.decode("utf8")
            except UnicodeDecodeError:
                binary += 1
                continue
            utf8 += 1
            if CONTENT.search(buf):
                path = Path(raw_path.decode())
                area = "/".join(path.parts[:2])
                text[area] += 1
                if path.suffix in SOURCE:
                    code[area] += 1
        if sizes[main][0] != binary + utf8:
            raise ValueError("incomplete main traversal")
        return dict(main=MAIN, root_tree=main.decode(), entries=sizes[main],
                    main_unique_blobs=len(blobs), main_bytes=total_size, utf8_text=utf8,
                    binary_or_nonutf8=binary, top=dict(top.most_common(10)),
                    text_hits=dict(text.most_common()), source_hits=dict(code.most_common()),
                    ref_list_sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),
                    refs=len(refs), tips=len(tips), unique_root_trees=len(sizes),
                    visited_trees=tally.cache_info().currsize,
                    named_hcsn=sum(b"hcsn" in name.lower() for _, name in refs),
                    related_names=sum(bool(HEAD.search(name.decode())) for _, name in refs),
                    tips_with_hcsn_path=sum(sizes[t][1] > 0 for t in trees.values()),
                    max_hcsn_paths=max(s[1] for s in sizes.values()),
                    entry_order=["blob paths", "hcsn path subset", "gitlinks"])
    finally:
        stream.stdin.close()
        stream.wait()


if __name__ == "__main__":
    print(json.dumps(census(Path(sys.argv[1])), ensure_ascii=False, indent=2))
