"""Recompute validation choices and all paired comparisons from public SSE tables."""
from hashlib import sha256
import json
from math import fsum, isclose, isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "bebb2539c0d57cac029042312f30c9e51e5ae168"
RESULT = "6b2c3c7df20201014c5d178d4f6eb1cc33254c0e442b2f270f0ec1f6591e53f6"
REPLAY = "e6a55013bca848cc16490b4f044794204a2e8d0154c49e4e6c9b33ebe0058a9d"


def need(ok, name):
    if not ok:
        raise ValueError(name)


def read(name, h, raw=False):
    data = (HERE/name).read_bytes()
    need(sha256(data).hexdigest() == h, name)
    return data if raw else json.loads(data)


def same(a, b):
    return isclose(a, b, rel_tol=1e-12, abs_tol=1e-17)


def summary():
    s = read("speech_trial.json", RESULT)
    q = read("speech_replay.json", REPLAY)
    need(q["plan"] == PLAN == s["plan"] and s["base"] == REPLAY and s["words"] == 128 and
         q["targets"] == 5532940 and not s["real_user"] and not s["settlement"], "scope")
    for k, h in s["sources"].items():
        read(k, h, True)
    ref = {k: v["mse"]["normal"] for k, v in q["results"].items()}
    ref.update(silence=q["baselines"]["silence"], mean=q["baselines"]["training_mean_waveform"])
    need(s["controls"] == ref and all(v["reload"] for v in q["results"].values()), "baseline")
    totals = []
    shared = None
    for i, (r, seed) in enumerate(zip(s["rows"], [2963, 2971, 2973, 2975, 2963], strict=True)):
        name = "init" if i < 4 else "trained"
        need((r["seed"], r["mode"]) == (seed, name), "design")
        need(seed != 2963 or r["order"] == q["order"], "stream")
        for tag, meta in r["budget"].items():
            need(meta["total"] == 64*meta["full_frames"]+meta["omitted_samples"] and
                 0 <= meta["omitted_samples"] <= 63*meta["partial_frames"] <= 63*16*int(tag) and
                 0 < meta["unique"] <= 256 and 0 <= meta["retained_variance"] <= 1, "targets")
        need(set(r["grid"]) == {"terminal", "pair", "current", "pca", "cosine"}, "arms")
        for key, rows in r["grid"].items():
            grid = [(n, v) for n in (50, 100) for v in (1e-6, 1e-4, 1e-2, 1.)]
            if key == "pca":
                grid = [(50, 0.), (100, 0.)]
            if key == "cosine":
                grid = [(0, 0.)]
            need([(a, b) for a, b, _ in rows] == grid and all(0 <= c < 4 for _, _, c in rows)
                 and min(rows, key=lambda x: x[-1]) == r["selected"][key], "validation")
        need(all(t > 0 for t in r["state_ns"]+list(r["fit_validation_ns"].values())+
                 [n for a in r["test_encode_decode_ns"].values() for n in a]), "timing")
        table = r["table"]
        need(table["file"] == f"speech_sse_{seed}_{name}.json", "name")
        raw = read(table["file"], table["sha256"])
        n, errs = raw["lengths"], raw["errors"]
        need((raw["mode"], raw["seed"]) == (name, seed) and len(n) == 64 and
             all(type(t) is int and 1 <= t <= 4096 for t in n) and sum(n) == s["samples"] == 180493, "split")
        shared_now = [n]+[errs[k] for k in (*ref, "cosine")]
        if i:
            need(shared == shared_now, "shared controls")
        shared = shared_now
        require_keys = {k+post for k in r["grid"] for post in ("", "_zero", "_swap")} | {"pair_past_swap"}
        need(set(r["test"]) == require_keys and set(errs) == require_keys | set(ref)
             and set(r["compare"]) == set(errs)-{"pair"}, "roles")
        values = {}
        for key, e in errs.items():
            need(len(e) == 64 and all(isfinite(x) and x >= 0 for x in e), "SSE")
            values[key] = fsum(e)/sum(n)
            need(same(values[key], {**ref, **r["test"]}[key]), "weighted")
            if key == "pair":
                continue
            delta = [a-b for a, b in zip(e, errs["pair"], strict=True)]
            left = [fsum(delta[:j]+delta[j+1:])/(sum(n)-n[j]) for j in range(64)]
            w, t, lo, hi = r["compare"][key]
            need(w == sum(x > 0 for x in delta) and t == delta.count(0) and same(lo, min(left))
                 and same(hi, max(left)), "paired "+key)
        totals.append(dict(seed=seed, mode=name, pair=values["pair"],
                           rel_silence=1-values["pair"]/ref["silence"],
                           rel_pca=values["pair"]/values["pca"]-1,
                           wins={k: x[0] for k, x in r["compare"].items()},
                           deletion_pass=[k for k, x in sorted(r["compare"].items()) if x[2] > 0]))
    primary = [r["test"]["pair"] < min(ref["silence"], ref["mean"], r["test"]["pair_swap"])
               for r in s["rows"][1:4]]
    original = totals[0]["pair"] < ref["hcsn_state"]
    need(s["primary"] == primary and s["original"] == original and s["passed"] == (original and all(primary)),
         "decision")
    return dict(plan=PLAN, trial=RESULT, primary=primary, original=original, rows=totals, settlement=False)


if __name__ == "__main__":
    print(json.dumps(summary(), sort_keys=True, allow_nan=False, separators=(",", ":")))
