"""Prepare a public numerical admission for two explicitly related epochs."""

import numpy as np

import replica
import ring_study as ring
from prefix import ACTIONS, DOMAINS, root, rows

from .authority import Answer, Plan, check


def rotate(manifest, blobs):
    """Move a complete shard one slot within its source, preserving membership."""
    indices = [4 * group + (k + 1) % 4 for group in range(2) for k in range(4)]
    entries = tuple((manifest.entries[i][0], slot % 4, *manifest.entries[i][2:])
                    for slot, i in enumerate(indices))
    child = replica.Manifest(manifest.domain, entries, manifest.joint, manifest.gpt_only)
    return child, tuple(blobs[i] for i in indices)


def approved_models(manifest, blobs, pin):
    initial = replica.Registry(manifest, pin)
    pieces = [replica.single(pin, i, b) for i, b in enumerate(blobs)]
    restored = replica.exchange(initial, pieces)[0]
    models = []
    for mask in range(3):
        registry, state = initial, restored
        for i, source in enumerate(replica.SOURCES):
            if mask & (1 << i):
                registry = registry.approve_withdrawal(source)
                state = registry.merge(state, registry.tombstone(source))
                check(registry.merge(state, restored) == state, "revived slot")
        approved = registry.read(state)
        total = sum(np.frombuffer(blob, dtype="<u2").astype(np.int64)
                    for group in state.groups if group is not None for blob in group)
        pair = ring.heads(total, len(ACTIONS[manifest.domain]))
        check(root(pair) == approved["heads"], "readout drift")
        if mask != 1:
            check(approved["heads"] == (manifest.gpt_only if mask == 2 else manifest.joint),
                  "missing registered readout")
        models.append((np.asarray(pair), approved))
    return models


def make_plan(archive, weights, domain):
    manifest, bodies = replica.registration(archive, weights, domain)
    epoch = replica.EPOCHS[DOMAINS.index(domain)]
    parent = approved_models(manifest, bodies, epoch)
    moved, shards = rotate(manifest, bodies)
    child = approved_models(moved, shards, moved.identity())
    check(epoch != moved.identity(), "unchanged epoch")
    _, steps = rows(archive, domain, "gpt", True)
    # Deliberately select a training prefix whose action changes. No target used.
    for s in steps:
        tables = []
        for generation in (parent, child):
            answers = []
            for pair, verified in generation:
                logits = pair[s.x[0]] @ np.array((*s.x, 1), dtype=np.int64)
                if np.sum(logits == logits.max()) != 1:
                    break
                answers.append(Answer(verified["heads"], verified["rows"], int(logits.argmax())))
            if len(answers) == 3:
                tables.append((*answers, None))
        check(len(tables) != 2 or tables[0] == tables[1], "generation lost source membership")
        if len(tables) == 2 and tables[0][0].action != tables[0][2].action:
            return Plan(domain, root(["training-prefix", domain, s.x]),
                        (epoch, moved.identity()), tuple(tables))
    raise ValueError("no changing training probe")
