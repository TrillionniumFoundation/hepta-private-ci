"""Archive reviewed numeric evidence; no training, inference, or source-book access."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import statistics

ROOT = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/useful_memory_actual_rog_v1")
PRIVATE = ROOT/"private_results"
REL = Path("research/ndu_portfolio_continuation_20261229/useful_memory")
DEST = ROOT/"public_review"
EXPECTED_RESULT = "d972b5651e0d903506e00fd7dab2df0f83c9810c6ec35c7aa551c22518e0dbbc"
EXPECTED_RECEIPT = "57d5780693763384f9eac08c92daa690327f4fa0667a8db9416aaa94c4648030"
EXPECTED_FREEZE = "545b2234906ebfb2ba8ebf2c8fa475076a459fdcb10e676642f8e9b71300a531"


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def write_json(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def main():
    assert identity(PRIVATE/"RESULT.json")["sha256"] == EXPECTED_RESULT
    assert identity(ROOT/"RUN_RECEIPT.json")["sha256"] == EXPECTED_RECEIPT
    result = json.loads((PRIVATE/"RESULT.json").read_text())
    receipt = json.loads((ROOT/"RUN_RECEIPT.json").read_text())
    freeze = json.loads((ROOT/"science_repo"/REL/"SOURCE_FREEZE.json").read_text())
    assert identity(ROOT/"science_repo"/REL/"SOURCE_FREEZE.json")["sha256"] == EXPECTED_FREEZE
    assert result["completed"] and receipt["execution_passed"] and not receipt["timed_out"]
    assert result["source_freeze_sha256"] == receipt["source_freeze_sha256"] == EXPECTED_FREEZE
    for name, digest in freeze["scientific_sources"].items():
        assert identity(ROOT/"science_repo"/name)["sha256"] == digest
    for name, expected in receipt["private_result_files"].items():
        assert identity(PRIVATE/name) == expected
    seal = json.loads((PRIVATE/"TRAINING_SEAL.json").read_text())
    assert identity(PRIVATE/"TRAINING_SEAL.json")["sha256"] == result["training_seal_sha256"]
    assert seal["confirmation_read"] is False
    assert seal["training"] == result["training"]
    assert result["all_checkpoints_sealed_before_confirmation"]
    assert len(result["training"]) == len(result["confirmation"]) == 12
    train = {(r["arm"],r["seed"]):r for r in result["training"]}
    assert len(train) == 12
    for seed in (2963,2965,2967):
        rows = [r for r in train.values() if r["seed"] == seed]
        assert len(rows) == 4 and len({r["batch_stream_sha256"] for r in rows}) == 1
    summaries = []
    max_aggregation_error = 0.
    for model in result["confirmation"]:
        trained = train[(model["arm"],model["seed"])]
        assert model["checkpoint_sha256"] == trained["checkpoint_sha256"]
        assert trained["training_steps"] == 100 and trained["target_updates"] == 204800
        assert trained["selected_trained"] and trained["selected_step"] in (25,50,75,100)
        assert len(model["prefix_utility"]) == 4
        row = dict(arm=model["arm"],seed=model["seed"],selected_step=trained["selected_step"],
            nll_nats_per_byte=model["book_metrics"]["nll_nats_per_byte"],lags=[])
        for utility in model["prefix_utility"]:
            cases = utility["cases"]
            assert len(cases) == 128 and [x["case"] for x in cases] == list(range(128))
            metrics = {}
            for key,base in (("wrong_minus_correct","wrong"),("absent_minus_correct","absent")):
                values = [c[base]-c["correct"] for c in cases]
                assert all(c[key] == value for c,value in zip(cases,values))
                mean = math.fsum(values)/128
                error = abs(mean-utility[key+"_mean"])
                max_aggregation_error = max(max_aggregation_error,error)
                assert error < 2e-14
                metrics[key] = dict(mean=mean,median=statistics.median(values),
                    positive=sum(v>0 for v in values),negative=sum(v<0 for v in values),
                    equal=sum(v==0 for v in values),minimum=min(values),maximum=max(values))
            assert metrics["wrong_minus_correct"]["positive"] == utility["positive_cases"]
            assert metrics["wrong_minus_correct"]["negative"] == utility["negative_cases"]
            assert metrics["wrong_minus_correct"]["equal"] == utility["equal_cases"]
            row["lags"].append(dict(lag=utility["lag"],**metrics))
        assert [x["lag"] for x in row["lags"]] == [0,32,128,256]
        summaries.append(row)
    rows_by_key = {(r["arm"],r["seed"]):r for r in summaries}
    for comparison in result["hybrid_comparisons"]:
        seed = comparison["seed"]; hybrid=rows_by_key["hybrid_fast_slow",seed]
        fast=rows_by_key["fast_baseline",seed]
        assert comparison["hybrid_minus_fast_nll"] == hybrid["nll_nats_per_byte"]-fast["nll_nats_per_byte"]
        assert comparison["nll_degradation_at_most_point_01"] == (comparison["hybrid_minus_fast_nll"] <= .01)
        assert comparison["long_lag_mean_benefit_positive"] == all(
            x["wrong_minus_correct"]["mean"]>0 for x in hybrid["lags"] if x["lag"] in (128,256))
    manifest = result["confirmation_manifest"]
    assert len(manifest["selected"]) == 128
    assert len({(x["chapter"],x["offset"]) for x in manifest["selected"]}) == 128
    review = dict(schema="hepta.useful-memory-independent-review.v1",review_passed=True,
        scientific_reruns=0,original_result=identity(PRIVATE/"RESULT.json"),
        original_receipt=identity(ROOT/"RUN_RECEIPT.json"),scientific_source_freeze=EXPECTED_FREEZE,
        original_private_files_verified=len(receipt["private_result_files"]),
        checkpoints_private_and_verified=12,source_files_verified=len(freeze["scientific_sources"]),
        selected_case_count=128,model_lag_cases=12*4*128,
        exact_window_training_matches=result["exact_confirmation_window_matches_in_training_chapters"],
        repeated_prefix_pairs=manifest["repeated_prefix_pairs"],aggregation_max_abs_error=max_aggregation_error,
        all_sealed_before_confirmation=True,all_selected_steps=[t["selected_step"] for t in train.values()],
        science_seconds=result["elapsed_seconds"],child_seconds=receipt["scientific_child_seconds"],
        child_peak_rss_kib=receipt["child_peak_rss_kib"],resources=receipt["resource_enforcement"],
        confirmation_bigram=result["confirmation_bigram"],models=summaries,
        hybrid_comparisons=result["hybrid_comparisons"],
        limitations=["This review verifies recorded identities and recomputes descriptive aggregates; it does not rerun model predictions.",
            "Every original numerical case and failed goal is retained. No confidence interval or population generalization is inferred.",
            "Raw books and checkpoint tensor bytes stay in private storage; only numerical results and identities are copied."])
    DEST.mkdir(exist_ok=False)
    target = DEST/REL; target.mkdir(parents=True)
    files = []
    for name in ("profiles.py","confirm.py","run.py","METHOD_ZH.md","PRE_RUN_PROTOCOL.md","SOURCE_FREEZE.json"):
        source=ROOT/"science_repo"/REL/name; dest=target/name
        shutil.copyfile(source,dest); files.append((str(REL/name),"source",identity(dest)))
    evidence=target/"results_rog_v1"; evidence.mkdir()
    names = [n for n in receipt["private_result_files"] if n.endswith(".json")]
    for name in names:
        shutil.copyfile(PRIVATE/name,evidence/name)
        assert identity(evidence/name) == receipt["private_result_files"][name]
        files.append((str(REL/"results_rog_v1"/name),"actual_numeric",identity(evidence/name)))
    for name in ("RUN_RECEIPT.json","PREPARATION.json","RUNNER_FREEZE.json","RESOURCE_LIMITS.json",
                 "training.stdout.log","training.stderr.log","ACTUAL_RUNNER.py"):
        shutil.copyfile(ROOT/name,evidence/name)
        files.append((str(REL/"results_rog_v1"/name),"execution",identity(evidence/name)))
    write_json(evidence/"INDEPENDENT_REVIEW.json",review)
    files.append((str(REL/"results_rog_v1"/"INDEPENDENT_REVIEW.json"),"review",identity(evidence/"INDEPENDENT_REVIEW.json")))
    write_json(DEST/"EVIDENCE_MANIFEST.json",dict(schema="hepta.useful-memory-public-evidence.v1",
        publication_ready=False,reason="README and parent review pending; explicit files only.",
        source_freeze_sha256=EXPECTED_FREEZE,private_checkpoint_bytes_copied=False,
        files=[dict(path=p,group=g,**ident) for p,g,ident in files]))
    print(json.dumps(dict(public_review=str(DEST),files=len(files),review=identity(evidence/"INDEPENDENT_REVIEW.json"),
        manifest=identity(DEST/"EVIDENCE_MANIFEST.json"),aggregation_error=max_aggregation_error,
        model_lag_cases=review["model_lag_cases"],completed=True)))


if __name__ == "__main__":
    main()
