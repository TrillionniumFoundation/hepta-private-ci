"""Audit paths and changed HCSN source objects on top of the audited branch manifest."""

import collections
import difflib
import hashlib
import json
from pathlib import Path
from pathlib import PurePosixPath
import re
import sys
from inventory import BASE, MATCH, current_heads, git
from sources import EXT, TERMS


def difference(ids):
    old = current_heads()
    if any(not re.fullmatch(b"[a-f0-9]{40}", k) for k in ids):
        raise ValueError("invalid commit list")
    delta = []
    for tag, i, j, k, l in difflib.SequenceMatcher(None, old, ids, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        # Preserve order when several references are inserted at the same gap.
        # Applying these edits in reverse uses the same original insertion index.
        for offset, x in enumerate(ids[k:l]):
            start = min(i + offset, j)
            end = min(start + 1, j)
            delta.append([start, end, [x.decode()]])
        for start in range(i + l - k, j):
            delta.append([start, start + 1, []])
    rebuilt = old.copy()
    for i, j, values in reversed(delta):
        rebuilt[i:j] = [x.encode() for x in values]
    if rebuilt != ids:
        raise ValueError("reference order mismatch")
    return delta


def paths(commit):
    result = {}
    for row in git("ls-tree", "--full-tree", "-rz", commit).split(b"\0"):
        if row:
            fmt, name = row.split(b"\t", 1)
            mode, kind, oid = fmt.split()
            result[name] = (mode, kind, oid)
    return result


def relevant(items):
    return {
        oid
        for name, (_, kind, oid) in items.items()
        if kind == b"blob"
        and MATCH.search(name)
        and PurePosixPath(name.decode()).suffix.lower() in EXT
    }


def audit(delta, manifest=False):
    old = current_heads()
    ids = old.copy()
    for i, j, vals in reversed(delta):
        ids[i:j] = [x.encode() for x in vals]
    new_hash = hashlib.sha256(b"".join(x + b"\n" for x in ids)).hexdigest()
    rows = []
    selected = set()
    for i, j, vals in delta:
        assert j - i in (0, 1) and (len(vals) == 1 or j > i and not vals)
        parent = old[i] if j > i else BASE.encode()
        start = paths(parent)
        end = paths(vals[0]) if vals else {}
        changed = [
            name for name in sorted(set(start) | set(end)) if start.get(name) != end.get(name)
        ]
        prev = relevant(start)
        new = relevant(end)
        selected.update(new - prev)
        rows.append(
            dict(
                base=parent.decode(),
                tip=vals[0] if vals else None,
                files=len(end),
                changed=len(changed),
                matched=sum(bool(MATCH.search(name)) for name in changed),
                source_added=len(new - prev),
                source_removed=len(prev - new),
            )
        )
    objects = sorted(selected)
    if manifest:
        print("\n".join(k.decode() for k in objects))
        return
    mentions = collections.Counter()
    index = hashlib.sha256()
    count = 0
    for oid in objects:
        data = git("cat-file", "blob", oid)
        if (
            hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest().encode()
            != oid
        ):
            raise ValueError("bad object")
        count += len(data)
        index.update(oid + b"\0" + hashlib.sha256(data).digest())
        for k, p in TERMS.items():
            mentions[k] += bool(re.search(p, data.decode(errors="replace"), re.I))
    report = dict(
        delta=delta,
        total=len(ids),
        unique=len(set(ids)),
        sha256=new_hash,
        comparisons=rows,
        sources=len(objects),
        bytes=count,
        index=index.hexdigest(),
        mentions=mentions,
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    edits = (
        json.loads(Path("branch_refresh.json").read_text())["delta"]
        if len(sys.argv) == 1
        else difference([r.split()[0] for r in Path(sys.argv[1]).read_bytes().splitlines()])
    )
    audit(edits, "--manifest" in sys.argv)
