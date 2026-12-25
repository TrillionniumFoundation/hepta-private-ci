"""Compare SCAN subsets and gradient arms only on their shared validation rows."""
from pathlib import Path
import json
import itertools
import math

BASE = Path(__file__).resolve().parent
SOURCES = {
    "0": "1eab1651d73eca62c02b642e9df3c24a006bc0e66d4a8036374436ec0d1c3d5b",
    "1": "97619a47d7362030c69edcc1083bac2bd5d18090636cbc98fa0e9f5c5a7ea1e9",
    "2": "3ddd84e955572f133245fa675633dcff55c5db708dc52c9e1b1a722629b72031",
    "3": "472db2c896676c4f741106ec4ba155dba61ff12d7d546d3e4f00383537b78735",
    "4": "05fd682c6e36ca3c18516ae88fe940e2b41384854300633cc36080fb007bbe29",
    "5": "d3975eead7e64f0b08d6a2b673321e9ec84c44af1f3ee8ee55eb93f581cc3f33",
    "6": "d174d20fbf22b3d938c403669cdf3ba6c0ba5bdbd61d88f00199850fc5edba5b",
    "7": "f9b56c509145e395a6368f57ffbabc0d1f7530172673197892cfb6f065384423"
}


def read(name):
    return json.loads((BASE / name).read_bytes())


def gains(cube, side):
    rows = cube["arms"]
    # Mobius coefficients of the Boolean-lattice interpolation in command counts.
    effect, shapley = {}, [0., 0., 0.]
    for bits in rows:
        value = rows[bits]["metrics"][side]
        n = value["n"]
        effect[bits] = round(n * value["em_child"])
    for i in range(3):
        for bits in rows:
            if bits[i] == "1":
                effect[bits] -= effect[bits[:i] + "0" + bits[i+1:]]
    for bits, gain in effect.items():
        for i, b in enumerate(bits):
            if b == "1":
                shapley[i] += gain / bits.count("1")
    assert sum(effect.values()) == round(n * rows["111"]["metrics"][side]["em_child"])
    assert math.isclose(sum(shapley), sum(effect.values()) - effect["000"], abs_tol=1e-9)
    return {"mobius_counts": effect, "shapley_counts": shapley}


def main():
    cube = read("scan_validation_cube.json")
    runs = read("scan_receipts.json") + read("scan_additional_receipts.json")
    checked = {}
    for job in runs:
        if job.get("state") != "COLLECTED" or not job.get("compute_succeeded"):
            continue
        rec = job.get("study", {})
        if not rec.get("shard"):
            continue
        i = rec["shard"]["index"]
        assert i not in checked and job["source_sha256"] == SOURCES[str(i)]
        assert rec["complete"] and not rec["full_study_complete"] and rec["original_unchanged"]
        assert rec["shard"]["phase"] == "C-only" and not rec["shard"]["F_predictions_evaluated"]
        assert rec["parameter_artifact"]["sha256"] == job["params_sha256"]
        assert rec["inputs"]["base_sha256"] == cube["base_sha256"]
        assert rec["program_output"]["child_sha256"] == cube["child_sha256"]
        assert rec["baseline_prediction_sha256"] == cube["arms"]["000"]["validation_prediction_sha256"]
        assert rec["microbatch_gradient"]["max_abs_difference"] <= rec["microbatch_gradient"]["bound"]
        candidates = rec["candidates"]
        rates = ((.0001, .001), (.01, .1))[i%2]
        assert len(candidates) == 8
        assert {(c['lr'], c['steps']) for c in candidates} == set(itertools.product(rates, (10, 30, 100, 300)))
        for c in candidates:
            if i%4 > 1:
                assert c["changed"] <= 257
            for side in ("new", "old"):
                m = c["validation"][side]
                ref = cube["arms"]["000"]["metrics"][side]
                assert m["em_base"] == ref["em_base"] and m["n"] == ref["n"]
        checked[i] = candidates
    assert set(cube["arms"]) == {f"{i:03b}" for i in range(8)}
    for bits, arm in cube["arms"].items():
        assert arm["changed"] == sum(n for n,b in zip([128,128,1],bits) if b=="1")
    old = cube["arms"]["000"]["metrics"]["old"]["em_base"]
    groups = {}
    for i in range(0, 8, 2):
        ids = [k for k in (i, i+1) if k in checked]
        if not ids:
            continue
        candidates = sum((checked[k] for k in ids), [])
        valid = [c for c in candidates if c["validation"]["old"]["em_child"] >= old-.005]
        original = dict(key="original", validation=cube["arms"]["000"]["metrics"], steps=0, lr=0.)
        opt = max(valid+[original], key=lambda c: (c["validation"]["new"]["em_child"],
                  c["validation"]["old"]["em_child"], -c["steps"], -c["lr"]))
        name = candidates[0]["dataset"] + "/" + candidates[0]["scope"]
        groups[name] = dict(shards=ids, n=len(candidates), retained=len(valid), covered_choice=opt["key"],
                            best_new_unconstrained=max(x["validation"]["new"]["fixed"] for x in candidates),
                            old_em=opt["validation"]["old"]["em_child"],
                            new_em=opt["validation"]["new"]["em_child"])
    report = dict(shards=sorted(checked), final_test_evaluated=False, validation_only=groups,
                  decomposition={k: gains(cube,k) for k in ("new","old")})
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
