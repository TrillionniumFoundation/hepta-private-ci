"""Exact readout feedback. Run from research/cell_utility with the prior inputs."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from prefix import root
from ...switch import route, update
from ...visibility import check
from ..run import IDS, invoke, package, reference
from ..summarize import compare

PRIOR = Path(__file__).parents[1] / "results.json"
MODES = ("Cache", "Fresh", "Lean")
METHODS = ("Rows", "Group", "Memo")


def address(bits):
    return ((bits * 0x9E3779B97F4A7C15) % (1 << 64)) >> 52


def expected(tasks, errors):
    before, after = [], []
    starts = [i for i, t in enumerate(tasks) if t["reset"]] + [len(tasks)]
    check(starts[0] == 0, "missing initial reset")
    for a, b in zip(starts[:-1], starts[1:], strict=True):
        lengths = np.asarray([len(t["bits"]) for t in tasks[a:b]])
        loss = np.asarray(errors[a:b]) / lengths[:, None]
        p = route(loss)
        before.extend(p)
        after.extend(update(p, loss))
    return np.asarray(before), np.asarray(after)


def rows_and_costs(tasks, picks):
    """Independent accounting by policy, role, complete key and stream."""
    heads = []
    active = np.zeros(8, dtype=int)
    extra = {k: np.zeros_like(active) for k in METHODS}
    table = {}
    hit = collision = occupied = groups = mixed = ambiguous_rows = 0
    naive = []
    for t, pick in zip(tasks, picks, strict=True):
        if t["reset"]:
            table.clear()
        indices = {}
        for i, x in enumerate(t["bits"]):
            ids = IDS[x & 1]
            heads.append(int(ids[pick]))
            active[ids[pick]] += 1
            extra["Rows"][ids] += 1
            extra["Rows"][ids[pick]] -= 1
            indices.setdefault(x, []).append(i)
        groups += len(indices)
        wrong = np.zeros(6, dtype=int)
        for x in sorted(indices):
            idx = indices[x]
            ids = IDS[x & 1]
            rest = np.delete(ids, pick)
            extra["Group"][rest] += 1
            slot = address(x)
            if table.get(slot) == x:
                hit += 1
            else:
                collision += int(slot in table)
                extra["Memo"][rest] += 1
                table[slot] = x
            labels = [t["labels"][j] for j in idx]
            conflict = len(set(labels)) > 1
            mixed += int(conflict)
            ambiguous_rows += len(labels) * int(conflict)
            # Deliberately wrong control. Reuse the first label for the entire group.
            logits = np.asarray(t["exact"][idx[0]])[ids]
            wrong += (logits[:, labels[0]] <= logits[:, 1-labels[0]]) * len(labels)
        occupied = max(occupied, len(table))
        naive.append(wrong.tolist())
    work = {}
    for m in METHODS:
        calls = extra[m]
        misses = int(calls.sum()) // 5
        work[m] = dict(recomputed=misses, evaluations=(calls+active).tolist(),
                       collisions=collision if m == "Memo" else 0, hits=hit if m == "Memo" else 0,
                       peak_slots=occupied if m == "Memo" else 0)
    return heads, work, naive, dict(groups=groups, conflicting_groups=mixed,
                                  conflicting_rows=ambiguous_rows, active=active.tolist(),
                                  peak_task=max(len(t["bits"]) for t in tasks),
                                  peak_groups=max(len(set(t["bits"])) for t in tasks))


def validate(packet, picks, errors, got):
    tasks = packet["tasks"]
    before, after = expected(tasks, errors)
    heads, work, naive, details = rows_and_costs(tasks, picks)
    check(got.pop("heads") == heads and got.pop("errors") == errors, "heads or policy feedback")
    check(before.argmax(1).tolist() == picks, "original Python choices")
    maximum = 0.
    for side, ref in (("before", before), ("after", after)):
        native = np.asarray(got.pop(side))
        check(native.shape == ref.shape and np.isfinite(native).all(), "invalid probabilities")
        maximum = max(maximum, float(np.max(np.abs(native-ref))))
        check(maximum <= 1e-12, "full probability path")
        if side == "before":
            check(native.argmax(1).tolist() == picks, "native choices")
    check(len(got["rounds"]) == 7 and all(len(r) == 10 for r in got["rounds"]), "missing round")
    for m, ledger in work.items():
        for mode in MODES:
            actual = got["work"][f"{mode}/{m}"]
            count = 0 if mode == "Cache" else len(heads)
            if mode == "Lean":
                count += ledger["recomputed"]
            check(actual["encodes"] == count and all(actual[k] == v for k, v in ledger.items()),
                  "unexpected work")
    wrong, _ = expected(tasks, naive)
    details.update(probability_max_abs=maximum, probability_pairs=int(2*before.size),
                   served_heads=root(heads), feedback=root([picks, errors]),
                   bad_first_label=dict(
                       changed_errors=int((np.asarray(naive) != np.asarray(errors)).any(axis=1).sum()),
                       changed_routes=int((wrong.argmax(1) != picks).sum()),
                       max_probability_shift=float(np.max(np.abs(wrong-before)))))
    return details


def synthetic(keys, labels, ties=False):
    w = np.zeros((8, 2, 65), np.int64)
    w[:, 0, -1] = 1 << 24
    if ties:
        w[1, 0, -1] = 0
    x = np.asarray([[(k >> j) & 1 for j in range(64)] + [1] for k in keys], np.int64)
    exact, errors = reference(x, np.asarray(labels), w)
    task = dict(bits=keys, labels=labels, reset=True, exact=exact.tolist())
    return dict(encoder=root(["binary-visible-actions", 1]), weights=w.tolist(),
                tasks=[task]), [0], [errors.tolist()]


def controls(binary):
    packet, _, _ = synthetic([0], [0])
    cmd = [str(Path(binary).resolve()), "scope-check"]
    result = json.loads(subprocess.run(cmd, input=json.dumps(packet).encode(),
                                       stdout=subprocess.PIPE, check=True).stdout)
    check(len(set(result["refusals"])) == 12 and result["hits"] == 1 and result["misses"] == 3 and
          result["old_decision"] == 0 and result["new_decision"] == 1 and
          result["new_errors"] == [1]*6, "stale cache")
    u, picks, errors = synthetic(list(range(64)), [0, 1]*32)
    no_repeat, _ = invoke(u, binary)
    validate(u, picks, errors, no_repeat)
    return dict(scope=result, no_repeat={f: sum(no_repeat["work"]["Fresh/"+f]["evaluations"])
                                        for f in METHODS})


def run(folder, source_file, binary):
    prior = json.loads(PRIOR.read_bytes())
    source = json.loads(Path(source_file).read_bytes())
    packet, meta, picks, errors = package(folder, source)
    check(prior["meta"] == meta and prior["reference"] == root([picks, errors]), "previous cohort")
    got, receipt = invoke(packet, binary)
    check(receipt["packet_sha256"] == prior["receipt"]["packet_sha256"], "prior packet")
    audit = validate(packet, picks, errors, got)
    check(audit["active"] == prior["paths"]["Serve"]["visits"], "prior active heads")
    return dict(meta=meta, receipt=receipt, audit=audit, controls=controls(binary), **got)


def summary(r):
    n = r["meta"]["rows"]
    times = r["rounds"]

    def vector(k):
        return [round_[k][0] for round_ in times]

    rates = {}
    for path in times[0]:
        v = np.asarray([t[path] for t in times])
        total, service, feedback = np.median(v, axis=0) / n
        rates[path] = dict(total_ns=total, service_ns=service, feedback_ns=feedback,
                           rows_per_s=1e9 / total)
    paired = {f"{mode}/{a}/{b}": compare(vector(f"{mode}/{a}"), vector(f"{mode}/{b}"))
              for mode in MODES for a, b in (("Rows", "Group"), ("Rows", "Memo"), ("Group", "Memo"))}
    paired["prior/Cache/Memo"] = compare(vector("prior"), vector("Cache/Memo"))
    return dict(rates=rates, paired=paired)


if __name__ == "__main__":
    value = summary(json.loads(Path(sys.argv[1]).read_bytes())) if len(sys.argv)==2 else run(*sys.argv[1:])
    print(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False))
