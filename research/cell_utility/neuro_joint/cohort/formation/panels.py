"""Use service labels only in the sampler and in overlap checks. No suffix projection in training."""
import json

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from ..hierarchy.fit import combine
from ..links import summaries
from ..online.initial import HERE as OLD
from ..samples import check, parse, source_prefix
from ..support.fit import HERE as SUPPORT, program as old_program
from ..support.panels import cohorts, documents, membership
from .core import POOLS, SEED, design


def previous():
    old = json.loads((SUPPORT/"training.json").read_text())
    check(old_program() == old["program"], "previous training code")
    original = json.loads((OLD/"initial.json").read_text())["roster"]
    return old, original


def sampler(repo, ids):
    labels = []
    domains = set()
    used = set(ids.ravel())
    for _, _, records in events.data(repo, "train"):
        for row in records:
            if len(labels) in used:
                domains.update(k.rsplit("_", 1)[0] for k in set.union(*membership(row)))
            labels.append(source_prefix(row)[0])
    assigned = np.array(labels)[ids]
    names = assigned[0, :, 0]
    check(np.all(assigned == names[None, :, None]), "unstable provider")
    rng = np.random.default_rng(SEED)
    groups = np.stack([rng.permutation(np.flatnonzero(names == key)) for key in sorted(set(names))])
    check(groups.shape == (13, 4), "balance")
    order = np.concatenate([rng.permutation(g) for g in groups.T])
    check(all(np.all(np.unique(names[order[:k]], return_counts=True)[1] == k//13) for k in POOLS),
          "nested pool")
    return order, domains


def prepare(repo):
    old, roster = previous()
    targets, ids, data, meta = cohorts(repo)
    check(meta == old["inputs"], "exposure")
    order, domains = sampler(repo, ids)
    own16 = combine([summaries(p.local, p.data) for p in targets.values()])
    more, prefix, check_ids = [], [], []
    for key, panel in targets.items():
        requested = np.stack([block[:8] for block in panel.held])
        suffix = [set(block[8:]) for block in panel.held]
        selected = set(requested.ravel())
        check(not selected & set.union(*suffix), "feedback overlap")
        rows, idx, files = {}, 0, {}
        for name, digest, records in documents(repo, key):
            files[name] = digest
            for row in records:
                if idx in selected:
                    rows[idx] = parse(row)
                idx += 1
        check(rows.keys() == selected and root(files) == meta["targets"][key]["files"], "prefix")
        more.append(summaries(requested, rows))
        for ids8, rest in zip(requested, suffix, strict=True):
            i = len(prefix)
            known = roster[i]
            check(known["panel"] == key and len(rest) >= 11 and len(rest)+8 == known["held"], "order")
            prefix.append(design(own16.gram[i], own16.rhs[i], [rows[j] for j in ids8], True))
            check_ids.append((key, ids8.tolist(), sorted(map(int, rest))))
    additional = combine(more)
    gram = own16.gram+additional.gram
    rhs = own16.rhs+additional.rhs
    check(np.allclose(gram[:, -1, -1], 24), "24")
    audit = dict(inputs=root(meta), roles=root(check_ids), order=root(order.tolist()),
                 provider_domains=len(domains), roster=roster, support=16*len(roster), feedback=8*len(roster),
                 feedback_steps=sum(len(p.y) for p in prefix),
                 held=sum(x["held"]-8 for x in roster), min_held=min(x["held"]-8 for x in roster))
    return ids[:, order], data, gram, rhs, prefix, audit


def evaluate(repo, frozen):
    old, roster = previous()
    targets, _, _, meta = cohorts(repo, scoring=True)
    check(meta == old["inputs"] and root(meta) == frozen["inputs"], "evaluation partition")
    check_ids, sequence = [], []
    for key, p in targets.items():
        for ids in p.held:
            i = len(sequence)
            check(key == roster[i]["panel"] and len(ids) == roster[i]["held"], "source")
            check_ids.append((key, ids[:8].tolist(), sorted(map(int, ids[8:]))))
            sequence.append([p.data[j] for j in ids[8:]])
    check(root(check_ids) == frozen["roles"] and roster == frozen["roster"], "suffix drift")
    return sequence
