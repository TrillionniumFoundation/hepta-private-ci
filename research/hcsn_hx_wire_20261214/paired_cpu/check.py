"""Offline validation of the aggregate records, including cross-run checks."""
import json
from pathlib import Path
import numpy as np
import pen
import duration


def check(main, extra):
    assert main["data"]["sha256"] == [v[1] for v in pen.FILES.values()]
    assert main["data"]["source"] == pen.REV
    assert main["data"]["split"] == [pen.N, pen.N]
    assert main["data"]["duplicate_view_counts"] == [0,0]
    groups = main["data"]["test_padded_width_counts"]
    assert sum(groups.values()) == pen.N
    assert set(main["setup"]["seeds"]) == set(pen.SEEDS)
    chance = np.tile([1.,5.,10.],4)*np.repeat([1,1,len(groups),len(groups)],3)*100/pen.N
    np.testing.assert_allclose(main["chance_pct"], chance, atol=1e-6)
    keys = ["bp/"+k for k in pen.BP]+["cca/"+k for k in pen.CCA]
    if set(main["mean_pct"]) != set(keys):
        raise ValueError("missing or extra methods")
    rows = main["rows"]
    assert len(rows) == (len(keys)-2)*len(pen.SEEDS)+2
    for key in keys:
        selected = [r for r in rows if r["method"] == key]
        seeds = list(pen.SEEDS[:1] if key in ("cca/raw", "cca/quadratic") else pen.SEEDS)
        assert sorted(r["seed"] for r in selected) == sorted(seeds)
        if key.startswith("bp/"):
            assert all(r["params"] == 1384 for r in selected)
        values = np.asarray([r["recall"] for r in selected])
        assert np.all((0 <= values) & (values <= 100))
        assert np.all(np.diff(values.reshape(-1,4,3), axis=2) >= 0)
        assert np.all(values[:,:6] <= values[:,6:])
        np.testing.assert_allclose(values.mean(0), main["mean_pct"][key], atol=2e-6, rtol=0)
    for ref, estimates in main["paired_mR_pp"].items():
        for target, (a, b) in estimates.items():
            d = np.subtract(main["mean_pct"][ref], main["mean_pct"][target]).reshape(2, 6).mean(1)
            np.testing.assert_allclose([a[0],b[0]], d, atol=2e-6, rtol=0)
            assert a[1] <= a[2] and b[1] <= b[2]
    hard = extra["conditional"]
    assert set(hard["models"]) == set(duration.EXTRA)
    assert sum(int(k)*v for k,v in hard["group_counts"].items()) == hard["n"]
    assert min(map(int, hard["group_counts"])) >= 3
    np.testing.assert_allclose(hard["chance"], 100*sum(hard["group_counts"].values()) / hard["n"], atol=1e-6)
    for key, values in extra["full_recall_pct"].items():
        if "cca/"+key in keys:
            np.testing.assert_allclose(values, main["mean_pct"]["cca/"+key][:6], atol=2e-6, rtol=0)
        rec = hard["models"][key]
        assert 0 <= rec["r1"] <= 100 and rec["null_sd"] >= 0 and 0 < rec["p_perm"] <= rec["p_bonf"] <= 1
    for pair, (est, lo, hi) in hard["differences"].items():
        a,b = pair.split("-")
        np.testing.assert_allclose(est, hard["models"][a]["r1"]-hard["models"][b]["r1"], atol=2e-6)
        assert lo <= hi


if __name__ == "__main__":
    main, extra = [json.loads((pen.HERE/f).read_text()) for f in ("result.json", "duration.json")]
    check(main,extra)
    print("validated", len(main["rows"]), "main runs,", len(extra["conditional"]["models"]), "duration models")
    for key, values in main["mean_pct"].items():
        med = np.median([r["seconds"] for r in main["rows"] if r["method"] == key], axis=0)
        print(key, np.round(np.asarray(values).reshape(2,6).mean(1),4), np.round(med,4))
