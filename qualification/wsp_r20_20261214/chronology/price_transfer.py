"""Evaluate the predeclared PRICE readouts on compressed frozen forward tensors.

No optimizer receives the new date. The only edits occur in private bytearrays.
"""
from argparse import ArgumentParser
from bisect import bisect_left, bisect_right
from collections import Counter
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import bi5_r13 as b
from bi5_r13 import np, require
from check_bi5 import digest, PINS, read, restrict

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/"price"))
from route import Circuit, Pairs, parse, SCALE, log_softmax

HISTORY = ROOT.parent/"price/results/comparison.csv"
HISTORY_HASH = "64ee49495ea7dbe7c14ae0044422c582bc64b330f258d7021eec3669d6fc63c2"
LOCK_HASH = "29003d43c28efa6054c26ecb73a261f5a826db24f38eede71ce571b990203e92"
DECODER_HASH = "085282f586baa04e1ef458543904984af3e2726591f012102c81e144ee8cd115"
EDGES = (-10., -3., -1., 1., 3., 10.)
SUPPORT = np.array([45, 74, 110, 238, 589, 623, 670, 715])
BASE_SHA = "9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
PARENT_SHA = "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73"
REQUEST_SHA = "c9a97e27248f028ff1c2d10f0f0c56e5da896f192680c47a5101f3599e1ddd7d"
DAY_HASH = {
    11: "e90428db52170338270b6b0a02e4e2e39ce1cf35da13796e4f20151ee315f175",
    14: "64b555ce3c7b26604fcf6518ee2aaf3e4d0cd2a010f67845d928f38dd297a625",
}


def midpoint(g):
    return float((Decimal(str(g[1] / 100000.)) + Decimal(str(g[2] / 100000.))) / 2)


def classify(groups, times, anchor):
    """Exact order of public_tick_contract.label_outcome primary binary64 class."""
    i = bisect_left(times, anchor)
    require(i < len(times) and times[i] == anchor, "missing history anchor")
    j = bisect_left(times, anchor+300000)
    if j >= len(times) or times[j] > anchor+305000:
        return -1, "outcome_wait"
    if any(g[1] == 0 for g in groups[i:j+1]):
        return -1, "conflict"
    if any(v-u > 30000 for u, v in zip(times[i:j], times[i+1:j+1])):
        return -1, "path_gap"
    scaled = 10000 * (midpoint(groups[j])/midpoint(groups[i])-1) / 100
    if abs(scaled) > 8:
        return -1, "outside_profile"
    primary = bisect_right(EDGES, scaled * 100)
    m, n = sum(groups[i][1:]), sum(groups[j][1:])
    exact = Fraction(10000 * (n-m), m)
    return primary, "ok" if primary == bisect_right(EDGES, exact) else "boundary"


def raw_day(ticks, day, clocks):
    path = ticks/"2026"/"11"/str(day)
    panels, audit = b.build(path, f"2026-12-{day}")
    signature = b"".join(bytes.fromhex(audit["hours"][str(h)]["sha256"]) for h in range(5,16))
    require(sha256(signature).hexdigest() == DAY_HASH[day], "unregistered hour set")
    groups = []
    for hour in range(5, 16):
        start = int(np.datetime64(f"2026-12-{day}", "ms").astype(int)) + hour*b.HOUR
        raw = (path/f"{hour:02}h_ticks.bi5").read_bytes()
        require(sha256(raw).hexdigest() == audit["hours"][str(hour)]["sha256"], "source changed")
        groups.extend(b.decode(raw, start)[0])
    times = [g[0] for g in groups]
    valid, result = {}, {}
    for name in clocks:
        p = panels[name]
        anchors = p["t"][p["ix"]] - p["age"]
        classes = [classify(groups, times, int(t)) for t in anchors]
        label = np.asarray([v[0] for v in classes], dtype="i8")
        valid[name] = (p, anchors, label)
        result[name] = dict(slots=len(p["t"]), states=len(anchors),
                            label_outcomes=dict(Counter(v[1] for v in classes)),
                            known=int(np.sum(label >= 0)),
                            payment_holes=np.isnan(p["pay"][p["ix"], :, 0]).sum(0).tolist(),
                            inputs_sha256=audit["panels"][name]["inputs_sha256"])
    return valid, result


