"""Repack immutable paired forecasts, check edited weights and evaluate independent vetoes."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import struct
import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.with_name("causal_stem_20261229")
RISK = HERE.with_name("causal_risk_20261229")
RELEASE = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
RISK_PINS = {
    "public_panel.json": "d211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771",
    "results/forecasts.npz": "8436f4febae957a4ecdc0236f6b5934d8275eb00e92c71c66a5fd08ba78b9acc",
    "results/evaluation.json": "41bee5c9ecbf8b97056488afc0b64c3dd71526c1b0a6febb407eab658d1f7b3e",
}
WIDTH = {"0.1B": 1024, "0.5B": 2048, "1B": 2560}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, pin):
    data = path.read_bytes()
    need(sha(data) == pin, path.name)
    return data


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as a:
        return {k: a[k] for k in a}


def checked_heads(stem, size):
    raw = [stem(f"results/{size}/{f}.npz") for f in ("weights", "ci_prior")]
    a, b = map(arrays, raw)
    need(a.keys() == b.keys() == {"version", "preset", "gain", "head", "book"}, "keys")
    for k in a.keys() - {"head"}:
        need(np.array_equal(a[k], b[k]) and a[k].tobytes() == b[k].tobytes(), "outside head")
    need(a["preset"].item() == size and a["head"].shape == (28, WIDTH[size]+1), "profile")
    h = a["head"].copy()
    h[8] *= np.float32(.75)
    h[8, -1] += np.float32(.225)
    need(h.dtype.str == "<f4" and h.tobytes() == b["head"].tobytes(), "PRED bytes")
    summary = json.loads(stem(f"results/{size}/transfer.json"))
    manifest = json.loads(stem(f"results/{size}/manifest.json"))
    need(sha(a["head"].tobytes()) == summary["parent"] == manifest["tensors"][-1][-1], "parent")
    need(sha(b["head"].tobytes()) == summary["candidate"], "edit")
    return [sha(a["book"].tobytes()), manifest["tensors"][0][-1], summary["parent"],
            summary["candidate"], sha(raw[0]), sha(raw[1])]


def alerts(p, cost):
    # The original transfer rule uses a strict inequality. Risk uses >= on failures.
    need(cost in (1, 5), "unknown cost")
    return p < .5 if cost == 1 else 6*(1-p) >= 1


def metrics(pairs, y, spans, cost):
    need(pairs.shape == (len(y), 2) and np.isfinite(pairs).all()
         and np.all((pairs >= 0) & (pairs <= 1)), "scores")
    grouped = defaultdict(list)
    for (group, start, n) in spans:
        integer = [Fraction(float(v)) for row in pairs[start:start+n] for v in row]
        grouped[group].append([sum((v-int(t))**2 for v, t in zip(
            integer[j::2], y[start:start+n], strict=True))/n for j in (0, 1)])
    brier = [float(sum(sum(item[j] for item in rows)/len(rows) for rows in grouped.values())/
                   len(grouped)) for j in (0, 1)]
    base, candidate = alerts(pairs, cost).T
    failure = y == 0
    fp = [int((x & ~failure).sum()) for x in (base, candidate)]
    fn = [int((~x & failure).sum()) for x in (base, candidate)]
    dropped = base & ~candidate
    added = dropped & failure
    saved = ~base & candidate & failure
    added_count, saved_count = int(added.sum()), int(saved.sum())
    risk = int(failure.sum())
    need(fn[1]-fn[0] == added_count-saved_count, "paired identity")
    def affected(mask):
        return [g for g, start, n in spans if mask[start:start+n].any()]
    baseline_or_new = base | candidate
    bypass = .75*pairs[:, 0]+.225
    error = float(abs(bypass-pairs[:, 1]).max())
    need(error < 3e-7 and np.array_equal(alerts(bypass, cost), candidate), "bypass")
    return dict(cost=cost, brier=brier, missed=fn, false_alarms=fp, failures=risk,
                dropped_alerts=int(dropped.sum()), added_misses=added_count, rescued=saved_count,
                worsened_workflows=len(affected(added)), worsened_repos=len(set(affected(added))),
                unchanged_with_or=bool(np.array_equal(baseline_or_new, base)),
                bypass_max_error=error, bypass_alert_disagreements=0,
                rejected_by_misses_only=bool(fn[1] > fn[0]),
                eligible_by_brier_and_event_gate=bool(brier[1] < brier[0] and not added_count))


def panel(buf, index, models, flows, labels, cost, data_digest):
    names = sorted(set(item[0] for item in flows))
    spans = []
    y = np.array(labels, dtype=np.uint8)
    need(((y == 1) | (y == 0)).all(), "labels")
    buf.extend(struct.pack(">BBBBH", index, len(names), len(flows), len(models), len(y)))
    buf.extend(bytes.fromhex(data_digest))
    start = 0
    for name, n in flows:
        group = names.index(name)
        spans.append((group, start, n))
        buf.extend(struct.pack(">BH", group, n))
        start += n
    need(start == len(y), "lengths")
    buf.extend(np.packbits(y, bitorder="little").tobytes())
    table = {}
    for size, pairs, pins, reference in models:
        pairs = pairs.reshape(-1, 2)
        need(np.array_equal(pairs, pairs.astype(">f4")), "inexact F32")
        buf.extend(struct.pack(">H", WIDTH[size]))
        for pin in pins:
            buf.extend(bytes.fromhex(pin))
        buf.extend(pairs.astype(">f4").tobytes())
        result = metrics(pairs, y, spans, cost)
        need(not result["eligible_by_brier_and_event_gate"], "unexpected promotion")
        for j, (brier, fn, fp) in enumerate(reference):
            need(abs(result["brier"][j]-brier) < 1e-13 and result["missed"][j] == fn
                 and result["false_alarms"][j] == fp, "disagreement with archive")
        table[size] = dict(primary=result, diagnostic=metrics(pairs, y, spans, 5 if cost == 1 else 1),
                           pins=pins, newly_missed_indices=np.flatnonzero(
                           (y == 0) & alerts(pairs[:, 0], cost) & ~alerts(pairs[:, 1], cost)).tolist())
    return dict(repos=len(names), workflows=len(flows), targets=len(y), source=data_digest, models=table)


def assemble():
    index = json.loads(read(STEM / "RELEASE.json", RELEASE))["files"]
    def stem(k):
        return read(STEM / k, index[k][1])
    def risk(k):
        return read(RISK / k, RISK_PINS[k])
    stem("protocol.md")
    stem("transfer.md")
    stem("transfer.py")
    earlier, reserve = [json.loads(stem(k+".json")) for k in ("panel", "reserve")]
    keys = {(row["repo"], row["workflow"]) for row in earlier}
    keys2 = {(row["repo"], row["workflow"]) for row in reserve}
    need(len(keys2) == len(reserve) == 64 and keys.isdisjoint(keys2), "workflow overlap")
    previous = {item[1] for row in earlier+reserve for item in row["events"]}
    need(len(previous) == 1520, "run overlap")
    for row in reserve:
        events = row["events"]
        need(len(events) == 8 and all(a[0] < b[0] for a, b in zip(events, events[1:])), "time")
    labels = [item[2] for row in reserve for item in row["events"][4:]]
    buf = bytearray(b"HCSNHST1" + bytes.fromhex(RELEASE))
    heads = {sz: checked_heads(stem, sz) for sz in WIDTH}
    models = []
    for size in WIDTH:
        raw = stem(f"results/{size}/reserve_outputs.npz")
        a = arrays(raw)
        need(a["truth"].shape == (64, 4) and a["truth"].flatten().tolist() == labels, "label shift")
        need(np.array_equal(.75*a["parent"]+.225, a["bypass"]), "bypass definition")
        pairs = np.stack([a[k][:, 3:] for k in ("parent", "assigned")], axis=-1)
        doc = json.loads(stem(f"results/{size}/transfer.json"))["all"]["scores"]
        ref = [(doc[k]["brier"], doc[k]["missed"], doc[k]["false_alarm"])
               for k in ("parent", "assigned")]
        models.append((size, pairs, heads[size]+[sha(raw)], ref))
    first = panel(buf, 1, models, [(r["repo"], 4) for r in reserve], labels, 1, sha(stem("reserve.json")))
    raw2 = risk("public_panel.json")
    frozen = read(RISK / "FREEZE.sha256", "e65f4993c7b124ff8d1b8554d63d9e2aeeb65241a140d21b5cd787c2ae380273")
    for line in frozen.decode().splitlines():
        pin, filename = line.split("  ")
        read(RISK / filename, pin)
    need(json.loads(risk("results/evaluation.json"))["freeze"] == sha(frozen), "risk protocol")
    rows = json.loads(raw2)
    repeats = Counter(i for row in rows for i in row["run_ids"])
    for row in rows:
        t = row["t"]
        need(len(t) == len(row["run_ids"]) == len(row["y"]) and set(row["y"]) <= {0, 1}
             and all(a < b for a, b in zip(t, t[1:])), "risk chronology")
    kept = [row for row in rows if previous.isdisjoint(row["run_ids"]) and len(row["y"]) >= 9
            and all(repeats[i] == 1 for i in row["run_ids"])]
    need(len({(r["repo"], r["workflow"]) for r in kept}) == len(kept), "duplicate risk workflow")
    need(len(kept) == 40 and not ({r["repo"] for r in kept} & {k[0] for k in keys|keys2}), "risk overlap")
    need(len({i for r in kept for i in r["run_ids"]}) == 3238, "risk duplicates")
    ids = [i for r in kept for i in r["run_ids"][8:]]
    y = [i for r in kept for i in r["y"][8:]]
    forecasts = risk("results/forecasts.npz")
    z = arrays(forecasts)
    need(ids == z["run_id"].tolist() and (1-z["failure"]).tolist() == y, "risk target identity")
    pairs = np.stack([1-z[k] for k in ("dense", "dense_prior")], axis=-1)
    doc = json.loads(risk("results/evaluation.json"))["full"]["methods"]
    ref = [(doc[k]["brier"], doc[k]["costs"]["5"]["fn"], doc[k]["costs"]["5"]["fp"])
           for k in ("dense", "dense_prior")]
    second = panel(buf, 2, [("0.1B", pairs, heads["0.1B"]+[sha(forecasts)], ref)],
                   [(r["repo"], len(r["y"])-8) for r in kept], y, 5, sha(raw2))
    return bytes(buf), dict(scope="offline paired forecast replay only", release=RELEASE,
        risk_pins=RISK_PINS, data_sha256=sha(buf), data_bytes=len(buf), primary_tests=4,
        candidate_adoptions=0, live_tasks=0, unique_targets=3174, paired_scores=3686,
        transfer=first, risk=second)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--create", action="store_true")
    args = p.parse_args()
    data, details = assemble()
    for name, raw in {"history.hex": data.hex()+"\n",
                      "LOCAL.json": json.dumps(details, indent=2, allow_nan=False)+"\n"}.items():
        path = HERE / name
        if args.create:
            with path.open("x") as f:
                f.write(raw)
        else:
            need(path.read_text() == raw, name)
        print(name, len(raw), sha(raw.encode()))
    print("decoded", len(data), sha(data))
