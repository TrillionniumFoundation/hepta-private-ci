"""Verify synthetic threshold edge cases and actual model summaries."""
import json
from pathlib import Path
import sys
import numpy as np
from bias_intervals import J, MIN, MAX, intervals, predict, rank, real


def cases():
    rng = np.random.default_rng(1)
    z = rng.normal(size=(200,6,7)).astype(np.float32)
    y = rng.integers(-1,7,(200,6))
    y[:10] = z[:10].argmax(-1)
    # At equal logits, index 2 beats J and index 4 loses to J.
    for i,index in enumerate((2,4)):
        z[i,:,:] = -2
        z[i,:,index] = 0
        z[i,:,J] = 0
        y[i,:] = J
    # Repeated equalities, an impossible rival, and a float32 rounding plateau.
    y[2,:] = -1
    y[2,0] = 0
    z[2,0] = np.arange(7)
    z[3,:,J] = np.float32(1000000)
    z[3,:,2] = z[3,:,J]
    y[3,:] = J
    lo, hi = intervals(z,y)
    assert lo[0] == rank(np.nextafter(np.float32(0),np.float32(1)))
    assert lo[1] == rank(np.float32(-0.))
    assert lo[2] >= hi[2] and 0 < real(lo[3]) < 1
    ks = set(map(rank, np.arange(-32,32.5,.5,dtype=np.float32)))
    for k in list(lo)+list(hi):
        ks.update([int(k)-1,int(k)])
    checked = 0
    for k in sorted(ks):
        if MIN <= k <= MAX:
            b = real(k)
            assert rank(b) == k
            ok = ((predict(z,b)[0] == y) | (y == -1)).all(1)
            assert np.array_equal(ok, (lo <= k) & (k < hi))
            checked += 1
    return checked


def audit(report):
    cube = json.loads((Path(__file__).resolve().parent / "../../wsp_joint_20261214/cloud/scan_validation_cube.json").read_bytes())
    assert report["F_evaluated"] is False and report["bounds"] == [-32,32]
    assert report["base"] == cube["base_sha256"] and report["child"] == cube["child_sha256"]
    assert set(report["arms"]) == {"00","01","10","11"}
    matches = 0
    for key,r in report["arms"].items():
        tr = r["fitted65"]
        assert tr["new"] == 1 and tr["old"] == 64
        assert tr["bias"] == float(np.float32((tr["lower"]+tr["upper"])/2))
        assert r["train65"]["bias"] == tr["bias"] and r["train65"]["full_forward_rechecked"]
        oracle = r["C_ceiling"]
        assert r["ceiling"]["bias"] == oracle["bias"] and oracle["old"] >= 992
        for suffix,tag in [("0","base"),("1","published")]:
            ref = cube["arms"][key+suffix]
            assert r[tag]["params_sha256"] == ref["params_sha256"]
            for idx,side in enumerate(("new","old")):
                m = ref["metrics"][side]
                assert round(m["n"] * m["em_child"]) == r[tag][side]
                matches += (r[tag]["prediction_sha256"][idx] == ref["validation_prediction_sha256"][side])
        for tag in ("base","published","train65","ceiling"):
            if r[tag]["old"] >= 992:
                assert (oracle["new"],oracle["old"]) >= (r[tag]["new"],r[tag]["old"])
    assert report["arms"]["11"]["ceiling"]["full_forward_rechecked"]
    return matches


def compare_objectives(intervals_report, study):
    assert study["F_evaluated"] is False and study["train_rows"] == 65 and study["opt_steps"] == 300
    assert set(study["arms"]) == set(intervals_report["arms"])
    for bits, arm in study["arms"].items():
        c = arm["candidates"]
        assert set(c) == {"adam_0.0001", "adam_0.001", "adam_0.01", "adam_0.1", "ce_min", "midpoint"}
        assert c["ce_min"]["train_ce"] <= min(x["train_ce"] for x in c.values()) + 1e-12
        assert abs(c["ce_min"]["derivative"]) < 1e-7
        assert c["midpoint"]["train_correct"] == 65
        assert all(c["midpoint"][k] == intervals_report["arms"][bits]["train65"][k] for k in ("bias","new","old"))
        assert sum(arm["new_limit"].values()) == 2569
        assert all(0 <= x["new"] <= arm["new_limit"]["individually_reachable"]
                   and x["old"] == 997 for x in c.values())
    assert study["arms"]["11"]["candidates"]["ce_min"]["full_forward_rechecked"]
    assert study["arms"]["11"]["candidates"]["adam_0.001"]["full_forward_rechecked"]


if __name__ == "__main__":
    print("synthetic bias values x 200 sequences", cases())
    if len(sys.argv) > 1:
        print("matching prediction digests out of 16", audit(json.loads(Path(sys.argv[1]).read_bytes())))
    if len(sys.argv) > 2:
        compare_objectives(*(json.loads(Path(p).read_bytes()) for p in sys.argv[1:3]))
        print("4 matched scalar objectives checked")