def source_check(ref, data):
    for k in ("R13/control/sample.npz", "WSP12/quality/panel.npz"):
        require(digest(ref/k) == PINS[k], "archival reference")
    panel = np.load(ref/"WSP12/quality/panel.npz", allow_pickle=False)
    sample = np.load(ref/"R13/control/sample.npz", allow_pickle=False)
    truth = {}
    for n, (p, anchor, label) in data.items():
        expected = restrict(read(sample, n), p["t"])
        for key in expected:
            require(np.array_equal(expected[key], p[key], equal_nan=True), f"R13 {n} {key}")
        idx = np.isin(panel[n+"_t"][panel[n+"_id"]], p["t"])
        old = panel[n+"_lab"][idx]
        require(np.array_equal(old, label), f"R12 labels {n}")
        at = sample[n+"_t"][sample[n+"_ix"]]
        mask = np.isin(at, p["t"])
        require(np.array_equal(at[mask] - sample[n+"_age"][mask], anchor), "R13 anchor")
        truth[n] = sample[n+"_z"][mask]
    return truth


def freeze(ref):
    """Recreate and verify exactly eight historical F32 edits before any new input."""
    require(digest(HISTORY) == HISTORY_HASH, "historical registry")
    require(digest(ROOT/"PRICE_LOCK.md") == LOCK_HASH, "transfer protocol")
    require(digest(Path(b.__file__)) == DECODER_HASH, "decoder")
    with HISTORY.open() as f:
        hashes = {r["arm"]: r["hash"] for r in csv.DictReader(f)}
    c = Circuit(ref)
    a = c.a
    registry, factors = {}, {}
    sa, sb = a.spans["3.A"], a.spans["3.B"]
    for arm, guard, size in (("keep8", True, 7), ("free7", False, 6)):
        support, proposal = c.proposal(size, guard)
        require(np.isin(support, SUPPORT).all(), "cached subspace")
        for kind in (None, "pair", "energy", "ce"):
            name = arm if kind is None else arm+"_adam_"+kind
            v = proposal if kind is None else c.adam(support, guard, kind)
            golden, info = c.physical(SCALE, support, v)
            image = bytearray(a.raw)
            try:
                row = c.A.copy()
                row[support] = (v[support]+c.p[support])/float(np.float32(SCALE))
                image[sa] = np.asarray(row, "<f4").tobytes()
                image[sb] = np.asarray([SCALE], "<f4").tobytes()
                require(sha256(image).hexdigest() == hashes[name] == info["hash"], "unknown edit")
                adapter, spans = parse(image)
                require(spans == a.spans, "tensor layout")
                alpha = adapter["3.A"].ravel() - c.A
                beta = adapter["3.B"].item()
                require(np.array_equal(np.flatnonzero(alpha), support), "edit support")
                factors[name] = (alpha[SUPPORT], beta)
                z = a.Hcur @ (a.w-a.p + beta*(c.A+alpha)) + a.bias
                require(np.max(abs(z-golden)) < 1e-11, "readback mismatch")
                registry[name] = dict(sha256=info["hash"], words=info["words"])
            finally:
                image[sa], image[sb] = a.raw[sa], a.raw[sb]
                require(bytes(image) == a.raw, "restore")
    require(len(registry) == 8 and c.nundo == 8, "registry or restore count")
    return c, registry, factors


def predict(cache, name, p, anchor, c, factors):
    """Read the actual base, adapter projection and F32 hidden entries on the union."""
    require(np.array_equal(cache["support"], SUPPORT), "column order")
    def get(k):
        return cache[name+"_"+k]
    require(np.array_equal(get("ix"), p["ix"]), "slots")
    require(np.array_equal(get("anchor_ms"), anchor), "anchor")
    raw, hidden, proj, base = (get(k) for k in ("z", "H", "HA", "base"))
    require(raw.dtype == hidden.dtype == np.float32 and base.dtype == proj.dtype == np.float64,
            "forward precision")
    require(raw.shape == proj.shape == base.shape == (len(anchor), 7), "scores")
    require(hidden.shape == (*raw.shape, len(SUPPORT)), "hidden view")
    require(all(np.isfinite(w).all() for w in (base, hidden, proj, raw)), "finite forward")
    source = base+c.B*proj
    err = float(np.max(abs(source-raw)))
    require(err < 1e-4, "raw readout mismatch")
    require(np.array_equal(raw.argmax(1), source.argmax(1)), "source argmax mismatch")
    results = dict(source=source, early177=np.broadcast_to(np.log(c.hist), source.shape),
                   external_quarter=source*.25, external_eighth=source*.125)
    for arm, (delta, beta) in factors.items():
        results[arm] = base + beta*(proj+hidden@delta)
    return results, raw, err


