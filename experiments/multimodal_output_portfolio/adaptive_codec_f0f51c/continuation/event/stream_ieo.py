"""Charge before opening a purchased channel, render and check all delivered files."""

import argparse
import hashlib
import os
import time
from pathlib import Path

import assess_ieo as study
import assessment as ae
import lower
import numpy as np
import recursive_value as rv
import torch
from build_inputs import CUES, labels, prefix, supplied
from live_request import Account
from material_ieo import catalog, read
from media import scores
from nine_data import T
from outcome import actual, utility
from policy_tree import MENU, PATHS
from quantize_ieo import FILES, render, target
from service import Controller
from training_ieo import digest, stamp

from consumption import receipts, stages
from owner_patch import sha, wire, write
from sweep_ieo import HERE, NAMES


class Compiled:
    def __init__(self, path):
        self.path = path
        self.compiler = lower.check_toolchain()
        self.registry = {}
        self.gate = self.make("credits", lower.charge())

    def make(self, name, table):
        if name not in self.registry:
            self.registry[name] = lower.compile_all(self.path, name, table)
        return lower.Program(self.path, name, table, self.registry[name])

    def build(self, table, plans):
        scheme = ae.plan_for(plans, "flex")
        _, source = lower.index(scheme)
        key = "program-" + sha(lower.source(source))[:24]
        self.make(key, source)
        return key, Controller(self.path, key, self.registry[key], scheme, table)


def direction(channel, w, f, block, cut):
    if channel == 1:
        return int(rv.novelty(w[:, 8:12], block)[0] >= cut[1])
    if channel == 2:
        return int(rv.displacement(f[:, 11], block)[0] >= cut[2])
    raise ValueError("unknown channel")


@torch.inference_mode()
def serve(w, f, question, buy, settle, model, rep, const, cut, control, gate):
    if (
        rep not in ("A", "B")
        or type(question) is not str
        or question not in CUES
        or len(w) != 1
    ):
        raise ValueError("unsupported request")
    cue = CUES.index(question)
    encoded = const.transform(0, prefix(w, f), np.array([cue]))
    node = int(rv.movement(f)[0] >= cut[0]) + 2 * cue
    anchor = f[:, 11].copy() if rep == "A" else None
    path = ()
    carry = None
    bitcount = 0
    outputs = {}
    channel = 0
    while True:
        carry, pred = model.step(
            torch.tensor(encoded, dtype=T), torch.tensor([channel]), carry
        )
        history = PATHS.index(path)
        outputs[history] = render(pred, const.template, anchor)
        channel, watch, receipt, _, _ = control.propose(node)
        if (
            gate.call("credits", history, receipt) != MENU[receipt].cost
            or MENU[receipt].path != path
        ):
            raise ArithmeticError("unsupported draft")
        if not channel:
            break
        block = buy(channel)[None]
        bit = direction(channel, w, f, block, cut) if watch else None
        bitcount += int(watch)
        node = control.advance(node, bit)
        if channel == 2 and rep == "A":
            anchor = block[:, 3].copy()
        encoded = const.transform(channel, supplied(channel, block))
        path = (*path, channel)
    settle(receipt)
    out = FILES.combine(outputs, receipt)
    payload = FILES.encode(out)
    decoded = FILES.decode(payload)
    for field in ("script", "image", "audio", "video"):
        if not np.array_equal(getattr(out, field), getattr(decoded, field)):
            raise ArithmeticError("media roundtrip")
    return receipt, bitcount, payload, decoded


def panel(root, stage, name):
    path = study.basepath(root) / ("panel-" + stage) / (name + ".npz")
    with np.load(path, allow_pickle=False) as file:
        return file["grades"], file["sentences"]


