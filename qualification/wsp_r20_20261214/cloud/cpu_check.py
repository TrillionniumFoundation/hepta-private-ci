"""Check separate Linux CPU C shards against the same-grid Colab results."""
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
from inspect_arms import read, inspect

HERE = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Do not run with assertions disabled")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(path):
    r = json.loads(path.read_bytes())
    assert r["schema"] == "hepta.wsp.scan-cpu-independent.v1"
    assert r["official_cloud_receipt"] is False and r["device"]["device"] == "cpu"
    assert r["threads"] == 2 and r["environment"]["gpu_visible"] is False
    assert r["script_sha256"] == sha(HERE / "cpu_shard.py")
    assert r["source_commit"] == "297c24db4b63c09a78d3552ac5f90865eaf95c9a"
    assert r["complete"] and r["original_unchanged"] and not r["full_study_complete"]
    assert r["stage"] == "complete_C_only_shard"
    assert r["parity"]["parity_max_abs_logit_diff"] <= r["parity"]["parity_bound"]
    assert r["microbatch_gradient"]["max_abs_difference"] <= r["microbatch_gradient"]["bound"]
    ref = read("scan_validation_cube.json")
    assert r["inputs"]["base_sha256"] == ref["base_sha256"]
    assert r["program_output"]["child_sha256"] == ref["child_sha256"]
    assert r["baseline_prediction_sha256"] == ref["arms"]["000"]["validation_prediction_sha256"]
    s = r["shard"]
    assert s["phase"] == "C-only" and not s["F_predictions_evaluated"]
    i = s["index"]
    protocol = r["protocol"]
    assert protocol["data_seed"] == 20261214 and protocol["microbatch"] == 128
    assert protocol["grammar_examples"] == 1024
    assert protocol["grammar_heldout_overlap"] == protocol["experience_heldout_overlap"] == 0
    assert protocol["experience_sha256"] == "9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255"
    assert protocol["commands_sha256"] == "7535031780ca556b4596db563bac9022ffd5d8e35ea9171af06634c543888bc4"
    assert s["scope"] == ("full", "program_mask_257")[(i // 2) % 2]
    assert s["dataset"] == ("experience65", "rules1024_plus_experience65")[i // 4]
    cells = r["candidates"]
    rates = ((.0001,.001),(.01,.1))[i%2]
    assert len(cells) == 8 and {(c["lr"],c["steps"]) for c in cells} == set(product(rates,(10,30,100,300)))
    valid = []
    primary = []
    for c in cells:
        assert c["scope"] == s["scope"] and c["dataset"] == s["dataset"]
        assert c["training_rows_seen"] == c["steps"]*(65 if i < 4 else 1089)
        if s["scope"] == "program_mask_257":
            assert c["changed"] <= 257
        for side,n,old in (("new",2569,0),("old",1000,997)):
            m = c["validation"][side]
            assert m["n"] == n and int(round(n*m["em_base"])) == old
            assert int(round(n*m["em_child"])) == old + m["fixed"] - m["broken"]
        new, old = counts(c)
        if old >= 992:
            valid.append((new,old,-c["steps"],-c["lr"],c["key"]))
        if c["lr"] == .001 and c["steps"] == 300:
            primary.append(c["key"])
    assert r["local_C_selected"] == max(valid + [(0,997,0,0,"original")])[-1]
    assert r["fixed_primary"] == primary
    packed = r["parameter_artifact"]["models"]
    assert set(packed) == (set(primary) | {r["local_C_selected"]}) - {"original"}
    for c in cells:
        if c["key"] in packed:
            assert c["params_sha256"] == packed[c["key"]]["params_sha256"]
    return r


def counts(c):
    v = c["validation"]
    return v["new"]["fixed"],round(v["old"]["em_child"] * 1000)


def summary(paths):
    _,rc = inspect(sorted(HERE.glob("colab_*.json")))
    official = {r["study"]["shard"]["index"]:r["study"] for r in rc.items}
    out = {}
    for path in paths:
        r = check(path)
        i = r["shard"]["index"]
        assert i not in out
        gpu = official.get(i,{})
        paired = {c["key"]:c for c in gpu.get("candidates",[])}
        rows = []
        for c in r["candidates"]:
            row = dict(key=c["key"],cpu=counts(c))
            if paired:
                h = paired[c["key"]]
                row.update(cuda=counts(h),same_params=(c["params_sha256"]==h["params_sha256"]),
                           same_predictions={s:c["validation_prediction_sha256"][s]==h["validation_prediction_sha256"][s]
                                             for s in ("new","old")})
            rows.append(row)
        out[i] = dict(cpu_choice=r["local_C_selected"],cuda_choice=gpu.get("local_C_selected"),
                      cpu_seconds=r["wall_seconds"],cells=rows)
    return dict(F_evaluated=False,official_cloud_receipt=False,cpu_shards=out)


if __name__ == "__main__":
    print(json.dumps(summary(list(map(Path,sys.argv[1:]))),indent=2))
