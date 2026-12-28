"""Fast consistency checks for recorded aggregates. No archive or compiler required."""
from fractions import Fraction as Q
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent


def read(stem):
    return json.loads((ROOT/(stem+".json")).read_text())


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    tree = read("tree")
    assert tree["total_intervals"]==sum(x["intervals"] for x in tree["tree"])==2475
    assert tree["total_robust_actions"]==sum(x["robust_actions"] for x in tree["tree"])==2125
    for case in tree["tree"]:
        assert case["max_floating_violation"] < 3e-11
        assert all(Q(int(e["upper"]),1<<24) >= Q(e["exact"]) for e in case["roots"])
    s = read("stress")
    assert s["exact_pairs"]==s["thin_actions"]==s["sparse_pairs"]==1649
    assert s["affine_points"]==9153 and s["matched_upper"]==5723
    c = read("construct")
    assert c["nodes"]==sum(t["nodes"] for t in c["trials"])==756
    assert sum(t["positive"] for t in c["trials"])==384
    h = read("history")
    assert h["joint_32"]["feedback"]==92 and h["v8"]["feedback"]==0
    assert all(t["max_abs_error"]<1e-11 and t["slots"]==9072 and
               t["paths"]==432 and t["summary_values"]==544 for t in h.values())
    r = read("real")
    assert r["events"]==dict(by_slot=[305,305,305,269],with_pooling=1804)
    assert r["atom_ceiling_mismatches"]==0
    assert all(t["same_actions"]==2360 for t in r["checks"])
    w = read("witness")
    assert w["tests"]==1785 and w["unit"]==2**24
    cases = {}
    positive, zero = [], []
    for stem in ("bracket","affine","narrow8","narrow16","narrow32","narrow64"):
        for row in read(stem):
            n, width = row["n"], row.get("width",row["n"])
            affine = row.get("affine",False)
            eps = Q(row["eps"],row.get("denominator",10000))
            side = row["side"]
            key=(n,width,eps,side,affine)
            assert side in ("L","U") and key not in cases
            assert len(row["root"])==9 and min(row["root"])>=0
            assert len(row["by_phase"])==4 and max(row["by_phase"])==row["max_exercise"]
            assert 0<=max(row["root"])<=max(row["max_wait"],row["max_exercise"])
            cases[key]=row
            if side=="L" and min(row["root"])>0:
                positive.append(eps)
            elif side=="U" and max(row["max_wait"],row["max_exercise"])==0:
                zero.append(eps)
    for key,r in cases.items():
        n,width,e,d,affine=key
        prior=cases.get((n,width,e,d,False))
        if prior is not None and affine:
            sign=1 if d=="L" else -1
            for k in ("root","by_phase"):
                assert all(sign*(a-b)>=0 for a,b in zip(r[k],prior[k]))
    assert max(positive)==Q(14600,1000000) < min(zero)==Q(14750,1000000)
    print(f"{len(cases)} grid checks. Critical contamination in "
          f"({float(max(positive)):.4%}, {float(min(zero)):.4%}].")


if __name__ == "__main__":
    main()
