"""Roster metadata are separated from the post-call labels used to fit and score."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from prefix import root
from transfer_domain.dialogue import events

SEED = 26122801
SOURCES, ROUNDS, CHUNK, EVAL = 26, 32, 16, 32
POOLS = (26, 52, 104)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


@dataclass
class Split:
    local: np.ndarray
    held: np.ndarray
    donor: np.ndarray
    targets: np.ndarray
    providers: np.ndarray
    meta: dict


def source_prefix(row):
    """Return the first *completed* request's service and prior scored row count."""
    count, last_user = 0, False
    for j, turn in enumerate(row["turns"]):
        if turn["speaker"] == "USER":
            last_user = True
            continue
        check(turn["speaker"] == "SYSTEM", "speaker")
        count += int(last_user)
        last_user = False
        calls = [f for f in turn["frames"] if f.get("service_call") is not None]
        if calls:
            later = row["turns"][j+1:]
            if any(a["speaker"] == "USER" and b["speaker"] == "SYSTEM"
                   for a, b in zip(later, later[1:])):
                return calls[0]["service"], count
            return None
    return None


def history(row):
    return root([events.tokens(t["utterance"]) for t in row["turns"] if t["speaker"] == "USER"])


def partition(roster, keys):
    """Only the partitioner and identity diagnostic can see service membership."""
    targets = np.random.default_rng([SEED, 1]).permutation(SOURCES)
    lanes = np.random.default_rng([SEED, 2])
    providers = np.concatenate([lanes.permutation(SOURCES) for _ in range(4)])
    sizes = [len(roster[k]) for k in sorted(roster)]
    check(len(sizes) == SOURCES and min(sizes) >= 135, "source counts")
    local, held, supply = [], [], []
    for j, name in enumerate(sorted(roster)):
        ordered = sorted(roster[name], key=lambda i: root([SEED, keys[i]]))
        local.append(ordered[:CHUNK])
        held.append(ordered[CHUNK:CHUNK+EVAL])
        rest = np.array(ordered[CHUNK+EVAL:])
        rng = np.random.default_rng([SEED, 3, j])
        supply.append([rng.permutation(rest)[:4*CHUNK].reshape(4, CHUNK) for _ in range(ROUNDS)])
    local = np.array(local)[targets]
    held = np.array(held)[targets]
    raw = np.array(supply)
    donor = np.stack([raw[s, :, k//SOURCES] for k, s in enumerate(providers)], axis=1)
    check(all(len(np.unique(np.r_[local.ravel(), held.ravel(), d.ravel()])) ==
              local.size + held.size + d.size for d in donor), "overlap")
    check(not np.intersect1d(donor, held).size, "held reused")
    def digest(table):
        return root([keys[i] for i in table.ravel()])
    meta = dict(sizes=sizes, assignment=root([targets.tolist(), providers.tolist()]),
                local=digest(local), held=digest(held), donor=digest(donor),
                donor_distinct=int(len(np.unique(donor))),
                histories=root(sorted(keys.values())))
    return Split(local, held, donor, targets, providers, meta)


def roster(repo):
    sources, keys, files = defaultdict(list), {}, {}
    seen = set()
    count = repeats = skipped = 0
    for name, oid, rows in events.data(repo, "train"):
        files[name] = oid
        for row in rows:
            uid = count
            count += 1
            h = history(row)
            if h in seen:
                repeats += 1
                continue
            seen.add(h)
            descriptor = source_prefix(row)
            if descriptor is None:
                skipped += 1
                continue
            sources[descriptor[0]].append(uid)
            keys[uid] = h
    split = partition(sources, keys)
    split.meta.update(files=root(files), tree=events.TREE["train"], raw=count,
                      skipped=skipped, repeats=repeats)
    check(count == 16142 and len(keys) == 16142, "pinned coverage")
    return split


def parse(row):
    _, k = source_prefix(row)
    regular, _, h, _, _ = events.parse(row)
    check(h == history(row) and k < len(regular), "suffix alignment")
    suffix = regular[k:]
    x = np.array([np.r_[a, b, 1.] for a, b, _ in suffix])
    y = np.array([v for _, _, v in suffix], float)
    check(x.shape == (len(y), 321) and np.isfinite(x).all(), "projection")
    return x, y


def materialize(repo, split, held=False):
    allowed = set(split.held.ravel() if held else np.r_[split.local.ravel(), split.donor.ravel()])
    excluded = set(split.local.ravel()) | set(split.donor.ravel()) if held else set(split.held.ravel())
    check(allowed.isdisjoint(excluded), "label isolation")
    result, files = {}, {}
    i = 0
    for name, oid, rows in events.data(repo, "train"):
        files[name] = oid
        for row in rows:
            if i in allowed:
                result[i] = parse(row)
            i += 1
    check(result.keys() == allowed and root(files) == split.meta["files"], "changed data")
    return result
