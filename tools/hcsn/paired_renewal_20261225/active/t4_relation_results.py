"""Reconstruct all GPU decisions, compare CPU, and bound every admissible top-1 change."""

from pathlib import Path
from hashlib import sha256
from statistics import median, mean
import json
import numpy as np
from route_results import one, SEEDS, ARMS
from learned_routes import read_logits
from soft_record import decode
from relation_results import read, check, remeasure
from relation_data import Corpus


def proof(meta):
    r = read("relation_t4_receipt.json")
    assert (
        r["manifest"]["sha256"]
        == r["artifact"]["sha256"]
        == "6ae0ac9bc759ebdb5d0ff1cf9d6ca5eec2be3d3ead5dc31e7bfed499dbfa9d3d"
    )
    assert (
        r["source"]
        == meta["source"]
        == "4c89bfcf88eaaa2084898456338aab41225605048ef68b82aefe857631d3111c"
    )
    assert (
        r["state"] == "COLLECTED"
        and not r["missing"]
        and r["outcome"]["compute_succeeded"]
        and r["release"] == "released"
    )
    assert (
        meta["model"] == "Tesla T4"
        and meta["device"] == "cuda"
        and meta["check"] == sum(i * i for i in range(747))
    )
    assert 0 < meta["peak"] < 8 * 1024**3 and meta["steps"] == 192
    assert list(meta["records"]) == ["full", "half"]
    merged = dict(
        meta,
        records={
            k: [row for f in files for row in read(f)]
            for k, files in meta["records"].items()
        },
    )
    raw = (json.dumps(merged, allow_nan=False, separators=(",", ":")) + "\n").encode()
    assert (
        sha256(raw).hexdigest() == r["manifest"]["sha256"]
        and len(raw) == r["manifest"]["size"] == r["artifact"]["bytes"]
    )
    return merged["records"]


def context():
    blob = read("t4_context.json")
    check(blob["source"])
    c = Corpus.__new__(Corpus)
    c.splits = {"dev": slice(0, 64), "test": slice(64, 192)}
    for k, r in blob["fields"].items():
        setattr(c, k, decode(r))
    assert c.base.shape == c.template.shape == c.entity.shape == (
        192,
        16,
    ) and c.relation.shape == (192,)
    return c, {
        k: (decode(d["inverse"]), decode(d["seen"])) for k, d in blob["splits"].items()
    }


def scores(c, trigger):
    z = np.where(trigger, c.new[:, None], c.base)
    return ((z[:, :3] == c.new[:, None]).all(1) & (z[:, 3:] == c.base[:, 3:]).all(1))[
        64:
    ]


def sensitivity(c, idx, seen, trigger, values, selected, record):
    # Bound admissible labels using measured max logit error, including FP32 subtraction.
    eps = float(record["max_gap"]) * (1 + 2**-22) + 1e-12
    assert record["changed"] in [0, 1]
    if record["changed"] == 0:
        return None
    alternatives = (
        values.astype(np.float64) >= values.max(1)[:, None].astype(np.float64) - 2 * eps
    )
    alternatives[np.arange(len(values)), selected] = False
    pairs = np.argwhere(alternatives)
    assert len(pairs) > 0
    init = scores(c, trigger)
    entries = []
    for i, j in pairs:
        cand = selected.copy()
        cand[i] = j
        q = c.route(cand[idx])
        after = scores(c, q)
        d = c.measure(q, seen)["test"]
        assert d["both"] == int(after.sum())
        entries.append(
            dict(
                query=int(i),
                label=int(j),
                switches=int((q[64:] != trigger[64:]).sum()),
                gained=int((after & ~init).sum()),
                lost=int((init & ~after).sum()),
                **{k: d[k] for k in ["both", "para", "other", "near"]},
            )
        )
    bounds = {
        k: [min(q[k] for q in entries), max(q[k] for q in entries)]
        for k in ["switches", "both", "para", "near", "other", "gained", "lost"]
    }
    return dict(rows=entries, bounds=bounds)


def one_budget(mode, rows, c, idx, seen, base, phys):
    n = {"full": 271, "half": 270}[mode]
    assert (
        len(rows) == 21
        and idx.shape == seen.shape == (192, 16)
        and set(idx.flat) == set(range(n))
    )
    summary = {}
    check(base["files"])
    perf = {}
    for seed in SEEDS:
        host = read(f"learn_{mode}_{seed}.json")
        check(host["source"])
        fixed = {r["model"]: r for r in host["records"]}
        query = [r for r in rows if r["seed"] == seed]
        assert {r["model"] for r in query} == set(ARMS)
        for row in query:
            a = row["model"]
            tag = f"{seed}_{a}"
            cpu = fixed[a]
            assert (
                row["stream"] == cpu["stream"]
                and row["parameters"] == cpu["parameters"]
            )
            assert [s[0] for s in row["history"]] == [1, 64, 192] and all(
                np.isfinite(z) for i, z in row["history"]
            )
            one(row, n)
            vals = read_logits(row, n)
            top = np.array(row["first"])
            mask = c.route(top[idx])
            u = c.measure(mask, seen)
            remeasure(
                u,
                phys,
                read("relation_ids.json")["dev"] + read("relation_ids.json")["test"],
            )
            old = c.route(np.array(cpu["first"])[idx])
            assert all(
                base["arms"][tag][k] == v for k, v in c.measure(old, seen).items()
            )
            now = scores(c, mask)
            before = scores(c, old)
            assert (
                int(now.sum()) == u["test"]["both"]
                and int(before.sum()) == base["arms"][tag]["test"]["both"]
            )
            p = row.get("physical")
            bound = None
            if a in ("phase", "plain"):
                assert p["n"] == n and p["price_words"] == n * 25 * 32
                bound = sensitivity(c, idx, seen, mask, vals, top, p)
            else:
                assert p is None
            diag = dict(
                seconds=row["train"],
                query_seconds=row["test"],
                parameters=row["parameters"],
                device_changes=int((top != np.array(cpu["first"])).sum()),
                switches=int((old[64:] != mask[64:]).sum()),
                device_gained=int((now & ~before).sum()),
                device_lost=int((before & ~now).sum()),
                cpu_both=int(before.sum()),
                test=u["test"],
                physical=p,
                sensitivity=bound,
                winners=np.packbits(now, bitorder="little").tobytes().hex(),
                route=sha256(mask.tobytes()).hexdigest(),
            )
            summary[tag] = diag
            perf.setdefault(a, []).append(diag)
    report = {}
    for a in sorted(perf):
        group = perf[a]
        strict = [q["test"]["both"] for q in group]
        report[a] = dict(
            strict=strict,
            cpu=[q["cpu_both"] for q in group],
            train=median(q["seconds"] for q in group),
            step_changes=sum(q["device_changes"] for q in group),
            **{
                k: mean(q["test"][k] for q in group)
                for k in ["para", "other", "near", "both"]
            },
        )
    return dict(summary=report, details=summary)


def run():
    meta = read("relation_t4_meta.json")
    records = proof(meta)
    c, split = context()
    base = read("learned_routes.json")
    phys = read("relation_physical.json")["rows"]
    code = [
        "t4_relation_results.py",
        "t4_context.json",
        "relation_t4_meta.json",
        "relation_t4_receipt.json",
        "bundle_relation.py",
        "learned_routes.py",
        "learned_routes.json",
        "route_results.py",
        "relation_results.py",
        *[f for q in meta["records"].values() for f in q],
    ]
    return dict(
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in code},
        modes={
            k: one_budget(k, v, c, *split[k], base[k], phys) for k, v in records.items()
        },
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