def metrics(clock, targets, outputs):
    use = targets >= 0
    y = targets[use]
    require(len(y) > 0, "no classified states")
    pairs = Pairs(np.zeros(len(y)), y) if len(np.unique(y)) > 1 else None
    source = outputs["source"].argmax(1)
    rows = []
    for arm, logits in outputs.items():
        z = logits[use]
        top = logits.argmax(1)
        nll = -log_softmax(z, axis=1)[np.arange(len(y)), y].mean()
        loss = pairs.loss(z) if pairs else None
        rows.append(dict(clock=clock, arm=arm, known=len(y), pairs=len(pairs.i) if pairs else 0,
                         nll=nll, pair_loss=loss, hits=int(np.sum(top[use] == y)),
                         top1=float(np.mean(top[use] == y)), flips_all=int(np.sum(source != top)),
                         flips_known=int(np.sum(source[use] != top[use])),
                         lost_hits=int(np.sum((source == targets) & (source != top)))))
    return rows


def bind_forward(path, path11, path14, c):
    record = json.loads(path.read_bytes())
    verified = record["receipt"]
    require(verified["request"] == REQUEST_SHA, "forward input binding")
    require(verified["verified_after"] is True and verified["adapter"] == sha256(c.a.raw).hexdigest(),
            "frozen forward adapter")
    require(verified["base"] == BASE_SHA and verified["parent"] == PARENT_SHA,
            "base and parent")
    require(record["arrays"]["11"] == digest(path11), "11 forward file")
    if path14 is not None:
        require(record["arrays"]["14"] == digest(path14), "14 forward file")
    return dict(request_sha256=verified["request"], base_sha256=BASE_SHA,
                parent_sha256=PARENT_SHA, verified_after=True)


def run(ref, ticks, path11, path14, out, receipt):
    c, registry, factors = freeze(ref)
    d11, audit11 = raw_day(ticks, 11, "YWXZ")
    old = source_check(ref, d11)
    print("R12 classification and R13 inputs/payments match", {k:v["known"] for k,v in audit11.items()})
    if path11 is None:
        require(path14 is None and out is None, "11 December replay required")
        return
    require(receipt is not None, "supply the transport unpack receipt")
    binding = bind_forward(receipt, path11, path14, c)
    panel11 = np.load(path11, allow_pickle=False)
    for name, (p, anchor, label) in d11.items():
        z, raw, err = predict(panel11, name, p, anchor, c, factors)
        src = old[name]
        delta = float(np.max(abs(raw-src)))
        require(delta < 1e-4 and np.array_equal(raw.argmax(1), src.argmax(1)), "Dec 11 source")
        known = label >= 0
        audit11[name].update(source_max_abs=delta, reconstructed_max_abs=err,
                             archived_hits=int(np.sum(src[known].argmax(1) == label[known])),
                             reproduced_hits=int(np.sum(raw[known].argmax(1) == label[known])))
        if name == "Y":
            mask = c.a.day == c.a.days[-1]
            require(np.array_equal(c.a.y[mask], label), "PRICE labels")
            require(np.max(abs(z["source"] - c.a.z0[mask])) < 1e-4, "PRICE archive forward")
            h = c.a.Hcur[mask]
            error = max(float(np.max(abs(z[arm] - (
                h @ (c.a.w-c.a.p+beta*(c.A+expand(delta)))+c.a.bias))))
                        for arm, (delta, beta) in factors.items())
            require(error < 1e-4, "edited reference reconstruction")
            audit11[name]["max_over_eight_edits"] = error
    print("11 December frozen replay", audit11)
    if path14 is None:
        return
    require(out is not None, "output path")
    d14, audit14 = raw_day(ticks, 14, "YWXZA")
    panel14 = np.load(path14, allow_pickle=False)
    rows = []
    for name, (p, anchor, label) in d14.items():
        z, raw, err = predict(panel14, name, p, anchor, c, factors)
        audit14[name]["reconstructed_max_abs"] = err
        rows.extend(metrics(name, label, z))
    require(len(rows) == 60, "clock/arm coverage")
    audit = dict(registry=registry, lock_sha256=LOCK_HASH, history_sha256=HISTORY_HASH, **binding,
                 source_sha256=sha256(c.a.raw).hexdigest(), dec11=audit11, dec14=audit14,
                 private_cache_sha256={"dec11":digest(path11), "dec14":digest(path14)})
    out.mkdir(parents=True, exist_ok=True)
    with (out/"price_dec14.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    (out/"price_audit.json").write_text(json.dumps(audit, indent=2, allow_nan=False)+"\n")
    print("Scored", len(rows), "clock-arm combinations")


def expand(delta):
    full = np.zeros(768)
    full[SUPPORT] = delta
    return full


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("ref", type=Path)
    parser.add_argument("ticks", type=Path)
    for key in ("cache11", "cache14", "out", "receipt"):
        parser.add_argument("--"+key, type=Path)
    opt = parser.parse_args()
    run(opt.ref, opt.ticks, opt.cache11, opt.cache14, opt.out, opt.receipt)
