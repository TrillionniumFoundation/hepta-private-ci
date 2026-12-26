"""Whole-dialogue split and pre-decision inputs. Held act annotations are never projected in fit."""
from bisect import insort
from collections import defaultdict
import json
from pathlib import Path
import re

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from ..hierarchy.panels import documents
from ..samples import check, history, source_prefix
from ..support.panels import membership

HERE = Path(__file__).resolve().parent
SEED = 26123041
ACTS = ("REQUEST", "OFFER", "INFORM", "CONFIRM")
SPLITS = ("test", "dev")
DISCOVER, FIT, SUPPORT, BLOCK, ORDERS = 32, 96, 24, 4, 8


def domain(s):
    return re.sub(r"_\d+$", "", s)


def project(row):
    """Construct independent multi-label targets in the same order as the original call task."""
    _, begin = source_prefix(row)
    regular, _, key, _, _ = events.parse(row)
    target = []
    prev_user = False
    for t in row["turns"]:
        if t["speaker"] == "USER":
            prev_user = True
            continue
        if prev_user:
            actions = {a["act"] for f in t["frames"] for a in f["actions"]}
            target.append([name in actions for name in ACTS])
        prev_user = False
    check(len(target) == len(regular) and key == history(row) and len(regular) > begin, "alignment")
    x = np.array([np.r_[u, v, 1.] for u, v, _ in regular[begin:]])
    y = np.column_stack([target[begin:], [a for _, _, a in regular[begin:]]]).astype(float)
    check(x.shape == (len(y), 321) and y.shape[1] == 5, "input shape")
    return x, y


def digest(split, h):
    return root([SEED, split, h])


def order(split, names):
    return sorted(names, key=lambda k: root([SEED, "index", split, k]))


def previous():
    return json.loads((HERE.parent/"hierarchy"/"training.json").read_text())


def supply(repo):
    files, seen, stores, exposed = {}, set(), defaultdict(list), [set() for _ in range(3)]
    for file, digest_file, rows in events.data(repo, "train"):
        files[file] = digest_file
        for row in rows:
            for dst, src in zip(exposed, membership(row), strict=True):
                dst.update(src)
            k = history(row)
            check(k not in seen, "duplicate history")
            seen.add(k)
            label = source_prefix(row)[0]
            bag = stores[label]
            insort(bag, (digest("train", k), k, row))
            if len(bag) > DISCOVER+FIT:
                bag.pop()
    train = previous()["original"]
    check(root(sorted(seen)) == train["histories"] and root(files) == train["files"], "train")
    known = set.union(*exposed)
    names = order("train", stores)
    check(len(names) == 26 and known == set(names), "train service boundaries")
    examples, assign, steps = [], [], [0, 0]
    for name in names:
        group = stores.pop(name)
        check(len(group) == DISCOVER+FIT, "size")
        assign.append([k for _, k, _ in group])
        rows = [project(row) for _, _, row in group]
        steps[0] += sum(len(x) for x, _ in rows[:DISCOVER])
        steps[1] += sum(len(x) for x, _ in rows[DISCOVER:])
        examples.append(rows)
    meta = dict(files=root(files), history=train["histories"], raw=len(seen),
                role_sizes=list(map(len, exposed)), allowed=len(known), assignment=root(assign),
                discover=DISCOVER*len(names), fit=FIT*len(names), steps=steps)
    return examples, dict(keys=np.array(sorted(seen)), labels=np.array(sorted(known))), meta


def receivers(repo, frozen, scoring):
    known = set(frozen["labels"].tolist())
    seen = set(frozen["keys"].tolist())
    domains = set(map(domain, known))
    check(root(sorted(seen)) == previous()["original"]["histories"] and len(known) == 26, "supply")
    panels, info, flags, labels = {}, {}, {}, []
    for split in SPLITS:
        roster, files = defaultdict(list), {}
        count = overlap = 0
        for file, digest_file, rows in documents(repo, split):
            files[file] = digest_file
            for row in rows:
                k = history(row)
                check(k not in seen, "train/test/dev history overlap")
                seen.add(k)
                count += 1
                label = source_prefix(row)[0]
                if label in known:
                    overlap += 1
                    continue
                # Keep all keys for the roster. During initialization only the rolling
                # support subset needs to retain any unprojected rows.
                queue = roster[label]
                insort(queue, (digest(split, k), k, row))
                if not scoring and len(queue) > SUPPORT:
                    a, b, _ = queue[SUPPORT]
                    queue[SUPPORT] = a, b, None
        old = previous()["panels"][split]
        names = order(split, roster)
        check((root(files), len(names), count, overlap) ==
              (old["files"], old["sources"], old["raw"], old["seen_service"]), "roster")
        check(known.isdisjoint(names), "target exposure")
        labels.append(set(names))
        flags[split] = np.array([domain(n) not in domains for n in names])
        selected, local, held = [], [], []
        mixed = 0
        for label in names:
            group = roster.pop(label)
            check(len(group) > SUPPORT, "positive holdout")
            a, b = group[:SUPPORT], group[SUPPORT:]
            local.append([h for _, h, _ in a])
            held.append([h for _, h, _ in b])
            if scoring:
                mixed += sum(bool(known.intersection(set.union(*membership(row)))) for _, _, row in b)
            chosen = b if scoring else a
            selected.append([project(r) for _, _, r in chosen])
        check(not set(sum(local, [])).intersection(sum(held, [])), "support overlap")
        panels[split] = selected
        info[split] = dict(files=root(files), raw=count, omitted=overlap, clients=len(names),
                           support=root(local), evaluation=root(held), counts=list(map(len, held)),
                           novel_domain=flags[split].tolist(), held=sum(map(len, held)))
        if scoring:
            info[split]["mixed"] = mixed
    info["common_services"] = len(set.intersection(*labels))
    return panels, flags, info


def batches(si, client):
    orders = [np.arange(SUPPORT)]
    for j in range(1, ORDERS):
        orders.append(np.random.default_rng([SEED, 0, si, client, j]).permutation(SUPPORT))
    return np.array(orders).reshape(ORDERS, SUPPORT//BLOCK, BLOCK)
