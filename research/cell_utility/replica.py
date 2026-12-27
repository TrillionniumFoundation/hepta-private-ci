"""Offline trusted registry for public simulations. No remote peer or grant API."""

import argparse
from dataclasses import dataclass, replace
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

from moments import contract
from prefix import ACTIONS, DOMAINS, PINS, root, rows
import ring_study as ring
from stream_owner import FROZEN, INPUTS, heads, recompute

SOURCES = ("gpt", "claude")
EPOCHS = ("2f0c09259ed0f909c245901ead84526363d5d32ab7d348caf7e501aa0800795f",
          "0110990e62250242c4f26c0c6aec74658161e242a1ad1c8926598efccbb7ca49")


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Manifest:
    domain: str
    entries: tuple
    joint: str
    gpt_only: str

    def identity(self):
        return root(["hepta.offline.public.replica.v1", FROZEN, INPUTS, self.domain,
                     contract(self.domain), "ring-upper-u16le-2-v1", self.entries,
                     self.joint, self.gpt_only])


def registration(archive, weights, domain):
    """Separate trusted registration pass. Never infer membership from messages."""
    freeze = json.loads(Path(__file__).with_name("freeze.json").read_bytes())
    require(root(PINS) == INPUTS and root(freeze) == FROZEN and root(weights) == freeze["weights"],
            "public trial identity")
    tasks, gpt = rows(archive, domain, "gpt", True)
    other, claude = rows(archive, domain, "claude", True)
    all_steps = gpt + claude
    require(tasks == other and len({s.sample for s in all_steps}) == len(all_steps)
            and 0 < len(all_steps) <= 32767, "invalid training inventory")
    entries, bodies = [], []
    for name, part in zip(SOURCES, (gpt, claude), strict=True):
        for slot in range(4):
            shard = [s for s in part if int(s.source[:8], 16) % 4 == slot]
            require(shard and all(s.success and s.teacher == name for s in shard), "bad membership")
            payload = ring.blocks(shard, len(ACTIONS[domain])).astype("<u2").tobytes()
            entries.append((name, slot, len(shard), root(sorted(s.sample for s in shard)),
                            hashlib.sha256(payload).hexdigest()))
            bodies.append(payload)
    full, parent = [heads(recompute(domain, part)) for part in (all_steps, gpt)]
    require(all(w == weights[domain][k] for k, w in full.items())
            and parent["reference"] == weights[domain]["parent"], "frozen matrix mismatch")
    joint, gpt_only = (root([h["after_user"], h["after_tool"]]) for h in (full, parent))
    return Manifest(domain, tuple(entries), joint, gpt_only), tuple(bodies)


EMPTY = (None,) * 4


@dataclass(frozen=True)
class State:
    epoch: str
    # None for a whole source is a tombstone. None in a slot means missing.
    groups: tuple = (EMPTY, EMPTY)


def join_group(a, b):
    """Join of already validated subsets of one immutable source roster."""
    if a is None or b is None:
        return None
    return tuple(x if x is not None else y for x, y in zip(a, b, strict=True))


