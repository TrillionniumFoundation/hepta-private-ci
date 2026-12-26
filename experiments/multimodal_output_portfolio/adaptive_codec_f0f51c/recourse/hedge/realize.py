"""One drawn generator. Only causally visited histories are computed for each delivery."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import live_request as live
import lower
import numpy as np
import service
import torch
import train_guard as tg
from blend_rule import SEEDS, sample_weights
from freeze_nine import canonical
from media import scores, subset
from outcome import actual, decode
from policy_tree import MENU, PATHS, PRICE
from recursive_value import history
from screen import load
from select_rule import sha
from train_nine import restore

import freeze_hedge as fh
import ticketing
from market_joint import ARMS, BILL, STOP, UNIT, route

DRAW = 5519057


class TreeRunner:
    def __init__(self, work, index, asset):
        self.b = asset.root
        trees = tuple(asset.tree if i == self.b else STOP for i in range(4))
        _, tables = lower.index(trees)
        self.receipt = lower.compile_all(work, str(index), tables)
        self.image = lower.Program(work, str(index), tables, self.receipt)
        self.interrupted = False

    def run(self, purchase):
        if self.interrupted:
            return 0, 0
        node = self.b
        bits = 0
        for _ in range(3):
            order = self.image.call("order", node, 0)
            if order < lower.BUY:
                return order, bits
            if order >= lower.BUY + 4:
                raise ArithmeticError("order")
            watch = bool(order % 2)
            event = purchase(1 + (order - lower.BUY) // 2, watch)
            bits += int(watch)
            node = self.image.call("advance", node, 1 if event is None else 2 + event)
        raise ArithmeticError("horizon")


class Generator:
    def __init__(self, net):
        self.net = net
        self.steps = 0

    def step(self, *args):
        self.steps += 1
        return self.net.step(*args)


def single(
    initial, account, models, dispatch, trees, gate, stats, cut, ticket, offline
):
    b = live.root(initial, initial.open(), cut)
    slot, asset = dispatch.choose(b, ticket)
    tree = trees[slot]
    tree.interrupted = offline
    if tree.b != b:
        raise ValueError("wrong root")
    net = models[asset.arm]
    start = net.steps
    j, bits, payload = live.serve(net, stats, cut, {b: tree}, initial, account.purchase)
    account.settle(j)
    if gate.call(
        "credits", PATHS.index(account.path), j
    ) != account.spent or net.steps - start != 1 + len(account.path):
        raise ArithmeticError("settlement or model steps")
    if offline and (j or bits or account.path):
        raise ArithmeticError("post-interruption action")
    return asset, j, bits, payload


def summarize(law, runs):
    labels, actions, bits, quality = zip(*runs, strict=True)
    w = sample_weights(law.actor)
    g = np.stack(quality)
    costs = BILL[np.array(actions)]
    paid = np.array([len(MENU[j].path) for j in actions])
    u = -np.expm1(-4 * (g.sum(1) / 8 + g.min(1) / 2 - costs / 128)) / 4
    value = 0.0
    for b in range(4):
        mass = w[law.b == b].sum()
        h = 0.0
        for z in range(4):
            keep = (law.b == b) & (law.z == z)
            p = w[keep].sum()
            if p:
                val = w[keep] @ u[keep]
                h += val - val**2 / p - PRICE * (w[keep] @ np.asarray(bits)[keep])
        if mass:
            value += h - h * h / mass
    return {
        "J": float(value),
        "requests": len(actions),
        "quality": (w @ g).tolist(),
        "weakest": float(w @ g.min(1)),
        "draws": {k: labels.count(k) for k in ARMS},
        "purchases": int(paid.sum()),
        "bits": int(sum(bits)),
        "cost": int(costs.sum()),
        "weighted_cost": float(w @ costs),
    }


def execute(raw, law, stats, cut, models, panels, gate, dispatch, work, seed):
    tickets = np.random.Generator(np.random.PCG64(DRAW + seed)).integers(
        0, UNIT, size=(len(law.b), 2), dtype=np.uint32
    )
    interrupted = tickets[:, 1] < UNIT // 4
    operators = [TreeRunner(work, k, a) for k, a in enumerate(dispatch.assets)]
    n = len(raw["actor"])
    records = []
    seal = hashlib.sha256()
    digest = hashlib.sha256()
    longest = 0.0
    total = 0
    started = time.perf_counter()
    initial_credits = gate.calls["credits"]
    for outage in (False, True):
        result = []
        for i in range(2 * n):
            if outage and not interrupted[i]:
                result.append(records[0][i])
                continue
            initial, account = live.request(raw, i % n, i >= n)
            ticket = int(tickets[i, 0])
            a, j, k, payload = single(
                initial,
                account,
                models,
                dispatch,
                operators,
                gate,
                stats,
                cut,
                ticket,
                outage,
            )
            total += 1
            for file in payload:
                seal.update(hashlib.sha256(file).digest())
            output = decode(payload)
            # The scoring targets, risk labels and benchmark panel are accessed only after sealing the files.
            q = scores(output, subset(raw, slice(i % n, i % n + 1)))[0]
            if a.root != law.b[i]:
                raise ArithmeticError("root")
            expected = tuple(
                map(int, (0, 0) if outage else (v[law.z[i]] for v in route(a.tree)))
            )
            if expected != (j, k):
                raise ArithmeticError("wrong visited tree")
            original = actual(panels[a.arm][i : i + 1], np.array([j]))[0]
            err = float(np.abs(q - original).max())
            longest = max(longest, err)
            if err > 1e-14 or not np.isfinite(q).all():
                raise ArithmeticError(("media", i, j, err))
            digest.update(bytes([ARMS.index(a.arm), j, k]))
            result.append((a.arm, j, k, q))
        records.append(result)
    metering = {k: v.steps for k, v in models.items()}
    ordinary, stress = (summarize(law, entries) for entries in records)
    bought = ordinary["purchases"]
    calls = {role: sum(o.image.calls[role] for o in operators) for role in lower.ROLES}
    if (
        sum(metering.values()) != total + bought
        or gate.calls["credits"] - initial_credits != total
        or calls != {"order": 2 * n + bought, "advance": bought}
        or ordinary["draws"] != stress["draws"]
    ):
        raise ArithmeticError("unreconciled draws or purchases")
    return {
        "ordinary": ordinary,
        "stress": stress,
        "offline": int(interrupted.sum()),
        "rendered": total,
        "files": total * 4,
        "steps": metering,
        "actions": calls,
        "seal": seal.hexdigest(),
        "order": digest.hexdigest(),
        "max_err": longest,
        "seconds": time.perf_counter() - started,
        "trees": [x.receipt for x in operators],
        "ticket_hash": hashlib.sha256(tickets.astype("<u4").tobytes()).hexdigest(),
    }


def run(
    task,
    repo,
    study,
    dest,
    primary,
    folder,
    new,
    policies,
    extra,
    final,
    receipt,
    artifacts,
    build,
    work,
):
    lock = json.loads(policies.read_bytes())
    binaries = json.loads(receipt.read_bytes())
    if (
        binaries["compiler"] != lower.check_toolchain()
        or binaries["source"] != sha(Path(ticketing.__file__))
        or binaries["lock"] != sha(policies)
    ):
        raise ValueError("unbound HIA")
    guard = json.loads(new.read_bytes())
    law, checks, (index, stats, cut, used, main) = fh.bind(
        study, repo, dest, primary, folder, new
    )
    fh.verify(dest, folder, checks, law, lock, primary, new)
    original = json.loads(final.read_bytes())
    scores = json.loads(extra.read_bytes())["final"]
    if (
        original["stage"] != "final"
        or scores["stage"] != "final"
        or original["lock"] != sha(primary)
        or scores["source"] != sha(final)
        or scores["lock"] != sha(new)
    ):
        raise ValueError("different tests")
    raw, info = load(study, "final", index)
    if (
        canonical(info) != canonical(main["integrity"]["final"])
        or set(raw["actor"]) & used
    ):
        raise ValueError("unknown evaluation population")
    law = history(raw, cut)
    _, gate = service.tools(build)
    result = {
        "task": task,
        "source": sha(Path(__file__)),
        "protocol": sha(Path(__file__).with_name("REALIZE_ZH.md")),
        "policies": sha(policies),
        "receipt": sha(receipt),
        "original": sha(final),
        "experiments": sha(extra),
        "cases": {},
    }
    work.mkdir(mode=0o700, parents=True)
    for seed in SEEDS:
        for kind in fh.KINDS:
            model = f"{kind}-{seed}"
            rows = lock["models"][model]["plans"][task]["lottery"]
            label = model + "-" + task
            machine = ticketing.Dispatcher(
                artifacts, label, rows, task, binaries["programs"][label]
            )
            models = {}
            panels = {}
            for arm in sorted({a.arm for a in machine.assets}):
                origin = arm in ("S", "E")
                key = model + "-" + arm
                if origin:
                    report, net = restore(dest, kind, seed, arm)
                    expected = main["rules"][key]["training"]["weight"]
                else:
                    report, net = tg.recover(dest, folder, primary, kind, seed, arm)
                    expected = guard["rules"][key]["summary"]["weight"]
                if report["weight"] != expected:
                    raise ValueError("checkpoint changed")
                models[arm] = Generator(net.eval())
                panels[arm] = fh.panel(
                    dest,
                    folder,
                    "final",
                    key,
                    (original if origin else scores)["grade_digests"],
                )
            row = execute(
                raw, law, stats, cut, models, panels, gate, machine, work / model, seed
            )
            result["cases"][model] = row
            fh.compact(work / (model + ".json"), row)
            print(
                model,
                row["rendered"],
                row["files"],
                row["max_err"],
                row["seconds"],
                flush=True,
            )
    if (
        result["source"] != sha(Path(__file__))
        or result["policies"] != sha(policies)
        or result["experiments"] != sha(extra)
    ):
        raise ValueError("inputs changed")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in (
        "repo",
        "study",
        "dest",
        "primary",
        "folder",
        "new",
        "policies",
        "extra",
        "final",
        "receipt",
        "artifacts",
        "build",
        "work",
        "out",
    ):
        p.add_argument(k, type=Path)
    p.add_argument("--task", choices=("R", "N", "SN"), default="R")
    args = vars(p.parse_args())
    torch.set_num_threads(1)
    os.umask(0o077)
    fh.compact(args.pop("out"), run(**args))
