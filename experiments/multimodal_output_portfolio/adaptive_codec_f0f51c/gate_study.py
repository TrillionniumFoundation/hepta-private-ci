"""Post-v1 development study. Choose before incurring the initial charge."""

import argparse
import gzip
import hashlib
import json
import math
import re
import time
from fractions import Fraction as Q
from pathlib import Path

import memory_codec as mc
import neural_media_codecs as codec
from memory_inputs import Bank

from hia_gate import ONE, Gate, reference
from natural import as_json, dictionary, freeze, repair

IMAGE = "ff19a210a6054ec08f5f156062a5182353fa902ec92d0f088c96d8c4dcd3d04e"
# An extra, positive fee for all feature extraction and admission calls.
PREVIEW = ONE // 1024
GRID = tuple(i * ONE // 128 for i in range(41))
FIXED = ONE // 8


def confidence(text, words, counts):
    """Alignment proxy under a public lexical prior, with no reward input."""
    hidden = set(text.missing)
    expected = Q()
    for seg in re.finditer(rb"[a-zA-Z_]+", text.raw):
        obs = seg.group().lower()
        known = [(i, c) for i, c in enumerate(obs) if i + seg.start() not in hidden]
        if len(obs) == len(known):
            continue
        possible = [
            w for w in words.get(len(obs), ()) if all(w[i] == c for i, c in known)
        ]
        if not possible:
            continue
        predicted = possible[0]
        correct = sum(
            counts[w]
            * sum(
                c == predicted[i] and i + seg.start() in hidden for i, c in enumerate(w)
            )
            for w in possible
        )
        expected += Q(correct, sum(counts[w] for w in possible))
    # weight of text when it is the lowest-quality modality
    return round(expected * Q(5 * ONE, 8 * max(1, len(text.raw))))


def evaluate(outputs, targets, fees):
    q = [
        [codec.quality(k, codec.decode(k, raw), target[k]) for k, raw in enumerate(row)]
        for row, target in zip(outputs, targets, strict=True)
    ]
    net = [
        codec.joint_quality(score) - Q(f, ONE) for score, f in zip(q, fees, strict=True)
    ]
    return {
        "ce": -math.log(math.fsum(math.exp(-4 * float(v)) for v in net) / len(net)) / 4,
        "mean_fee": sum(fees) / (ONE * len(fees)),
        "mean_quality": [float(sum(z) / len(net)) for z in zip(*q, strict=True)],
    }


def execute(gate, cut, observations, words, counts, dest):
    start = time.perf_counter()
    outputs = []
    fees = []
    repaired = 0
    calls = 0
    gate_seconds = 0.0
    for i, memories in enumerate(observations):
        copy_cost = ONE // 1024 + ONE // 256 + sum(len(m.raw) for m in memories)
        full_cost = (
            ONE // 1024 + ONE // 256 + ONE // 8 + sum(m.visible_count for m in memories)
        )
        # Validation is paid, including on copy. The reserve always covers delivery.
        if cut in ("copy", "all"):
            choose = int(cut == "all")
            fee = 0
        else:
            began = time.perf_counter()
            args = (
                confidence(memories[0], words, counts),
                cut,
                ONE // 4 - PREVIEW,
                copy_cost,
                full_cost - copy_cost,
                1,
            )
            choose = gate(*args)
            gate_seconds += time.perf_counter() - began
            calls += 1
            if choose != reference(*args) or choose == 2:
                raise ArithmeticError("unexpected native event")
            fee = PREVIEW
        if choose:
            repaired += 1
            row = [repair(m, words)[0] for m in memories]
            fee += full_cost
        else:
            row = [m.raw for m in memories]
            fee += copy_cost
        if fee > ONE // 4:
            raise ArithmeticError("budget overspend")
        for a, raw in enumerate(row):
            mc.assert_visible(memories[a], codec.decode(a, raw))
            if dest is not None:
                freeze(dest / f"row{i}_{a}.bin", raw)
        fees.append(fee)
        outputs.append(row)
    return (
        outputs,
        fees,
        {
            "repair_count": repaired,
            "calls": calls,
            "preview_and_gate_s": gate_seconds,
            "execution_and_readback_s": time.perf_counter() - start,
        },
    )


def observed_only(bank, split):
    return [
        tuple(
            mc.admit(a, bank.take(desc, codec.PAYLOAD_CAP, "observation", idx))
            for a, desc in enumerate(packet["inputs"])
        )
        for idx, packet in bank.selected(split)
    ]


def main(root, words_path, so, out):
    start = time.perf_counter()
    gate = Gate(so, IMAGE)
    words = dictionary(words_path)
    counts = {
        w: int(n)
        for line in gzip.decompress(words_path.read_bytes()).splitlines()
        if line.strip() and not line.startswith(b";;;")
        for w, n in [line.split()]
    }
    bank = Bank(root)
    out.mkdir(mode=0o700)
    report = {
        "development_only": True,
        "image": IMAGE,
        "grid_size": len(GRID),
        "preview_fee": PREVIEW / ONE,
        "maximum_work": 0.25,
    }
    cut = None
    for split in ("train", "eval"):
        if split == "eval" and json.loads((out / "locked.json").read_text()) != cut:
            raise ValueError("unexpected selection identity")
        rows = observed_only(bank, split)
        if split == "train":
            candidates = {t: execute(gate, t, rows, words, counts, None) for t in GRID}
            targets = bank.reward_targets(split)
            trial = {
                t: evaluate(raw, targets, fees)
                for t, (raw, fees, _) in candidates.items()
            }
            cut = max(GRID, key=lambda t: (trial[t]["ce"], t))
            freeze(out / "locked.json", as_json(cut))
            report["train_grid"] = [(t, trial[t]["ce"]) for t in GRID]
            report["selected_q24"] = cut
        pending = {}
        for name, t in (
            ("copy", "copy"),
            ("all", "all"),
            ("prior", FIXED),
            ("calibrated", cut),
        ):
            dest = out / (split + "_" + name)
            dest.mkdir(mode=0o700)
            pending[name] = execute(gate, t, rows, words, counts, dest)
        if split == "eval":
            targets = bank.reward_targets(split)
        for obs, truth in zip(rows, targets, strict=True):
            mc.reward_corruption_check(obs, truth)
        report[split] = {
            k: {**evaluate(raw, targets, fees), **status}
            for k, (raw, fees, status) in pending.items()
        }
        delta = report[split]["calibrated"]["ce"] - max(
            report[split][k]["ce"] for k in ("copy", "all")
        )
        report[split]["calibrated_minus_better_constant"] = delta
        if (
            split == "train"
            and abs(trial[cut]["ce"] - report[split]["calibrated"]["ce"]) > 1e-14
        ):
            raise ArithmeticError("replay mismatch")
        bank.postcheck()
    if any(item["kind"] == "embedding" for item in bank.reads):
        raise AssertionError("unexpected feature reads")
    report["wall_s"] = time.perf_counter() - start
    res = as_json(report)
    freeze(out / "report.json", res)
    print(hashlib.sha256(res).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for n in ("bank", "words", "image", "destination"):
        parser.add_argument(n, type=Path)
    args = parser.parse_args()
    main(args.bank, args.words, args.image, args.destination)
