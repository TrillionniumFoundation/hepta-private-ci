"""Read-only audit of the two projection solver experiments."""
from collections import Counter
from itertools import chain
import json

from speech_check import read, need
from speech_edit_check import RECORD, verify

FIRST = "00b8f25e1fe62eaaee61badb2f8955e076ee897e60cf9ba8a88469da8ad0e54b"
FOLLOW = "7a7cef67f659550b8ff1c3ded84f7520d5129b563de47bf9276320382a73b67d"
ORDERS = [s[i:]+s[:i] for s in ("ABCD", "DCBA") for i in range(4)]


def table(v, seed, reference):
    need(v["seed"] == seed == reference["seed"] and v["order"] == reference["order"], "seed")
    need([p["prefix"] for p in v["panels"]] == [50, 100], "prefixes")
    by = {}
    for k in "ABCD":
        t = v["scores"][k]
        selected = min(v["panels"], key=lambda p: p["by"][k]["validation"])["prefix"]
        need(t["step"] == selected and 0 <= t["wins_over_A"] <= 64-t["ties"] <= 64, "validation")
        if k == "A":
            need(selected == reference["chosen"] and abs(t["test"]-reference["test"]) < 1e-13 and
                 t["ties"] == 64, "prior solver")
        by[k] = dict(train=[], delta=t["test"]-v["scores"]["A"]["test"],
                     slot=[0]*4, costs=[0]*6, trials=0)
        for p in v["panels"]:
            row = p["by"][k]
            need(0 <= row["repeat_gap"] <= 1e-11 and 0 <= row["orthogonality"] <= 1e-11, "repeat")
            need(0 <= row["loss"] <= p["initial"]+1e-12, "loss")
            penalty = row["loss"]-p["by"]["A"]["loss"]
            need(penalty >= -1e-12, "lower bound")
            by[k]["train"].append(penalty)
            for order, times in zip(ORDERS, row["times"], strict=True):
                need(len(times) == 6 and all(type(n) is int and n > 0 for n in times), "times")
                by[k]["costs"] = [x+y for x, y in zip(by[k]["costs"], times, strict=True)]
                by[k]["slot"][order.index(k)] += sum(times)
                by[k]["trials"] += 1
        need(by[k]["trials"] == 16 and sum(by[k]["costs"]) == sum(by[k]["slot"]), "time totals")
    return by


def check_file(d, original, steps):
    need(d["previous"] == RECORD and d["steps"] == steps and not d["external"] and not d["settlement"],
         "setup")
    need(d["columns"] == ["statistics", "solve", "install_check", "stem", "inverse", "decode_score"]
         and d["orders"] == ORDERS, "schedule")
    need(all(Counter(x.index(k) for x in ORDERS) == {i: 2 for i in range(4)} for k in "ABCD"), "balance")
    results = [table(v, s, b) for v, s, b in
               zip(d["rows"], (2963, 2971, 2973, 2975), original["rows"], strict=True)]
    summary = {}
    for k in "ABCD":
        costs = [sum(c)/8 for c in zip(*(r[k]["costs"] for r in results), strict=True)]
        slots = [sum(c)/8 for c in zip(*(r[k]["slot"] for r in results), strict=True)]
        seed = [sum(r[k]["costs"])/8 for r in results]
        need(sum(seed) == sum(slots) == sum(costs), "totals")
        gaps = list(chain.from_iterable(r[k]["train"] for r in results))
        diff = [r[k]["delta"] for r in results]
        failures = [i for i, v in enumerate(gaps) if abs(v) > 1e-6]
        ok = not failures and all(abs(v) <= 1e-7 for v in diff)
        summary[k] = dict(steps=steps[k], gaps=gaps, failed=failures, test_delta=diff,
                          stage_ns=costs, slot_ns=slots, seed_ns=seed, total_ns=sum(costs), matched=ok)
    acceptable = [k for k in "BCD" if summary[k]["matched"]]
    winner = min(acceptable, key=lambda k: summary[k]["total_ns"], default=None)
    decision = dict(chosen=winner, stable=False)
    if winner is not None:
        base, alt = summary["A"], summary[winner]
        ratio = lambda col: [b/a for a, b in zip(base[col], alt[col], strict=True)]
        stable = min(ratio("seed_ns")) > 1 and alt["total_ns"] > base["total_ns"]
        decision.update(stable=stable, per_seed=ratio("seed_ns"), positions=ratio("slot_ns"),
                        solver=ratio("stage_ns")[1], full=alt["total_ns"]/base["total_ns"])
    return dict(by=summary, decision=decision)


def audit():
    verify()
    original = read("speech_edit.json", RECORD)
    a = read("speech_solver.json", FIRST)
    b = read("speech_solver_extension.json", FOLLOW)
    old = read("speech_solver.py", a["source"], True)
    new = read("speech_solver_extension.py", b["source"], True)
    need(a["plan"] == "277a1c48ea11bc0ef5ed419e9283e2d7f5d5b69f" and
         b["plan"] == "776ff997f097b156caffdfb14fd963a908e9b600", "plan")
    need(old.replace(a["plan"].encode(), b["plan"].encode()).replace(
         b'"B": 4, "C": 32, "D": 256', b'"B": 256, "C": 320, "D": 512') == new, "scope of change")
    first = check_file(a, original, dict(A=0, B=4, C=32, D=256))
    follow = check_file(b, original, dict(A=0, B=256, C=320, D=512))
    for u, v in zip(a["rows"], b["rows"], strict=True):
        for ka, kb in [("A", "A"), ("D", "B")]:
            need(u["scores"][ka] == v["scores"][kb], "test replay")
            for p, q in zip(u["panels"], v["panels"], strict=True):
                need(p["initial"] == q["initial"] and
                     all(p["by"][ka][k] == q["by"][kb][k] for k in p["by"][ka] if k != "times"),
                     "training replay")
    return dict(first=first, follow=follow, equal_nonclock=True, original=FIRST, extension=FOLLOW,
                deployment=False, settlement=False)


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, allow_nan=False, separators=(",", ":")))
