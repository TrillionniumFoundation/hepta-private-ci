"""Execute generated HIA controls on an actual NDU ledger. Score decoded packets independently."""

import argparse
import hashlib
import os
import subprocess
import time
from pathlib import Path

import fit
import freeze
import learn
import media
import numpy as np
import panel
import segments
import source
import torch
from blend_rule import SEEDS, pack, sample_weights
from dispatch import deliver, header
from market import CELL, arrays, market, route
from native import request
from portfolio import COST
from score import scoring_target
from select_rule import save, sha
from settle import Settle
from verify import Account, finish

from emit import HERE, selected
from online import Control, Program, data

BASE = HERE.parents[1]


def execute(proc, gate, device, row, stats, cue, script):
    control = Control(device)
    start = time.perf_counter_ns()
    acc = Account(row, 6)
    initial, letter = request(row, cue)
    event = deliver(
        proc,
        gate,
        6,
        initial,
        letter,
        acc.read,
        stats,
        control,
        scripts=script,
        visual=control,
    )
    j, path, out, digests, macs, _ = event
    acc.settle(path, j, 6)
    latency = time.perf_counter_ns() - start
    if (
        path != ((2,) if control.action else ())
        or control.decoded_early != (control.action > 0 and control.width == 0)
        or (control.state is not None) != (control.width > 0)
    ):
        raise ArithmeticError("unexpected information flow")
    # Evaluation starts only after the four actual files have been decoded and sealed.
    grades = media.scores(out, scoring_target(row))[0]
    net = grades.sum() / 8 + grades.min() / 2 - COST[j] / 128
    return control, j, np.exp(-4 * net), latency, digests, macs


def stream(binary, gate, device, stats, model, raw, script, bank, expected):
    n = len(raw["actor"])
    moments = []
    bill = 0
    macs = 0
    purchases = 0
    latencies = []
    widths = []
    signals = 0
    pixels = device.pixels.count
    calls = np.asarray(device.count)
    transcript = hashlib.sha256()
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(header(model, n * 2))
        for i in range(2 * n):
            k = i % n
            row = media.subset(raw, slice(k, k + 1))
            cue = 0 if i < n else int(row["script"][0]) * 2 - 1
            c, j, m, elapsed, seal, used = execute(
                proc, gate, device, row, stats, cue, script
            )
            b, z, a, w = expected[i]
            if (c.b, c.action, c.width) != (b, a, w) or (w > 0 and c.state != z):
                raise ArithmeticError("decision not reproduced")
            reference = bank["base"][i] if not a else bank["risk"][i, a - 1]
            if abs(m - reference) > 1e-14:
                raise ArithmeticError("wrong score after quantization")
            moments.append(m)
            bill += int(COST[j])
            macs += used
            purchases += int(c.action > 0)
            signals += int(w > 0)
            widths.append(c.width)
            latencies.append(elapsed)
            transcript.update(seal)
        finish(proc)
    hia = (np.asarray(device.count) - calls).tolist()
    if (
        hia != [2 * n, signals, purchases]
        or macs != (60712 + 24640) * 2 * n + 60672 * purchases
    ):
        raise ValueError("invalid accounting")
    return {
        "n": 2 * n,
        "files": 8 * n,
        "buy": purchases,
        "debit": bill,
        "register_bits": sum(widths),
        "early": purchases - signals,
        "dense_mac": macs,
        "hia_buy_encode_decode": hia,
        "hia_settle": 2 * n + purchases,
        "hia_pixel": device.pixels.count - pixels,
        "digest": transcript.hexdigest(),
        "timing_p50_p95_p99_ns": np.percentile(latencies, [50, 95, 99]).tolist(),
    }, np.asarray(moments)


