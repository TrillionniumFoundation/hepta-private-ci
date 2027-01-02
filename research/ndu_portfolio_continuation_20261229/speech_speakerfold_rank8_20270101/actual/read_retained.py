"""Read retained rank8 receipts only; no NumPy/Torch/candidate imports or roots."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path

PINS = {
    "RESULT.json": (87269, "16cb14c779dc1c69e96eecaa6d952d90a01680631f041ed821ecd774c1b74d92"),
    "CV_SELECTION.json": (165534, "9bb306e16a0a4a3e745fb36e2ee99203fbb2165574742fb304a6158d712d3ff3"),
    "SELECTION.json": (15980, "3d19fbd8425b4f6928f2cc0638fd387b1df5f98b2006dd70e669c0571b895197"),
    "EVENTS.jsonl": (290385, "dbb74e92079af325ede638ffd396291b2aa7723aefe950d9988ab23c9f553932"),
}
FREEZE = "e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4"
ATOL, RTOL = 2e-12, 2e-10


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def quote(kind, d):
    if kind == "model":
        n = d["rows"]
        mac = n * {"image": 312832, "speech": 925696}[d["kind"]]
        return dict(model_batches=1, model_rows=n, model_dense_macs=mac, dense_macs=mac)
    if kind == "pca":
        n, dim, rank = d["rows"], d["columns"], d["rank"]
        mac = n*min(n, dim)*dim + dim*rank*rank + n*dim*rank
        return dict(pca_calls=1, pca_dense_macs=mac, dense_macs=mac)
    if kind == "ridge":
        n, dim, k = d["rows"], d["dimension"], d["columns"]
        mac = n*dim*dim + n*dim*k + dim*dim*k
        return dict(ridge_solves=1, ridge_dense_macs=mac, dense_macs=mac)
    if kind == "fold":
        mac = d["hidden"]*d["rank"]*d["outputs"] + d["hidden"]*d["outputs"]
        return dict(fold_calls=1, fold_dense_macs=mac, dense_macs=mac)
    if kind == "head":
        n, h, r, o = (d[k] for k in ("rows", "hidden", "rank", "outputs"))
        mac = n*(h*r + r*o + h*o)
        return dict(head_calls=1, head_rows=n, head_dense_macs=mac, dense_macs=mac)
    if kind == "ndu":
        return dict(ndu_roots=1, ndu_bisections=d["bisections"])
    raise ValueError("unexpected retained operation")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--actual", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    checks = []
    def check(name, passed):
        checks.append(dict(name=name, passed=bool(passed)))
    raw = {n: (args.actual/"results"/n).read_bytes() for n in PINS}
    for n, expected in PINS.items():
        if (len(raw[n]), hashlib.sha256(raw[n]).hexdigest()) != expected:
            raise ValueError("original public receipt identity: "+n)
    r, cv, s = (json.loads(raw[n]) for n in ("RESULT.json", "CV_SELECTION.json", "SELECTION.json"))
    es = [json.loads(line) for line in raw["EVENTS.jsonl"].splitlines()]
    fr = (args.source/"SOURCE_FREEZE.json").read_bytes()
    check("source_freeze_pin", hashlib.sha256(fr).hexdigest() == FREEZE)
    frozen = json.loads(fr)
    source_matches = []
    for pin in frozen["files"]:
        b = (args.source/"science_repo"/pin["path"]).read_bytes()
        source_matches.append(dict(path=pin["path"], **identity(b),
            passed=identity(b) == {k: pin[k] for k in ("bytes", "sha256")}))
    check("all_42_source_bytes", len(source_matches) == 42 and all(x["passed"] for x in source_matches))
    before = (args.actual/"IDENTITY_BEFORE.json").read_bytes()
    after = (args.actual/"IDENTITY_AFTER.json").read_bytes()
    check("retained_before_after_identity_records_exact", before == after)
    check("result_freeze", r["source_freeze_sha256"] == FREEZE and r["source_files"] == 42)
    for name, key in (("CV_SELECTION.json", "cv_selection_identity"), ("SELECTION.json", "selection_identity")):
        check(key, r[key] == identity(raw[name]))
    check("selection_candidates_exact", s["candidates"] == r["candidates"])
    check("selection_cv_identity", s["cv_selection_identity"] == identity(raw["CV_SELECTION.json"]))
    check("training_oof_only", not cv["test_used"] and not cv["validation_used"]
          and s["lambda_selected_on_training_oof_only"] and not s["validation_used_for_lambda_or_rank"])
    chosen = min(cv["candidates"], key=lambda x: (-x["summary"]["common_ndu"]["value"], x["ridge"]))["ridge"]
    check("fixed_oof_ordering", chosen == cv["selected_ridge"] == r["selected_ridge"] == s["selected_ridge"] == 1000)
    covered, allheads = [], []
    for f in cv["folds"]:
        train, held = f["training_rows"], f["held_rows"]
        covered.extend(held)
        check("fold_partition_"+str(f["fold"]), len(train) == 48 and len(held) == 16
              and not set(train)&set(held) and sorted(train+held) == list(range(64)))
        check("fold_subspace_training_rows_"+str(f["fold"]), f["subspace"]["train_rows"] == train)
        check("four_fixed_ridges_"+str(f["fold"]), [x["ridge"] for x in f["fits"]] == [1e-6, 1e-3, 1., 1000.])
        for fit in f["fits"]:
            h = fit["head"]; allheads.append(h)
            check("fit_rows_"+str(f["fold"])+"_"+str(fit["ridge"]),
                  h["train_rows"] == train and h["dimension"] == 9 and h["ridge"] == fit["ridge"])
    check("oof_one_coverage_per_row", sorted(covered) == list(range(64)))
    allheads.append(r["full_fit"]["head"])
    check("full_fit_all_train", allheads[-1]["train_rows"] == list(range(64)))
    check("589_saved_mask_groups", sum(len(x["groups"]) for x in allheads) == 589
          and all(x["mask_groups"] == len(x["groups"]) for x in allheads))
    pending = {}; totals = collections.Counter(backward_calls=0); previous_time = -1
    kinds = collections.Counter(); begin_rows = []
    for i, e in enumerate(es):
        check("event_sequence_"+str(i), e["sequence"] == i and e["elapsed_seconds"] >= previous_time)
        previous_time = e["elapsed_seconds"]; kinds[e["kind"]] += 1
        if e["kind"].endswith(".begin"):
            kind = e["kind"][:-6]; d = e["detail"]; token = d["operation"]
            if pending or token in pending:
                raise ValueError("retained overlapping operation")
            q = quote(kind, d); pending[token] = (kind, q); begin_rows.append(e)
            for k,v in q.items(): totals[k+"_attempted"] += v
        elif e["kind"].endswith(".end"):
            kind = e["kind"][:-4]; token = e["detail"]["operation"]
            oldkind, q = pending.pop(token)
            check("matching_end_"+str(token), oldkind == kind)
            for k,v in q.items(): totals[k+"_completed"] += v
    check("completed_event_tree", not pending and not r["work"]["pending_operations"])
    check("all_work_counters_exact", dict(totals) == r["work"]["counters"])
    check("all_work_below_frozen_caps", all(v <= frozen["caps"][k.rsplit("_", 1)[0]]
          for k,v in totals.items() if k != "backward_calls"))
    check("event_bytes_count", len(es) == r["work"]["events"] == 1435 and len(raw["EVENTS.jsonl"]) == r["work"]["event_bytes"])
    cv_event = next(e for e in es if e["kind"] == "cv_selection.committed")
    selection_event = next(e for e in es if e["kind"] == "selection.committed")
    val_first = min(e["sequence"] for e in begin_rows if e["detail"].get("split") == "validation")
    test_first = min(e["sequence"] for e in begin_rows if e["detail"].get("split") == "test")
    check("lambda_before_validation", cv_event["sequence"] < val_first and cv_event["detail"]["identity"] == identity(raw["CV_SELECTION.json"]))
    check("selection_before_test", selection_event["sequence"] < test_first and selection_event["detail"]["identity"] == identity(raw["SELECTION.json"]))
    check("rank8_test_not_scored", not any(e["kind"] == "head.begin" and e["sequence"] > selection_event["sequence"] for e in es))
    candidate_rows = []
    for c in r["candidates"]:
        item = dict(name=c["name"])
        for split in ("train", "validation"):
            value = c[split]["speech_mean_mse"]
            cap = min(x["speech_mean_mse"] for x in r["baselines"][split].values())
            accepted = value <= cap+ATOL+RTOL*abs(cap)
            check(c["name"]+"_"+split+"_gate", cap == c[split+"_ceiling"] and accepted == c[split+"_retained"])
            check(c["name"]+"_"+split+"_saved_mean", abs(math.fsum(c[split]["per_example_mse"])/64-value) <= 2e-18)
            item[split] = dict(mse=value, ceiling=cap, excess=value-cap,
                tolerance=ATOL+RTOL*abs(cap), retained=accepted, common_ndu=c[split]["common_ndu"]["value"])
        candidate_rows.append(item)
    eligible = [c for c in r["candidates"] if c["train_retained"] and c["validation_retained"]]
    selected = min(eligible, key=lambda c: (-c["validation"]["common_ndu"]["value"], c["name"]))["name"]
    check("final_selected_silence", selected == r["selected"] == s["selected"] == "silence")
    check("actual_gate_accepted_without_rollback", r["actual_candidate_accepted"] and not r["candidate_rejected_and_rolled_back"] and all(r["actual_admission_gates"].values()))
    check("unchanged_frozen_body", [k for k in r["before_parameter_identities"]
          if r["before_parameter_identities"][k] != r["after_parameter_identities"][k]]
          == r["changed_parameter_names"] == ["speech.decoder.2.bias", "speech.decoder.2.weight"])
    check("final_parameter_identity", r["final_in_memory_parameter_identities"] == r["after_parameter_identities"])
    check("actual_silence_parity", all(x == 0 for x in r["selected_actual_torch_parity"].values()))
    check("final_equals_saved_silence", all(r["final"][k] == r["baselines"][k]["silence_summary"] for k in ("train", "validation", "test")))
    check("scope_and_negative_quality", not r["production_adoption_authorized"]
          and not r["speech_development_mse_below_silence"] and not r["pristine_confirmation"])
    result = dict(schema="hepta.rank8-independent-retained-evidence-readback.v1",
        passed=all(c["passed"] for c in checks), checks=len(checks),
        failed_checks=[x for x in checks if not x["passed"]], public_pins={n:identity(b) for n,b in raw.items()},
        source_freeze_sha256=FREEZE, source_identities=source_matches,
        identity_records=identity(before), retained_identity_records_only_not_new_private_input_reads=True,
        event_counts=dict(kinds), counters=dict(totals), selection_sequences=dict(
            cv=cv_event["sequence"], first_validation=val_first, selected=selection_event["sequence"], first_test=test_first),
        candidates=candidate_rows, oof=[dict(ridge=x["ridge"],
            mse=x["summary"]["speech_mean_mse"], common_ndu=x["summary"]["common_ndu"]["value"])
            for x in cv["candidates"]], selected=selected, actual_gate_accepted=True, strict_quality=False,
        new_model_calls=0, new_fit_calls=0, new_pca_calls=0, new_root_solves=0,
        scope="Source identities and retained evidence arithmetic only; no private hidden arrays or model weights loaded; original F64 common-NDU values not upgraded to real interval-optimality.")
    payload=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with args.output.open("xb") as stream: stream.write(payload)
    print(json.dumps(dict(passed=result["passed"],checks=len(checks),
        failed_checks=result["failed_checks"],output=identity(payload),sequences=result["selection_sequences"]),sort_keys=True))


if __name__ == "__main__":
    main()

