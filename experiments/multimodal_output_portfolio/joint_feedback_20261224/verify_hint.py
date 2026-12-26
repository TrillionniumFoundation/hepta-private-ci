"""Enumerate the disclosure partitions and check binary-flip intervals from CE vectors."""
import numpy as np
from hint_opt import bits, book, choose, paired
from hint_eval import combine
from clock_opt import BASE
from av_opt import ETA
from verify_extension import check, close, sha, read
import verify_extension as ev



def test_interval(pair, values, target, result):
    u, v = [np.exp(-ETA*np.array(values[str(m)]["ce"])) for m in pair]
    a = np.where(bits(pair[0]), u, v)
    b = np.where(bits(pair[0]), v, u)
    points = [0., .5, 1.]
    if result is not None:
        points += [*result, .5*sum(result)]
    for e in points:
        d = float(np.max((1.-e)*a+e*b-np.exp(-ETA*np.asarray(target))))
        if result and result[0] <= e <= result[1]:
            check(d <= 1.e-11, "valid channel")
        else:
            check(d >= -1.e-11, "unsupported channel")


def verify():
    f = read("hint-freeze")
    out = read("hint-results")
    clocks = read("clock-freeze")
    results = read("clock-results")
    for k, h in f["source"].items():
        check(sha(k) == h, "source")
    check(out["parent"] == sha("clock-results.json") and out["training"] == sha("hint-freeze.json")
          and out["code"] == sha("hint_eval.py"), "chain")
    for subset, v in f["subsets"].items():
        parent = clocks["models"][subset+"_dist_feedback"]
        refs = parent["baselines"]
        bound = np.max(list(refs.values()), 0)
        check(len(v) == 15, "nonempty cells")
        for key, r in v.items():
            g = bits(int(key))
            check(len(r["table"]) == 64 and r["low"] <= r["high"] and
                  abs(bound-r["target"]).max() < 1.e-11, "bounds")
            close(min((r["ce"]-bound)[g]), r["low"], "value")
            close(max(min((refs[z]-bound)[g]) for z in BASE), r["witness_margin"], "embedded")
            check(r["witness_margin"] <= r["low"]+1.e-11, "best")
            if g.sum() == 1:
                close(r["high"], max(r["low"], parent["known"][int(g.argmax())]["value"]
                      +r["fitted_gap"]-bound[g][0]), "known clock")
    grid = book(f["subsets"])
    check(len(f["codes"]) == 15 and sum(t["count"] == 2 for t in grid) == 7, "partitions")
    for x, y in zip(grid, f["codes"], strict=True):
        check(all(y[k] == z for k, z in x.items()), "code")
        if x["count"] == 2:
            for label, z in f["subsets"].items():
                interval = paired(x["masks"], z, z["1"]["target"])
                check(interval == y["error"][label], "interval")
                test_interval(x["masks"], z, z["1"]["target"], interval)
    for k in ("any", "ordered"):
        z = f[k]
        check(z == choose(grid, k == "ordered") and z["possible"] == z["messages"] == 2
              and z["selected"] == [7, 8] and z["low"] > 0. > z["next_bound"], "minimum bit")
    for k, z in out["groups"].items():
        baseline = results["panels"][k]
        b = np.array(z["reference"])
        check(np.max(abs(b-baseline["best_reference"])) < 1.e-11, "reference")
        for m, d in z["states"].items():
            close(d["floor"], min((d["ce"]-b)[bits(int(m))]), "replay")
            check(d["peak"] <= 16.+1.e-10 and d["quality_error"] < 1.e-10, "direct")
        for r in grid:
            key = "-".join(map(str, r["masks"]))
            t = z["codes"][key]
            expected, _ = combine(r["masks"], z["states"], b)
            close(t["floor"], expected["floor"], "margin")
            close(t["uniform"], expected["uniform"], "mix")
            if r["count"] == 2:
                test_interval(r["masks"], z["states"], b, t["error"])
        check(z["selected"] == z["codes"]["7-8"], "frozen split")
        for key in BASE:
            c = z["paired"][key]
            check(c["delta"] > 0., "uniform")
        check((z["selected"]["floor"] >= 0.) == (k == "valid"), "all-date comparison")


if __name__ == "__main__":
    verify()
    print(ev.count)