def score_panel(receipt, market_data, device, values, widths):
    weight = sample_weights(market_data.actor)
    u = (1 - values) / 4
    mass = np.bincount(market_data.key, weights=weight, minlength=CELL)
    summed = np.bincount(market_data.key, weights=u * weight, minlength=CELL)
    square = np.divide(summed**2, mass, out=np.zeros_like(summed), where=mass > 0)
    actual = float(summed.sum() - square.sum() - device.width_price * (weight @ widths))
    ce = float(-np.log(weight @ values) / 4)
    if abs(receipt["J"] - actual) > 1e-14 or abs(receipt["ce"] - ce) > 1e-14:
        raise ValueError("wrong policy value")
    return actual, ce


def run(corpus, folder, study, legacy, build, compiled):
    torch.set_num_threads(1)
    ref = data(BASE / "content/shared/ndu_rebuild_v1.json")
    binary = build / "session-owner"
    if sha(binary) != ref["owner"]:
        raise ValueError("wrong owner")
    gate = Settle(build / "settle-v1.so", ref["hia"])
    report = data(HERE.parent / "study_v1.json")[corpus]
    if any(sha(folder / p) != key for p, key in report["panels"].items()):
        raise ValueError("bank changed")
    if corpus == "crema":
        raw, screen = segments.load(study / "bins", "final")
        if freeze.canonical(screen) != freeze.canonical(
            data(BASE / "external/final_v1.json")["screen"]
        ):
            raise ValueError("different corpus")
        freeze.verify(study, data(BASE / "external/lock_v1.json"))
        text = tuple(source.SCRIPTS.values())
        panel_file = study / "training.npz"
    else:
        raw = media.load(legacy / "rav", panel.GROUPS["diagnostic"])
        text = media.SCRIPTS
        panel_file = legacy / "content_panel.npz"
    with np.load(panel_file, allow_pickle=False) as prec:
        stats = prec["mean"], prec["sd"]
    result = {
        "corpus": corpus,
        "owner": sha(binary),
        "account": ref["hia"],
        "images": sha(HERE / "build_v1.json"),
        "runs": {},
    }
    for mode in ("primary", "free"):
        device = Program(compiled, folder, corpus, mode)
        plan = selected(corpus, mode)
        audit = market(arrays(folder, corpus, "final"), device.cut)
        actions, width = route(plan, audit)
        tables = np.split(
            np.column_stack((audit.b, audit.z, actions, width)), len(SEEDS)
        )
        rows = []
        metrics = {}
        for seed, expected in zip(SEEDS, tables, strict=True):
            key = f"supervised-{seed}"
            if corpus == "crema":
                info, model = fit.recover(study, "supervised", seed)
            else:
                info = data(BASE / "content/score_v1.json")["fits"][key]
                model = learn.restore(
                    legacy / "content_fits" / (key + ".pt"),
                    "supervised",
                    seed,
                    info["weight"],
                )
            if info["panel"] != sha(panel_file):
                raise ValueError("panel mismatch")
            bank = pack(folder, corpus, "final", seed)
            row, score = stream(
                binary, gate, device, stats, model, raw, text, bank, expected
            )
            rows.append(score)
            metrics[key] = row
            print(
                corpus,
                mode,
                seed,
                row["n"],
                row["buy"],
                row["register_bits"],
                flush=True,
            )
        target = (
            report["scores"]["flex"]
            if mode == "primary"
            else report["sensitivity"][0]["scores"]
        )
        j, ce = score_panel(target, audit, device, np.concatenate(rows), width)
        result["runs"][mode] = {
            "models": metrics,
            "J": j,
            "ce": ce,
            "width_charge": device.width_price,
            "minimum_buy_emit_gap": min(abs(a - b) for a, b in device.root_values),
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", choices=("crema", "rav"))
    for arg in ("folder", "study", "legacy", "build", "compiled", "output"):
        parser.add_argument(arg, type=Path)
    opts = parser.parse_args()
    os.umask(0o077)
    out = opts.output
    del opts.output
    save(out, run(**vars(opts)))
