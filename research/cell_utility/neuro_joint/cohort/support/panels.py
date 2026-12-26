"""Filter whole supplier dialogues. Withhold post-call scoring rows until evaluation."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from ..hierarchy.panels import SEED as PREVIOUS, documents
from ..samples import ROUNDS, check, history, parse, partition, source_prefix

BASE = Path(__file__).resolve().parent.parent
SEED = 26122830
G, K = 13, 52


@dataclass
class Target:
    local: np.ndarray
    held: list
    data: dict
    overlap: dict


def membership(row):
    declared = set(row["services"])
    frames = {f["service"] for t in row["turns"] for f in t["frames"]}
    called = {f["service"] for t in row["turns"] if t["speaker"] == "SYSTEM"
              for f in t["frames"] if f.get("service_call") is not None}
    return declared, frames, called


def train_index(repo):
    by_source, keys, mask, files = defaultdict(list), {}, {}, {}
    labels = {}
    for file, digest, rows in events.data(repo, "train"):
        files[file] = digest
        for row in rows:
            i = len(keys)
            label = source_prefix(row)[0]
            keys[i] = history(row)
            labels[i] = label
            mask[i] = membership(row)
            by_source[label].append(i)
    check(len(set(keys.values())) == len(keys) == 16142, "history dedup")
    old = json.loads((BASE/"training.json").read_text())["split"]
    prior = partition(by_source, keys)
    check(all(v == old[k] for k, v in prior.meta.items()) and root(files) == old["files"], "old split")
    return prior, keys, labels, mask


def target(repo, split, seen, known, scoring):
    old = json.loads((BASE/"hierarchy/training.json").read_text())["panels"][split]
    groups, prior, files, keys = defaultdict(list), defaultdict(list), {}, {}
    uid = missed = 0
    for file, digest, batch in documents(repo, split):
        files[file] = digest
        for row in batch:
            i = uid
            uid += 1
            key = history(row)
            if key in seen:
                missed += 1
                continue
            seen.add(key)
            keys[i] = key
            label = source_prefix(row)[0]
            (groups if label in known else prior)[label].append(i)
    check(root(files) == old["files"] and len(prior) == old["sources"], "panel source")
    old_order = np.random.default_rng([PREVIOUS, len(prior)]).permutation(sorted(prior))
    previous = [[keys[i] for i in sorted(prior[k], key=lambda j: root([PREVIOUS, split, keys[j]]))]
                for k in old_order]
    check(root(previous) == old["assignment"], "other panel roster")
    names = np.random.default_rng([SEED, len(groups)]).permutation(sorted(groups))
    ordered = [sorted(groups[k], key=lambda i: root([SEED, split, keys[i]])) for k in names]
    local = np.array([row[:16] for row in ordered])
    held = [np.array(row[16:]) for row in ordered]
    support, evaluation = set(local.ravel()), set(np.concatenate(held))
    used = {keys[i] for i in support | evaluation}
    check(not support & evaluation and used.isdisjoint(x for row in previous for x in row), "overlap")
    check(len(used) == old["seen_service"] and all(len(g) for g in held), "coverage")
    selected = evaluation if scoring else support
    data, calls, check_files = {}, {}, {}
    uid = 0
    for file, digest, batch in documents(repo, split):
        check_files[file] = digest
        for row in batch:
            if uid in selected:
                data[uid] = parse(row)
                calls[uid] = membership(row)[2]
            uid += 1
    check(data.keys() == selected and files == check_files, "role isolation")
    metadata = dict(sources=len(names), support=len(support), held=len(evaluation),
                    minimum=min(map(len, held)), maximum=max(map(len, held)),
                    repeated=missed, prior_overlap=0, files=root(files),
                    assignment=root([[keys[i] for i in row] for row in ordered]))
    return Target(local, held, data, calls), metadata, set(groups)


def screen(labels, masks, excluded, blocked):
    pool, audit, counts = defaultdict(list), Counter(), Counter()
    for i, label in labels.items():
        if label in excluded:
            audit["removed_first"] += 1
            continue
        audit["after_first"] += 1
        declared, frames, calls = masks[i]
        audit["later_call"] += int(bool(calls & excluded))
        audit["listed"] += int(bool(declared & excluded))
        audit["any_frame"] += int(bool(frames & excluded))
        if (declared | frames | calls) & excluded:
            audit["removed_full"] += 1
            continue
        counts[label] += 1
        if i in blocked:
            audit["prior_receiver"] += 1
            continue
        pool[label].append(i)
    audit["retained"] = sum(map(len, pool.values()))
    audit["all_clean"] = sum(counts.values())
    audit["surviving_sources"] = len(pool)
    audit["exact_exposure"] = sum(bool(set.union(*masks[i]) & excluded) for ids in pool.values() for i in ids)
    return pool, dict(audit)


def cohorts(repo, scoring=False):
    old, keys, labels, masks = train_index(repo)
    known, seen = set(labels.values()), set(keys.values())
    targets, info, excluded = {}, {}, set()
    for split in ("test", "dev"):
        targets[split], info[split], excluded_now = target(repo, split, seen, known, scoring)
        excluded.update(excluded_now)
    pool, audit = screen(labels, masks, excluded, set(old.local.ravel()) | set(old.held.ravel()))
    check(len(excluded) == G == len(pool) and not audit["exact_exposure"], "exposure")
    check(min(map(len, pool.values())) >= 64, "pool")
    for panel in targets.values():
        panel.overlap = dict(dialogues=len(panel.overlap),
                             touches_provider_service=sum(bool(x & set(pool)) for x in panel.overlap.values()))
    rng = np.random.default_rng([SEED, 1])
    sources = sorted(pool)
    draw = np.empty((ROUNDS, G, 4, 16), int)
    for i, key in enumerate(sources):
        draw[:, i] = [rng.permutation(pool[key])[:64].reshape(4, 16) for _ in range(ROUNDS)]
    # Shuffle all addresses; the clustering algorithm receives no source or layer IDs.
    ids = draw.reshape(ROUNDS, K, 16)[:, rng.permutation(K)]
    check(all(len(np.unique(row)) == K*16 for row in ids), "round disjointness")
    selected = set(ids.ravel())
    audit.update(min_pool=min(map(len, pool.values())), max_pool=max(map(len, pool.values())),
                 distinct=len(selected), reused_supply=len(selected & set(old.donor.ravel())),
                 excluded=len(excluded), source_digest=root(sorted(excluded)))
    meta = dict(targets=info, exposure=audit, donor_digest=root([keys[i] for i in ids.ravel()]))
    data = {}
    if not scoring:
        i = 0
        for _, _, rows in events.data(repo, "train"):
            for row in rows:
                if i in selected:
                    check(not set.union(*membership(row)) & excluded and history(row) == keys[i], "strict filter")
                    data[i] = parse(row)
                i += 1
        check(data.keys() == selected, "training material")
    return targets, ids, data, meta
