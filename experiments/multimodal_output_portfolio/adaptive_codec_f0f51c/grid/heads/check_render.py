"""Reprice every terminal event against actual restricted file delivery on train only."""

import argparse
import hashlib
import json
import time
from pathlib import Path

import grading
import numpy as np
import packet
import receiver
import roster_grid as roster
import score_rows

import menu
import render_selected as selected

GRID = Path(__file__).resolve().parents[1]
LAYERS = {"text": 1, "still": 2, "sound": 4, "film": 8}


def limited(model, mask):
    if not mask:
        return {}
    return {
        k: v for k, v in model.items()
        if k.split(".")[0] not in LAYERS or LAYERS[k.split(".")[0]] & mask
    }


def check(metadata, train, assets, seed):
    start = time.perf_counter()
    cpu = time.process_time()
    raw, panel, _ = roster.roster(metadata, train, [3])
    if panel["usable"] != 128 or 3 not in roster.c.GROUPS["train"]:
        raise ValueError("incomplete training check")
    lock = json.loads((GRID / "peer/test_sources.json").read_text())
    norm = receiver.load(assets / "norm-v1.npz", lock["normalizer"])
    gauge = receiver.load(assets / "gauge-v1.npz", lock["gauge"])
    result = json.loads((GRID / "training/preserved_v1.json").read_text())
    weight = result["trial"][f"{seed}HP"]["weights_sha256"]
    model = receiver.load(assets / f"{seed}HP-market1.npz", weight)
    full = score_rows.grade(raw, model, "H", norm, files=True, compare=True)
    n = 2 * panel["usable"]
    cost = np.zeros((len(menu.EVENTS), 4), dtype=np.int64)
    rows = 0
    proof = hashlib.sha256()
    for j, idx, cue in score_rows.blocks(n // 2, 32):
        v = score_rows.evidence(raw, idx, cue, 0)
        logits = selected.root(v, limited(gauge, 1), norm)
        np.testing.assert_array_equal(logits, receiver.forward(gauge, "H", norm, v).logits)
        draft = logits.argmax(1)
        ledger = []
        for e, (access, heads, _) in enumerate(menu.EVENTS):
            view = score_rows.evidence(raw, idx, cue, access)
            restricted = limited(model, heads)
            out = selected.deliver(view, draft, heads, restricted, "H", norm)
            delivered, nums = packet.recover(cue, out)
            # Independent comparison of actual bytes after decoding all four files.
            expect = packet.reference(view, draft)
            pred = packet.render(view, receiver.forward(model, "H", norm, view))
            for a, original, enhanced, bit in (
                (delivered.word, expect.word, pred.word, 1),
                (delivered.audio, expect.audio, pred.audio, 4),
                (delivered.frames[:, -1], expect.frames[:, -1], pred.frames[:, -1], 2),
                (delivered.frames[:, :15], expect.frames[:, :15], pred.frames[:, :15], 8),
            ):
                np.testing.assert_array_equal(a, enhanced if heads & bit else original)
                proof.update(a.tobytes())
            cost[e] += nums.sum(0)
            ledger.append(delivered)
            rows += len(idx)
        target = grading.Future.from_bank(raw, idx, cue)
        copy = full.copy[j, :, :4].copy()
        copy[:, :, 0] = (draft == target.requested)[:, None]
        expected, _, _ = menu.delivered(copy, full.quality[j, :, :4])
        got = np.stack([grading.scores(d, target)[:, :4] for d in ledger], axis=1)
        np.testing.assert_array_equal(got, expected)
    if rows != 256 * 25:
        raise ArithmeticError("coverage")
    return {
        "seed": seed, "weight": weight, "sources": panel["sources"],
        "observed_rows": rows, "selected_files": 4 * rows,
        "reference_files": int(np.prod(full.bytes.shape)),
        "sum_bytes_per_modality": cost.sum(0).tolist(),
        "output": proof.hexdigest(),
        "wall": time.perf_counter() - start, "cpu": time.process_time() - cpu,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("metadata", "train", "assets"):
        p.add_argument(name, type=Path)
    p.add_argument("seed", type=int, choices=(17, 71, 131))
    print(json.dumps(check(**vars(p.parse_args())), indent=2))
