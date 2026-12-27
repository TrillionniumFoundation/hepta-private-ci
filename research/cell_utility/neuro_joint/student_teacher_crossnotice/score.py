"""Pair sealed actions with the observed public opportunities, preserving task weights."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from ..student_teacher_crossedits import pack
from .actions import check, HERE, old, previous

fit, original, h = pack.fit, pack.original, pack.h
N = 468
ARMS = ("exact", "stale", "drop", "wait", "agree", "union", "mixed",
        "shared1", "shared2", "shared4", "shared8")
FIELDS = ("new_action", "new_handoff", "avoided_false", "lost_action", "lost_handoff",
          "new_false", "gain", "waiting", "absolute", "changed", "wins", "ties", "losses", "worst")
STAGES = ("first", "second", "balanced")
SOURCES = ("A", "R", "T")


def visible(mode, scope, application, data, test, claims, states):
    # Bind each observed prefix index to the previous commitment. A label is
    # attached only by stream() when the archived reply actually follows.
    indices = {}
    target = {}
    for name in fit.task.src.TEACHERS:
        session = original.Session(application)
        meter, cases = Counter(), {}

        def observe(history, prefix):
            idx = indices.setdefault(prefix, len(indices))
            session(history, prefix)
            return idx

        for key in sorted(test):
            events = []
            for trial, messages in sorted(data[name][key].items()):
                queue = fit.task.adapt(messages, mode == "service_lookup", meter)
                events.extend(fit.task.src.stream(queue, "lookup", observe, meter))
            check(events)
            cases[key] = np.array(events, dtype=np.int64)
        check(session.steps == sum(map(len, cases.values())))
        prior = claims[name][mode][scope]
        check(prior["seal"] == session.digest.hexdigest() and prior["count"] == session.steps)
        target[name] = cases
    check(len(indices) == states)
    return target


def options(mask, half):
    bit = lambda i: ((mask >> i) & 1).astype(np.int16)
    base, drop = bit(0), bit(1)
    x, y = bit(2), bit(3)
    diff = x ^ y
    correct = y if half else x
    decisions = [5*correct, 5*base, 5*drop, np.zeros_like(x), 5*(x & y),
                 5*(x | y), 5*(x & y)+4*diff]
    decisions.extend(5*bit(4+2*i+half) for i in range(4))
    check(np.array_equal(decisions[0], decisions[-1]))
    return decisions, diff


def entries(mask, half):
    # mask shape = deployment, projected request. Integer fifths represent
    # exact expectations over the mixed rule, with no random draw.
    options_, diff = options(mask, half)
    result = np.zeros((mask.shape[1], 4, len(ARMS), 10), dtype=np.int64)
    for pos, values in enumerate(options_):
        added = np.maximum(values-options_[0], 0).sum(axis=0)
        removed = np.maximum(options_[0]-values, 0).sum(axis=0)
        actions = values.sum(axis=0)
        table = result[:, :, pos, :]
        table[:, 2, 0] = added
        table[:, 3, 1] = added
        table[:, :2, 2] = removed[:, None]
        table[:, 2, 3] = removed
        table[:, 3, 4] = removed
        table[:, :2, 5] = added[:, None]
        table[:, :, 6] = (added-removed)[:, None]*np.array([-1, -1, 4, 4])
        if ARMS[pos] == "wait":
            table[:, :, 7] = 5*N
        if ARMS[pos] == "agree":
            table[:, :, 7] = 5*diff.sum(axis=0)[:, None]
        table[:, :, 8] = actions[:, None]*np.array([-1, -1, 4, 4])
        table[:, :, 9] = (added+removed)[:, None]
    check(np.array_equal(result[:, :, :, 6], result[:, :, :, 8]-result[:, :, 0:1, 8]))
    return result


def values(tags, visits):
    gross = []
    for rule in (0, 1):
        tab = entries(tags, rule)
        gross.append({name: {key: tab[event[:, 0], event[:, 1]].sum(axis=0)
                            for key, event in cases.items()} for name, cases in visits.items()})
    data = {}
    for name, cases in visits.items():
        ledger = {}
        for key, events in cases.items():
            a, b = [t[name][key] for t in gross]
            both = a+b
            for j in (4, 5, 6):
                # All policies restricted to one endpoint at disagreements have
                # exactly the same error under equiprobable hidden halves.
                check(2*both[j, 9] == both[4, 7])
            check(np.array_equal(5*both[6, :7], both[4, :7]+4*both[5, :7]))
            check(np.array_equal(a[0], a[-1]) and np.array_equal(b[0], b[-1]))
            ledger[key] = (len(events), a, b)
        data[name] = ledger
    return data


def fraction(x):
    return round(float(x), 10)


def report(ledger, seal):
    summary = {}
    for j, direction in enumerate(STAGES):
        table = {}
        for i, arm in enumerate(ARMS):
            sums = [F(0)]*10
            gains = []
            for key in sorted(ledger):
                n, a, b = ledger[key]
                row = a[i] if j == 0 else b[i] if j == 1 else a[i]+b[i]
                check(4*(row[0]+row[1]-row[3]-row[4])+row[2]-row[5] == row[6])
                check(sum(row[:6]) == row[9])
                denom = 5*N*n*(1+int(j == 2))
                record = [F(int(k), denom) for k in row]
                gains.append(record[6])
                sums = [x+y for x, y in zip(sums, record, strict=True)]
                seal.update(pack.encoded([n, denom, list(map(int, row))]))
            counts = [sum(x>0 for x in gains), gains.count(0), sum(x<0 for x in gains)]
            table[arm] = [fraction(x/len(gains)) for x in sums]+counts+[fraction(min(gains))]
        summary[direction] = table
    return dict(n=len(ledger), metrics=summary)

def evaluate(repo, tags):
    t0 = h.now()
    approved = json.loads((HERE/"actions.json").read_bytes())
    check(old.digest(tags) == approved["decision"] and tags.stat().st_size == approved["size"])
    for k, digest in approved["sources"].items():
        check(old.digest(HERE/k) == digest)
    spec = json.loads((old.HERE/"input.json").read_bytes())
    check(spec["packet"] == approved["packet"])
    log = (original.HERE/"actions.json").read_bytes()
    check(spec["action"] == sha256(log).hexdigest())
    claims = json.loads(log)
    wires = (original.HERE/"transfer.json").read_bytes()
    check(sha256(wires).hexdigest() == claims["transfer"])
    match = json.loads(wires)
    before = json.loads((original.HERE/"results.json").read_bytes())["results"]
    _, _, split = fit.split.run(repo)
    prior = fit.historical(repo)
    archives = {name: fit.task.src.read(repo, name)[0] for name in fit.task.src.TEACHERS}
    clock = dict(read=h.elapsed(t0))
    studies = {mode: {name: {s: {} for s in SOURCES}
                       for name in fit.task.src.TEACHERS} for mode in fit.MODES}
    records = iter(spec["records"])
    trace = sha256()
    with tags.open("rb") as file:
        for scope, (allowed, test) in split.items():
            start = h.now()
            local, _ = fit.lessons(repo, allowed)
            clock[scope] = dict(training=h.elapsed(start))
            for mode, shards in local.items():
                start = h.now()
                record = next(records)
                check(record["scope"] == scope and record["mode"] == mode and record["models"] == N)
                known = pack.identities({**prior, **shards}, match["folds"][scope][mode])
                base = original.compile_tables(known)
                u = record["states"]
                mask = np.frombuffer(file.read(N*3*u*2), dtype="<u2").reshape(N, 3, u)
                check(int(mask.max()) < 4096)
                cases = visible(mode, scope, base, archives, test, claims["modes"], u)
                check(sum(len(v) for group in cases.values() for v in group.values()) ==
                      record["opportunities"])
                clock[scope][mode] = dict(binding=h.elapsed(start))
                start = h.now()
                for s, source in enumerate(SOURCES):
                    rows = values(mask[:, s, :], cases)
                    for name in cases:
                        studies[mode][name][source][scope] = rows[name]
                clock[scope][mode]["pairing"] = h.elapsed(start)
        check(not file.read(1) and next(records, None) is None)
    start = h.now()
    verdict = {}
    for mode, by_teacher in studies.items():
        full = {s: {k: True for k in ARMS} for s in SOURCES}
        for teacher, by_source in by_teacher.items():
            for s, source in enumerate(SOURCES):
                by_fold = by_source[source]
                by_fold["all"] = {k: v for group in by_fold.values() for k, v in group.items()}
                check(len(by_fold["all"]) == 114)
                for fold, records_ in by_fold.items():
                    trace.update(pack.encoded([mode, teacher, source, fold]))
                    by_fold[fold] = report(records_, trace)
                    anchors = before[mode]["studies"][teacher]["sources"][fold]["values"]
                    for side, rows in by_fold[fold]["metrics"].items():
                        check(rows["stale"][8] == anchors[7] and rows["drop"][8] == anchors[7^(1<<s)])
                        if side != "balanced" and fold != "all":
                            for k, row in rows.items():
                                full[source][k] &= row[10]>0 and row[12]==0
        verdict[mode] = full
    clock["summaries"] = h.elapsed(start)
    clock["total"] = h.elapsed(t0)
    files = {k: old.digest(HERE/k) for k in ("actions.json", "score.py", "test_score.py")}
    return dict(sources=files, fields=FIELDS, per_task=trace.hexdigest(), verdict=verdict,
                studies=studies), clock


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    previous.save(sys.argv[1], *evaluate(Path(sys.argv[2]), Path(sys.argv[3])))