def run_one(raw, const, law, cut, model, rep, controller, gate):
    n = len(raw["actor"])
    y = labels(raw)
    ledger = hashlib.sha256()
    elapsed = []
    records = []
    lengths = np.zeros(4, dtype=int)
    for r in range(2 * n):
        i = r % n
        start = time.perf_counter()
        account = Account(raw["wav"][i, 12:16], raw["frames"][i, 12:16])
        j, bits, payload, out = serve(
            raw["wav"][i : i + 1, :12].copy(),
            raw["frames"][i : i + 1, :12].copy(),
            CUES[r // n],
            account.purchase,
            account.settle,
            model,
            rep,
            const,
            cut,
            controller,
            gate,
        )
        elapsed.append(time.perf_counter() - start)
        if not account.closed or account.spent != MENU[j].cost:
            raise ArithmeticError("unpaid")
        for index, body in enumerate(payload):
            ledger.update(len(body).to_bytes(8, "big"))
            ledger.update(body)
            lengths[index] += len(body)
        # Held-out grade lookup and the complete latent signal are outside serve.
        q = scores(out, target(raw, np.array([i]), y[r : r + 1]))[0]
        records.append(
            (j, bits, account.spent, len(account.path), int(out.script[0]), q)
        )
    return records, {
        "delivery": ledger.hexdigest(),
        "bytes": lengths.tolist(),
        "seconds": sum(elapsed),
        "ms": (1000 * np.quantile(elapsed, [0.5, 0.95, 0.99])).tolist(),
    }


def replay(root, prepared, law, raw, const, cut, model, name, label, plans, compiler):
    panel_name = name + ("-edited" if label == "candidate" else "")
    train_q, _ = panel(root, "train", panel_name)
    table = rv.estimate(prepared, utility(train_q))
    if ae.fit(prepared, train_q) != plans:
        raise ArithmeticError("unbound decisions")
    key, control = compiler.build(table, plans)
    records, log = run_one(
        raw, const, law, cut, model, name[-3], control, compiler.gate
    )
    q, sent = panel(root, "final", panel_name)
    stats, action, bits = rv.trace(law, utility(q), ae.plan_for(plans, "flex"))
    expected = actual(q, action)
    delivered = np.array([v[-1] for v in records])
    deviation = float(np.max(np.abs(delivered - expected)))
    if deviation > 1e-13:
        raise ArithmeticError(("grade deviation", name, label, deviation))
    for r, (j, b, _, _, word, _) in enumerate(records):
        if j != action[r] or bits[r] != b or word != sent[r, MENU[j].source[0]]:
            raise ArithmeticError("noncausal replay")
    log.update(
        kind=label,
        name=name,
        model=stamp(model),
        max_error=deviation,
        requests=len(records),
        purchases=sum(v[3] for v in records),
        bits=sum(v[1] for v in records),
        credits=sum(v[2] for v in records),
        program=key,
        tree=sha(wire(plans["flex"])),
        J=stats["J"],
        calls=control.program.calls,
    )
    return log


def exercise(repo, root, work, folder):
    lock = HERE.parent / "policies_v1.json"
    bank = catalog(repo)
    policy, const = study.verified(root, bank, lock)
    choices, rows = receipts(work, lock)
    train, _ = read(root, bank, "train")
    raw, meta = read(root, bank, "final")
    cut = policy["cut"]
    law = rv.history(raw, cut)
    prepared = rv.history(train, cut)
    compiler = Compiled(folder / "binaries")
    logs = []

    def endpoint(name):
        if name in NAMES:
            yield from stages(root, choices, rows, name)
        else:
            yield "parent", study.checkpoint(root, name)[0]

    for name in study.grid():
        original = None
        for label, model in endpoint(name):
            src = choices[name] if label == "candidate" else policy["rules"][name]
            log = replay(
                root,
                prepared,
                law,
                raw,
                const,
                cut,
                model,
                name,
                label,
                src["plans"],
                compiler,
            )
            if label == "parent":
                original = log
            elif label == "restored" and any(
                original[k] != log[k]
                for k in (
                    "delivery",
                    "model",
                    "J",
                    "credits",
                    "program",
                    "tree",
                    "bytes",
                )
            ):
                raise ArithmeticError("failed media recovery")
            write(folder / (name + "-" + label + ".json"), log)
            print(
                name,
                label,
                log["requests"],
                log["purchases"],
                log["bits"],
                log["max_error"],
                flush=True,
            )
            logs.append(log)
    if (
        len(logs) != 48
        or sum(v["requests"] + v["purchases"] for v in logs)
        != compiler.gate.calls["credits"]
    ):
        raise ArithmeticError("incomplete execution")
    return {
        "compiler": compiler.compiler,
        "artifacts": compiler.registry,
        "calls": compiler.gate.calls,
        "meta": meta,
        "lock": digest(lock),
        "selection": digest(HERE / "choices_v1.json"),
        "owned": digest(HERE / "owned_v1.json"),
        "streams": logs,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "work", "folder", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a.folder.mkdir(mode=0o700)
    write(a.output, exercise(a.repo, a.root, a.work, a.folder))
