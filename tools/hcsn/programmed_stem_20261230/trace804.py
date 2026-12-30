"""Retrospective binary stream benchmark. Run as a script from the checkout.
Predictions use past completions only. No network or external actions.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

import numpy as np
from hia_theta import ThetaMemory

HERE = Path(__file__).resolve().parent
PROTOCOL = "9c9e812c8e4898ab305fab7ab5fd7291aa18584ef5d5f7f396f837450cc95296"
PANEL = "d493fdd239003a0dd8bc44e2650040be1358ffed2a8b59af3ce27ba845845659"
GRID = "f55e0fe7505aabf7dcdcb256cf510c112aae263388c1fb415eb855272d9f085f"
EXPERTS = ("programmed", "four", "jeffreys", "constant90")
GROUPS = {
    "online": EXPERTS,
    "without_joint": EXPERTS[1:],
    "without_four": (EXPERTS[0], *EXPERTS[2:]),
    "without_theta": ("renewal", *EXPERTS[1:]),
    "without_renewal": ("theta", *EXPERTS[1:]),
}


def require(x, message):
    if not x:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, sha):
    data = path.read_bytes()
    require(digest(data) == sha, f"Source mismatch in {path.name}")
    return data


def controls(root):
    table = json.loads(pinned(root / "GRID.json", GRID))
    bank = []
    for part in table["parts"]:
        rows = pinned(root / part["path"], part["sha256"]).decode().splitlines()
        require(len(bank) == part["first"] and len(rows) == part["count"], "bank layout")
        bank.extend(bytes.fromhex(r) for r in rows)
    require(digest(b"".join(bank)) == table["bank_sha256"], "bank mismatch")
    out = {}
    for cell in table["cells"]:
        if cell["cost"] == 5 and cell["encoding"] == "fp32":
            vector = {k: struct.unpack("<256f", bank[i]) for k, i in cell["columns"].items()}
            out[cell["size"]] = vector["parent"]
            if cell["size"] == "0.1B":
                for k in ("four", "jeffreys", "constant90", "four_half"):
                    out[k] = vector[k]
    require(len(out) == 7, "missing controls")
    return out


def programmed():
    # Failure bit directly drives all three bounded channels of the two-state flow.
    b, a = np.zeros(256), np.ones(256)
    fp, native = ThetaMemory(backend="f64"), ThetaMemory(backend="hia48")
    for shift in reversed(range(8)):
        x = 1. - ((np.arange(256) >> shift) & 1)
        lam = .5 + x
        a_inf = .5 / lam
        # lam = 1/2 or 3/2 so there is no repeated root here.
        convolution = (np.exp(-.75) - np.exp(-lam)) / (lam - .75)
        steady = .75 * x + .25 * x * a_inf
        b = steady + (b - steady) * np.exp(-.75) + .1875 * x * (a - a_inf) * convolution
        a = a_inf + (a - a_inf) * np.exp(-lam)
        truth, memory = fp.step(x), native.step(x)
        require(np.all((b >= 0) & (b <= 1) & (a >= 1 / 3) & (a <= 1)), "renewal invariant")
    err = float(np.max(np.abs(truth - memory)))
    require(err < 1e-12 and native.native_calls > 0, "theta precision")
    r = (b + 1.5 * (1 - a)) / 2
    heads = {"programmed": (r + memory) / 2, "renewal": r, "theta": memory}
    columns = {k: tuple(31 / 32 - 15 * v / 16) for k, v in heads.items()}
    return columns, {"calls": native.native_calls, "modes": len(native.rates),
                     "theta_vs_f64_max_abs": err, "prefixes": len(r)}


def visible(records, now):
    return sorted((r for r in records if r["updated_at"] < now),
                  key=lambda r: (r["updated_at"], r["id"]))


def label(rec):
    return {"failure": 0, "success": 1}[rec["conclusion"]]


def context(records, now):
    tail = visible(records, now)[-8:]
    require(len(tail) == 8, "short context")
    return sum(label(r) << i for i, r in enumerate(reversed(tail)))


def lane_index(lanes, now):
    return next((i for i, lane in enumerate(lanes) if lane["pending"]["updated_at"] < now),
                len(lanes))


def fresh_lane():
    return {name: [1 / len(keys)] * len(keys) for name, keys in GROUPS.items()}


def observe(lane):
    """Apply only a completed target. Inference never receives the pending label."""
    y = label(lane["pending"])
    p = lane["forecast"]
    for name, keys in GROUPS.items():
        mass = [w * (p[k] if y else 1 - p[k]) for w, k in zip(lane["weights"][name], keys)]
        lane["weights"][name] = [x / math.fsum(mass) for x in mass]
    lane["seen"].append((p, y))


def predict(prefix, columns, weights):
    p = {k: float(v[prefix]) for k, v in columns.items()}
    p["fixed_mix"] = math.fsum(p[k] for k in EXPERTS) / len(EXPERTS)
    for name, keys in GROUPS.items():
        p[name] = math.fsum(w * p[k] for w, k in zip(weights[name], keys))
    require(all(0 < value < 1 for value in p.values()), "probability domain")
    return p


def nll(p, y):
    return -math.log(p if y else 1 - p)


def replay(row, columns, audit):
    history, lanes, rows = list(row["history"]), [], []
    pending_overlap = 0
    for target in row["targets"]:
        t = target["created_at"]
        require(t <= target["updated_at"], "clock order")
        idx = lane_index(lanes, t)
        if idx == len(lanes):
            lanes.append({"weights": fresh_lane(), "seen": []})
        else:
            require(lanes[idx]["pending"]["updated_at"] < t, "early label")
            observe(lanes[idx])
        if idx > 0:
            pending_overlap += 1
        prefix = context(history, t)
        out = predict(prefix, columns, lanes[idx]["weights"])
        # Change all as-yet unavailable outcomes. The visible context must not move.
        modified = [dict(r, conclusion="success" if not label(r) else "failure")
                    if r["updated_at"] >= t else r for r in history]
        require(context(modified, t) == prefix, "pending-label dependence")
        audit.update(struct.pack(">III", row["order"], prefix, idx))
        audit.update(struct.pack(">d", out["online"]))
        rows.append((out, label(target)))
        history.append(target)
        lanes[idx].update(pending=target, forecast=out)
    # Flush after the whole stream. These final coefficients do not predict its last label.
    gaps, last_weights = [], []
    for lane in lanes:
        observe(lane)
        loss = lambda k: math.fsum(nll(p[k], y) for p, y in lane["seen"])
        gap = loss("online") - min(map(loss, EXPERTS))
        require(gap <= math.log(len(EXPERTS)) + 1e-11, "mixture regret bound")
        gaps.append(gap)
        last_weights.append(lane["weights"]["online"])
    return rows, gaps, last_weights, pending_overlap


def alarm(p, c):
    a, b = p.as_integer_ratio()
    return 2 * a < b if c == 1 else 6 * a <= 5 * b


def avg(x):
    seq = list(x)
    return math.fsum(seq) / len(seq)


def summarize(by_repo):
    flat = [x for row in by_repo for x in row]
    names = tuple(flat[0][0])
    by_name = {k: [avg((p[k] - y) ** 2 for p, y in row) for row in by_repo] for k in names}
    out = {}
    for k in names:
        result = {"brier_macro": avg(by_name[k]), "brier_micro": avg((p[k] - y)**2 for p, y in flat),
                  "nll_micro": avg(nll(p[k], y) for p, y in flat)}
        for c in (1, 5):
            fp = sum(y and alarm(p[k], c) for p, y in flat)
            fn = sum(not y and not alarm(p[k], c) for p, y in flat)
            added = sum(not y and alarm(p["four"], c) and not alarm(p[k], c) for p, y in flat)
            charge = avg(avg((1 if y else c) * (alarm(p[k], c) == y) for p, y in row)
                         for row in by_repo)
            result[f"cost{c}"] = {"macro": charge, "FP": fp, "FN": fn, "FN_new_vs_four": added}
        if k != "online":
            d = [x - y for x, y in zip(by_name["online"], by_name[k])]
            leave = [avg(d[:j] + d[j+1:]) for j in range(len(d))]
            result["online_minus_this"] = {
                "delta": avg(d), "leave_one_range": [min(leave), max(leave)],
                "win_tie_loss": [sum(x < 0 for x in d), d.count(0.), sum(x > 0 for x in d)]}
        out[k] = result
    for k, expected in {"0.1B": .0489154, "0.5B": .0491089, "1B": .0493818,
                        "four": .0363524, "four_half": .0396701, "jeffreys": .0400663}.items():
        require(abs(out[k]["brier_macro"] - expected) <= 5.01e-8, f"archive mismatch {k}")
    comparisons = [val["online_minus_this"] for k, val in out.items() if k != "online"]
    gates = {"over_0.01": all(pair["delta"] < -.01 for pair in comparisons),
             "leave_one": all(pair["leave_one_range"][1] < 0 for pair in comparisons),
             "cost": all(out["online"][c]["macro"] <= min(v[c]["macro"] for v in out.values())
                         for c in ("cost1", "cost5")),
             "no_new_miss": all(out["online"][c]["FN_new_vs_four"] == 0 for c in ("cost1", "cost5"))}
    return out, gates


def run(root):
    pinned(HERE / "TRACE804_PROTOCOL_ZH.md", PROTOCOL)
    columns, qa = programmed()
    columns.update(controls(root))
    same = {"updated_at": "2026-12-01T00:00:00Z", "id": 1}
    require(not visible([same], same["updated_at"]), "same-second exposure")
    require(lane_index([{"pending": same}], same["updated_at"]) == 1, "same-second reuse")
    panel = json.loads(pinned(root / "INPUT.json", PANEL))
    by_repo, all_gaps, edits, count, audit = [], [], {}, 0, hashlib.sha256()
    for row in panel:
        if not row["targets"]:
            continue
        require(row["status"] == "ok", "ineligible repository")
        order = [(q["created_at"], q["id"]) for q in row["targets"]]
        require(order == sorted(set(order)), "target order")
        rows, gaps, weights, overlap = replay(row, columns, audit)
        by_repo.append(rows)
        all_gaps.extend(gaps)
        edits[str(row["order"])] = weights
        count += overlap
    coverage = [len(panel), len(by_repo), sum(map(len, by_repo)),
                sum(1 - y for group in by_repo for _, y in group)]
    require(coverage == [48, 37, 804, 65], "wrong panel")
    metrics, gates = summarize(by_repo)
    return {"sources": {"protocol": PROTOCOL, "input": PANEL, "grid": GRID,
                        "script": digest(Path(__file__).read_bytes()),
                        "theta": digest((HERE / "hia_theta.py").read_bytes())},
            "scope": "Retrospective diagnostic, no external actions",
            "coverage_enrolled_scored_events_failures": coverage, "HIA": qa,
            "lanes": len(all_gaps), "events_off_first_lane": count,
            "updates_used_for_later_prediction": coverage[2] - len(all_gaps),
            "max_lane_log_regret": max(all_gaps), "limit": math.log(len(EXPERTS)),
            "online_prediction_sha256": audit.hexdigest(),
            "metrics": metrics, "gates": gates, "qualified": all(gates.values()),
            "expert_order": EXPERTS, "final_weights_after_flush": edits}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="folder with INPUT.json, GRID.json, BANK_00..03.hex")
    print(json.dumps(run(parser.parse_args().root), ensure_ascii=False, allow_nan=False,
                     indent=2, sort_keys=True))