@dataclass(frozen=True)
class Registry:
    """Locally trusted epoch and approved withdrawal frontier, never a peer claim."""
    manifest: Manifest
    epoch: str
    revoked: frozenset = frozenset()

    def __post_init__(self):
        m = self.manifest
        require(type(m) is Manifest and m.domain in DOMAINS and m.identity() == self.epoch,
                "unregistered manifest")
        require(type(self.revoked) is frozenset and self.revoked <= set(SOURCES), "bad withdrawal")
        require(type(m.entries) is tuple and len(m.entries) == 8, "roster")
        for i, entry in enumerate(m.entries):
            require(type(entry) is tuple and len(entry) == 5
                    and entry[0] == SOURCES[i // 4] and type(entry[1]) is int and entry[1] == i % 4
                    and type(entry[2]) is int and entry[2] > 0, "slot identity")
        require(sum(row[2] for row in m.entries) <= 32767, "epoch row cap")

    def approve_withdrawal(self, source):
        require(source in SOURCES, "unknown source")
        return replace(self, revoked=self.revoked | {source})

    def validate(self, state):
        require(type(state) is State and state.epoch == self.epoch
                and type(state.groups) is tuple and len(state.groups) == 2, "epoch or shape")
        size = 4 * (2145 + 65 * len(ACTIONS[self.manifest.domain]))
        for i, group in enumerate(state.groups):
            if group is None:
                require(SOURCES[i] in self.revoked, "unauthorized tombstone")
                continue
            require(type(group) is tuple and len(group) == 4, "wrong shard width")
            for slot, blob in enumerate(group):
                if blob is not None:
                    expected = self.manifest.entries[4 * i + slot][4]
                    require(type(blob) is bytes and len(blob) == size
                            and hashlib.sha256(blob).hexdigest() == expected, "unregistered payload")

    def merge(self, left, right):
        # Validate both entire operands before any selection, including obsolete blobs.
        self.validate(left)
        self.validate(right)
        groups = tuple(join_group(a, b) for a, b in zip(left.groups, right.groups, strict=True))
        return State(self.epoch, groups)

    def tombstone(self, source):
        require(source in self.revoked, "unapproved withdrawal")
        return State(self.epoch, tuple(None if s == source else EMPTY for s in SOURCES))

    def read(self, state):
        self.validate(state)
        total = None
        accepted = 0
        for i, group in enumerate(state.groups):
            if SOURCES[i] in self.revoked:
                require(group is None, "stale withdrawal frontier")
                continue
            require(group is not None and None not in group, "incomplete epoch")
            for slot, blob in enumerate(group):
                v = np.frombuffer(blob, dtype="<u2").astype(np.int64)
                total = v if total is None else total + v
                accepted += self.manifest.entries[4 * i + slot][2]
        require(total is not None, "empty model")
        require(sum(part[2144] for part in np.split(total, 2)) == accepted, "invalid row total")
        pair = ring.heads(total, len(ACTIONS[self.manifest.domain]))
        return {"heads": root(pair), "rows": accepted, "state": root([self.epoch, sorted(self.revoked)])}


def single(epoch, i, payload):
    require(type(i) is int and 0 <= i < 8, "unknown shard slot")
    groups = [list(EMPTY), list(EMPTY)]
    groups[i // 4][i % 4] = payload
    return State(epoch, tuple(map(tuple, groups)))


def laws():
    # Product proof lifts this exhaustive one-source check to the two-source roster.
    variants = [tuple(i if bits >> i & 1 else None for i in range(4)) for bits in range(16)] + [None]
    for a in variants:
        require(join_group(a, a) == a and join_group(a, None) is None, "idempotence or withdrawal")
    for a, b in itertools.product(variants, repeat=2):
        require(join_group(a, b) == join_group(b, a), "commutativity")
    for a, b, c in itertools.product(variants, repeat=3):
        require(join_group(a, join_group(b, c)) == join_group(join_group(a, b), c), "associativity")
    return {"states_per_source": 17, "pairs": 17**2, "triples": 17**3}


def exchange(registry, nodes):
    # Synchronous directed cycle. Duplicate each delivery to exercise idempotence.
    for _ in range(len(nodes) - 1):
        before = nodes
        nodes = []
        for i, here in enumerate(before):
            message = before[i - 1]
            joined = registry.merge(here, message)
            require(registry.merge(joined, message) == joined, "duplicate counted twice")
            nodes.append(joined)
    require(len(set(nodes)) == 1, "divergent replicas")
    return nodes


def exercise(initial, bodies):
    epoch = initial.epoch
    pieces = [single(epoch, i, v) for i, v in enumerate(bodies)]
    complete = exchange(initial, pieces)
    before = [initial.read(s) for s in complete]
    require(all(r["heads"] == initial.manifest.joint for r in before), "joint readout")
    now = initial.approve_withdrawal("claude")
    notice = now.tombstone("claude")
    connected = [now.merge(complete[0], notice), *complete[1:7]]
    connected = exchange(now, connected)
    old = complete[7]
    require(initial.read(old) == before[7], "isolation probe")
    try:
        now.read(old)
    except ValueError as exc:
        require(str(exc) == "stale withdrawal frontier", "unexpected refusal")
    else:
        raise ValueError("stale model accepted")
    after = [now.read(s) for s in connected]
    require(all(r["heads"] == initial.manifest.gpt_only for r in after), "withdrawn readout")
    healed = exchange(now, connected + [old])
    require(all(now.read(s) == after[0] for s in healed), "rejoin mismatch")
    # Deliver the withdrawal first, then every contribution in reverse order.
    reverse = notice
    for piece in reversed(pieces):
        reverse = now.merge(reverse, piece)
    require(reverse == healed[0] and now.merge(reverse, old) == reverse, "resurrected shard")
    return dict(epoch=epoch, shards=[e[2] for e in initial.manifest.entries],
                before=before[0], withdrawn=after[0], initial_replicas=len(complete),
                connected_after_withdrawal=len(after), reconnected=len(healed),
                isolated_stale_at_old_frontier=True, refused_at_current_frontier=True,
                reverse_and_duplicate_match=True, aggregate_body_bytes=sum(map(len, bodies)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("weights", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--register", action="store_true")
    mode.add_argument("--epochs", nargs=2, metavar=("AIRLINE", "RETAIL"))
    args = parser.parse_args()
    weights = json.loads(args.weights.read_bytes())
    report = {} if args.register else {"laws": laws()}
    for i, d in enumerate(DOMAINS):
        manifest, bodies = registration(args.archive, weights, d)
        if args.register:
            report[d] = {"epoch": manifest.identity(), "gpt_pair": manifest.gpt_only,
                         "joint_pair": manifest.joint, "counts": [v[2] for v in manifest.entries]}
        else:
            require(args.epochs[i] == EPOCHS[i], "epoch outside registered public study")
            report[d] = exercise(Registry(manifest, args.epochs[i]), bodies)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
