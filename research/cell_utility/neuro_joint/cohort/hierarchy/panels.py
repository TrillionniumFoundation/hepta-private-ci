"""Post-call panels. Determine coverage first and only project the requested partition."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from transfer_domain.methods.model import DEV
from ...relay.source_credit.panels import read_blob
from ..samples import CHUNK, check, history, parse, source_prefix

SEED = 26122820
PANELS = ("original", "test", "dev")


@dataclass
class Panel:
    local: np.ndarray
    held: list
    data: dict
    meta: dict


def documents(repo, split):
    if split == "test":
        yield from events.data(repo, split)
        return
    check(split == "dev" and events.git(repo, "rev-parse", events.REV+":dev").decode().strip() == DEV, "dev")
    files = events.git(repo, "ls-tree", DEV).decode().splitlines()
    names = [(name, oid) for _, _, oid, name in map(str.split, files) if name != "schema.json"]
    check([k for k, _ in names] == [f"dialogues_{i:03d}.json" for i in range(1, 21)], "dev files")
    for name, oid in names:
        raw = read_blob(repo, oid)
        yield name, sha256(raw).hexdigest(), json.loads(raw)


def additional(repo, original, scoring=False):
    seen, known = set(), set()
    for _, _, rows in events.data(repo, "train"):
        for row in rows:
            seen.add(history(row))
            known.add(source_prefix(row)[0])
    check(len(known) == 26 and root(sorted(seen)) == original.meta["histories"], "train")
    outputs = {}
    for split, size in (("test", 14), ("dev", 8)):
        groups, files, keys = defaultdict(list), {}, {}
        repeats = overlap = absent = uid = 0
        for name, digest, rows in documents(repo, split):
            files[name] = digest
            for row in rows:
                key = history(row)
                index = uid
                uid += 1
                if key in seen:
                    repeats += 1
                    continue
                seen.add(key)
                first = source_prefix(row)
                if first is None:
                    absent += 1
                    continue
                if first[0] in known:
                    overlap += 1
                    continue
                keys[index] = key
                groups[first[0]].append(index)
        check(len(groups) == size, "new first-service count")
        order = np.random.default_rng([SEED, size]).permutation(sorted(groups))
        tables = [sorted(groups[k], key=lambda ix: root([SEED, split, keys[ix]])) for k in order]
        local = np.array([g[:CHUNK] for g in tables])
        held = [np.array(g[CHUNK:]) for g in tables]
        check(local.shape == (size, CHUNK) and all(len(g) > 0 for g in held), "sizes")
        first, rest = set(local.ravel()), set(np.concatenate(held))
        check(first.isdisjoint(rest) and first | rest == keys.keys(), "separation")
        allowed = rest if scoring else first
        data, verified, uid = {}, {}, 0
        for name, digest, rows in documents(repo, split):
            verified[name] = digest
            for row in rows:
                if uid in allowed:
                    check(history(row) == keys[uid], "roster changed")
                    data[uid] = parse(row)
                uid += 1
        check(data.keys() == allowed and files == verified, "isolated projection")
        meta = dict(files=root(files), sources=size, raw=uid, repeated=repeats, seen_service=overlap,
                    absent=absent, train=len(first), held=len(rest), sizes=list(map(len, held)),
                    assignment=root([[keys[ix] for ix in g] for g in tables]))
        outputs[split] = Panel(local, held, data, meta)
    return outputs
