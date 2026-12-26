"""Run a trained model and fitted inner policy as one Rust/HIA streaming system."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

import hepta
import media
import numpy as np
import source
import torch
from blend_rule import SEEDS
from build_order import COMPILER
from dispatch import deliver, header
from emit import ROLES, compile_hia, render, table_check
from encoder import PRICE, SCALE, choose, decide, solve
from market import counts, curves, policies, route
from native import request
from online import BYTE, Control, Pixels, Program, data, load
from portfolio import COST
from run_stream import score_panel
from score import scoring_target
from select_rule import CORPORA, save, sha
from settle import Settle
from verify import Account, finish

import recursion as rr
from compare import read
from rendered import load_fit
from updates import HERE, get


class Paid(Program):
    def __init__(self, dest, images, cut, train, plan):
        self.cut = cut
        self.width_price = PRICE
        self.root_values = []
        for row, law in zip(curves(*counts(train), rr.TAU), plan, strict=True):
            sol = solve(row)
            if decide(sol, "flex", PRICE)[1] != law:
                raise ValueError("wrong fitted plan")
            now = sol[0][0] / SCALE
            future = choose(sol[1], PRICE)[0] / SCALE
            if (future > now + 1e-12) != law.purchase:
                raise ValueError("indeterminate comparison")
            self.root_values.append((now, future))
        code = render(plan)
        path = dest.with_suffix(".so")
        receipt = compile_hia(code, path, ROLES)
        receipt["source"] = hashlib.sha256(code).hexdigest()
        receipt["coverage"] = table_check(path, plan)
        self.receipt = receipt
        self.image = load(path, receipt["shared"])
        self.functions = [getattr(self.image, k) for k in ROLES]
        for f in self.functions:
            f.argtypes = [BYTE, BYTE]
            f.restype = BYTE
        self.pixels = Pixels(
            images, data(HERE.parent / "formation/machine/build_v1.json")["pixels"]
        )
        self.count = [0, 0, 0]


class PhysicalSignal(Control):
    def __init__(self, device, obs):
        super().__init__(device)
        self.speed = rr.initial(obs.visual)[0]

    def __call__(self, budget, known, path):
        # Compute the physical split using exactly the arithmetic of the training sensor.
        if not path:
            if abs(known[0][1] - self.speed) > 1e-13:
                raise ArithmeticError("wrong visible movement")
            root = known[0].copy()
            root[1] = self.speed
            known = {**known, 0: root}
        return super().__call__(budget, known, path)

    def observe(self, obs, heads, letter, known):
        if not self.needs_message() or self.state is not None or set(obs) != {0, 2}:
            raise ValueError("unexpected sensor read")
        z = rr.evidence(obs[0].visual[:, -1], obs[2].visual[:, -4:])[0]
        self.state = int((z >= self.device.cut[1:]) @ np.array([1, 2, 4]))
        self.decode(self.device.invoke(1, self.b, self.state))


def run_stream(binary, gate, device, stats, model, raw, scripts):
    # No reference action, terminal signal, or target scores enter this routine.
    n = len(raw["actor"])
    audit = []
    digest = hashlib.sha256()
    debit = 0
    dense = 0
    with subprocess.Popen(
        [binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        proc.stdin.write(header(model, 2 * n))
        for i in range(2 * n):
            row = media.subset(raw, slice(i % n, i % n + 1))
            cue = 0 if i < n else 2 * int(row["script"][0]) - 1
            initial, _ = request(row, cue)
            acc = Account(row, 6)
            control = PhysicalSignal(device, initial)
            event = deliver(
                proc,
                gate,
                6,
                initial,
                cue,
                acc.read,
                stats,
                control,
                scripts=scripts,
                visual=control,
            )
            j, path, out, seal, macs, _ = event
            acc.settle(path, j, 6)
            if path != ((2,) if control.action else ()) or (
                control.state is not None
            ) != (control.width > 0):
                raise ValueError("authority")
            digest.update(seal)
            debit += int(COST[j])
            dense += macs
            # Score only after the four delivered packets have been sealed and decoded.
            q = media.scores(out, scoring_target(row))[0]
            net = q.sum() / 8 + q.min() / 2 - COST[j] / 128
            audit.append(
                (
                    control.b,
                    -1 if control.state is None else control.state,
                    control.action,
                    control.width,
                    np.exp(-4 * net),
                )
            )
        finish(proc)
    return np.asarray(audit), {
        "digest": digest.hexdigest(),
        "debit": debit,
        "dense": dense,
    }


def run(study, legacy, dest, images, build, work, name):
    torch.set_num_threads(1)
    checkout = Path(hepta.__file__).resolve().parents[1]
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
        ).strip()
        != COMPILER
    ):
        raise ValueError("wrong HIA revision")
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            "--exit-code",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_*ABI.json",
        ],
        cwd=checkout,
        check=True,
    )
    ref = data(HERE.parent / "content/shared/ndu_rebuild_v1.json")
    binary = build / "session-owner"
    if sha(binary) != ref["owner"]:
        raise ValueError("owner image")
    gate = Settle(build / "settle-v1.so", ref["hia"])
    lock = HERE / f"{name}_v1.json"
    report = json.loads(lock.read_bytes())
    raw, source_panel = get(study, legacy, name, "final")
    with np.load(source_panel, allow_pickle=False) as prim:
        stats = prim["mean"], prim["sd"]
    text = tuple(source.SCRIPTS.values()) if name == "crema" else media.SCRIPTS
    evidence = {}
    work.mkdir(mode=0o700, exist_ok=True)
    for seed in SEEDS:
        for arm in ("S", "E"):
            key = f"{name}-{seed}-{arm}"
            record = report["runs"][key]
            item, h, u, tr_hash = read(dest, key, "train")
            if record["panels"][0] != tr_hash:
                raise ValueError("different training")
            meta, model = load_fit(study, legacy, dest, name, seed, arm, item["cut"])
            if meta["weight"] != record["weight"] or meta["panel"] != sha(source_panel):
                raise ValueError("model binding")
            plan = policies(record["plan"])
            device = Paid(work / key, images, meta["cut"], h.panel(u), plan)
            audit, rec = run_stream(binary, gate, device, stats, model, raw, text)
            _, test, y, te_hash = read(dest, key, "final")
            if record["panels"][1] != te_hash:
                raise ValueError("different reference")
            eval_data = test.panel(y)
            a, w = route(plan, eval_data)
            expected = np.column_stack((test.b, np.where(w > 0, test.z, -1), a, w))
            np.testing.assert_array_equal(audit[:, :4], expected)
            diff = float(
                np.max(np.abs(audit[:, 4] - (1 - 4 * y[np.arange(len(y)), a])))
            )
            if diff > 1e-14:
                raise ArithmeticError("score after serialization")
            j, ce = score_panel(
                record["scores"]["deployed"], eval_data, device, audit[:, 4], w
            )
            buy = int((a > 0).sum())
            if (
                device.count != [len(y), int((w > 0).sum()), buy]
                or rec["dense"] != (60712 + 24640) * len(y) + 60672 * buy
            ):
                raise ArithmeticError("wrong execution costs")
            evidence[key] = {
                **rec,
                "program": device.receipt,
                "J": j,
                "ce": ce,
                "error": diff,
                "requests": len(y),
                "files": len(y) * 4,
                "bits": int(w.sum()),
                "calls": device.count,
                "pixels": device.pixels.count,
            }
            print(key, len(y), buy, int(w.sum()), diff, flush=True)
    return {
        "owner": ref["owner"],
        "compiler": COMPILER,
        "gate": ref["hia"],
        "lock": sha(lock),
        "code": sha(Path(__file__)),
        "runs": evidence,
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for k in ("study", "legacy", "dest", "images", "build", "work"):
        a.add_argument(k, type=Path)
    a.add_argument("name", choices=CORPORA)
    a.add_argument("out", type=Path)
    os.umask(0o077)
    args = vars(a.parse_args())
    out = args.pop("out")
    save(out, run(**args))
