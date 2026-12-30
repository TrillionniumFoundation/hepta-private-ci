"""Append-only, reversible local score field written from self-issued commands."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

from tools.hcsn.grounded_stem_20261230 import practice as old
from tools.hcsn.grounded_stem_20261230 import pen_motion as motion
from pen_shapes import SHAPES, bank, normalize
from pen_cell import observe, mse, dtw, decide, READOUT, SCALES


HERE = Path(__file__).resolve().parent
SLOT = struct.Struct("<B16sII")
GENERATIONS, LIMIT, SEEDS = 4, 8, 8
WEIGHT = {"h": -np.array(READOUT), "plain": np.array([4, 2, 0, 0])}
BASE, START = bank()


def digest(data):
    return sha256(data).hexdigest()


def packet(points):
    return np.rint(50+50*normalize(np.asarray(points)[None])[0]).astype("u1").tobytes()


def array(packets):
    return np.frombuffer(b"".join(packets), dtype="u1").reshape(-1, 8, 2)


def render(g, seed):
    """72 self-issued messages per class, using only two hand-drawn dictionaries."""
    rng = np.random.Generator(np.random.PCG64(seed + g))
    rows = []
    for i in range(72):
        for digit in range(10):
            angle = rng.uniform(-1, 1)*(.32+.08*g)
            bend = rng.uniform(-1, 1)*(.115+.025*g)
            if i % 4 == 0:
                m = motion.Motion(100., angle, 80., (0., 0.), bend)
                xy = motion.render(digit, m, 8)[1]
            else:
                style = rng.choice(SHAPES[digit])
                p = np.array([[int(x) for x in pair] for pair in style.split()])/9
                y = p[:, 1]
                p[:, 0] = rng.uniform(.4, 1.15)*p[:, 0]+rng.uniform(-.27, .27)*y+4*bend*y*(1-y)
                c, s = np.cos(angle), np.sin(angle)
                p = p @ np.array([[c, s], [-s, c]])
                arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
                z = np.linspace(0., 1., 8)
                xy = np.column_stack([np.interp(z*arc[-1], arc, part) for part in p.T])
            rows.append((digit, packet(xy)))
    return rows


def initial_anchors():
    cls = np.repeat(np.arange(10), np.diff(np.r_[START, len(BASE)]))
    return [(int(c), packet(x)) for c, x in zip(cls, BASE, strict=True)]


def features(packets):
    return observe(normalize(array(packets)))[:4]


def distances(feat, prototype):
    return np.stack([np.rint(mse(f, p)*scale).astype("i8")
                     for f, p, scale in zip(feat, prototype, SCALES, strict=True)], axis=2)


def nearest(feat):
    b = observe(BASE)[:4]
    return np.concatenate([np.minimum.reduceat(distances(tuple(f[j:j+128] for f in feat), b),
                                               START, axis=1)
                           for j in range(0, len(feat[0]), 128)])


def dist_to(feat, centers, mode):
    return distances(feat, features(centers)) @ WEIGHT[mode]


@dataclass(frozen=True)
class Row:
    label: int
    center: bytes
    radius: int
    gain: int

    def pack(self):
        if not (0 <= self.label < 10 and len(self.center) == 16 and max(self.center) <= 100
                and 0 < self.radius < 1 << 30 and 0 < self.gain < 1 << 30):
            raise ValueError("field range")
        return SLOT.pack(self.label, self.center, self.radius, self.gain)


def encode(rows):
    return b"".join(r.pack() for r in rows)


def decode(raw):
    if len(raw) % SLOT.size or len(raw) > GENERATIONS*LIMIT*SLOT.size:
        raise ValueError("field length")
    rows = tuple(Row(*fields) for fields in SLOT.iter_unpack(raw))
    if encode(rows) != raw:
        raise ValueError("noncanonical")
    return rows


def apply(scores, previous, row, cost):
    # Integer compact support. Every multiplication is bounded by 2^60.
    row.pack()
    bonus = row.gain * np.maximum(row.radius-cost, 0) // row.radius
    j = row.label
    scores[:, j] = np.maximum(scores[:, j], previous[:, j]+bonus)


def logits(feat, previous, rows, mode):
    scores = previous.copy()
    if rows:
        costs = dist_to(feat, [row.center for row in rows], mode)
        for row, cost in zip(rows, costs.T, strict=True):
            apply(scores, previous, row, cost)
    return scores


def permitted(before, after, truth):
    old_correct, new_correct = decide(before) == truth, decide(after) == truth
    return bool(np.all(new_correct[old_correct]) and np.sum(new_correct) > np.sum(old_correct))


def rollback(raw, head, size, parent):
    if digest(raw) != head or not 0 <= size < len(raw) or digest(raw[:size]) != parent:
        raise ValueError("wrong checkpoint")
    decode(raw)
    decode(raw[:size])
    return raw[:size]


def propose(feat, expected, base, scores, idx, center, mode):
    label = int(expected[idx])
    if decide(scores[idx:idx+1])[0] == label:
        return None
    cost = dist_to(feat, [center], mode)[:, 0]
    right = decide(scores) == expected
    opposing = right & (expected != label)
    radius = int(cost[opposing].min()) if opposing.any() else 1<<20
    if radius == 0:
        return None
    gain = int(scores[idx].max()-base[idx, label])+256
    return Row(label, center, radius, gain), cost


def make_lineage(episodes, mode):
    archive = initial_anchors()
    versions, log = [()], []
    for gen, cases in enumerate(episodes, 1):
        start = len(archive)
        archive.extend(cases)
        truth = np.array([c for c, _ in archive])
        packets = [p for _, p in archive]
        f = features(packets)
        base = -(nearest(f) @ WEIGHT[mode])
        parent = versions[-1]
        before = logits(f, base, parent, mode)
        scores = before.copy()
        latest = list(parent)
        parent_bytes = encode(parent)
        # An intentionally wrong proposal is evaluated but must never commit.
        anchor = int(np.flatnonzero(decide(before) == truth)[0])
        bad = Row((int(truth[anchor])+1)%10, packets[anchor], 1, 100_000_000)
        trial = logits(f, base, (*parent, bad), mode)
        if permitted(before, trial, truth) or decide(trial)[anchor] == truth[anchor]:
            raise AssertionError("protection check")
        rejected = 0
        for idx in range(start, len(archive)):
            update = propose(f, truth, base, scores, idx, packets[idx], mode)
            if update is None:
                continue
            row, cost = update
            candidate = scores.copy()
            apply(candidate, base, row, cost)
            if not permitted(scores, candidate, truth):
                rejected += 1
                continue
            latest.append(row)
            scores = candidate
            if len(latest)-len(parent) == LIMIT:
                break
        raw = encode(latest)
        if not permitted(before, scores, truth):
            raise ValueError("no valid improvement on known commands")
        reverted = rollback(raw, digest(raw), len(parent_bytes), digest(parent_bytes))
        if (reverted != parent_bytes or
            not np.array_equal(logits(f, base, decode(reverted), mode), before) or
            not np.array_equal(logits(f, base, decode(raw), mode), scores)):
            raise AssertionError("checkpoint replay")
        versions.append(decode(raw))
        old_right = decide(before) == truth
        new_right = decide(scores) == truth
        log.append(dict(generation=gen, protected=int(old_right.sum()), known=len(archive),
                        new_correct=int((new_right & ~old_right).sum()),
                        lost=int((~new_right & old_right).sum()),
                        episode_correct_before=int(old_right[start:].sum()),
                        episode_correct_after=int(new_right[start:].sum()),
                        writes=len(latest)-len(parent), rejected=rejected, wrong_probe_rejected=True,
                        rollback_exact=True, replay_exact=True, parent=digest(parent_bytes),
                        child=digest(raw), size=len(raw), added_hex=raw[len(parent_bytes):].hex()))
    return versions, log


def batch_static(episodes, chosen):
    # Same centers and labels. All coefficients computed independently against the
    # original reader on the same accumulated archive, without feedback.
    archive = initial_anchors() + sum(episodes, [])
    truth = np.array([c for c, _ in archive])
    packets = [p for _, p in archive]
    f = features(packets)
    base = -(nearest(f) @ WEIGHT["h"])
    costs = dist_to(f, [r.center for r in chosen], "h")
    right = decide(base) == truth
    fixed = []
    for row, cost in zip(chosen, costs.T, strict=True):
        idx = archive.index((row.label, row.center))
        radius = max(1, int(cost[right & (truth!=row.label)].min()))
        gain = max(256, int(base[idx].max()-base[idx, row.label])+256)
        fixed.append(Row(row.label, row.center, radius, gain))
    return tuple(fixed)


def build():
    old.verify_lock()
    episodes = [render(g, 211237) for g in range(GENERATIONS)]
    versions, report = {}, {}
    for mode in WEIGHT:
        versions[mode], report[mode] = make_lineage(episodes, mode)
    if any(step["writes"]!=LIMIT for steps in report.values() for step in steps):
        raise ValueError("unmatched edit budget")
    static = batch_static(episodes, versions["h"][-1])
    manifest = dict(episodes=[digest(b"".join(bytes([c])+x for c,x in batch)) for batch in episodes],
                    base=digest(BASE.astype("<f8").tobytes()), lineages=report, slot_bytes=SLOT.size,
                    static_hex=encode(static).hex(), static_sha256=digest(encode(static)))
    return episodes, versions, static, manifest


if __name__ == "__main__":
    print(json.dumps(build()[3], indent=2))
