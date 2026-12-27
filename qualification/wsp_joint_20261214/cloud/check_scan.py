"""Check the two available SCAN C-only shards against the published run plan."""
import json
from pathlib import Path

SHAS = (
    "1eab1651d73eca62c02b642e9df3c24a006bc0e66d4a8036374436ec0d1c3d5b",
    "97619a47d7362030c69edcc1083bac2bd5d18090636cbc98fa0e9f5c5a7ea1e9"
)


def check():
    rows = json.loads(Path(__file__).with_name("scan_receipts.json").read_bytes())
    candidates = []
    base = None
    for i, digest in enumerate(SHAS):
        job, = [r for r in rows if r['source_sha256'] == digest and r['state'] == 'COLLECTED']
        x = job['study']
        assert x["complete"] and x["original_unchanged"] and not x["full_study_complete"]
        assert x["shard"]["index"] == i and x["shard"]["count"] == 8
        assert x["shard"]["dataset"] == "experience65" and x["shard"]["scope"] == "full"
        assert not x["shard"]["F_predictions_evaluated"]
        assert x["microbatch_gradient"]["max_abs_difference"] <= x["microbatch_gradient"]["bound"]
        assert x["parameter_artifact"]["sha256"] == job["params_sha256"]
        assert x["inputs"]["base_sha256"] == "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
        assert x["program_output"]["child_sha256"] == "6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0"
        current = x["baseline_validation"]
        if base is None:
            base = current
        assert base == current
        candidates.extend(x["candidates"])
    assert len(candidates) == 16
    assert {(c['lr'], c['steps']) for c in candidates} == {
        (lr, step) for lr in (.0001, .001, .01, .1) for step in (10, 30, 100, 300)}
    partial, = [j for j in rows if j["source_sha256"].startswith("e05060d93500")
                and j["provider"] == "colab"]
    assert partial["compute_succeeded"] is False
    earlier = partial["study"]["candidates"]
    assert len(earlier) == 13
    fresh = {c["key"]: c for c in candidates}
    for c in earlier:
        for key in ("params_sha256", "changed", "validation"):
            assert c[key] == fresh[c["key"]][key]
    assert all(c["validation"]["new"]["em_child"] == 0 for c in candidates)
    old = base['old']['em_base']
    eligible = [c for c in candidates if c['validation']['old']['em_child'] >= old - .005]
    original = {"validation": base, "lr": 0, "steps": 0, "key": "original"}
    opt = max(eligible + [original], key=lambda c: (
        c["validation"]["new"]["em_child"], c["validation"]["old"]["em_child"], -c["steps"], -c["lr"]))
    report = dict(replication_matches=len(earlier), shards_checked=len(SHAS), validations=len(candidates), eligible=len(eligible),
                  baseline_old=old, baseline_new=base["new"]["em_base"], best_covered_key=opt["key"],
                  covered_new=opt["validation"]["new"]["em_child"],
                  covered_old=opt["validation"]["old"]["em_child"],
                  final_test_evaluated=False)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    check()
