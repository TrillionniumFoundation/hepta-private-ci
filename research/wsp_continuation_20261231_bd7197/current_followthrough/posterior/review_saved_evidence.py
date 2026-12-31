"""Read-only consistency audit of retrieved receipts and saved summary.

This does not import repository models, regenerate data, execute a bank/filter,
run the original verifier, solve an LP, or change a field. A successful audit
does not reverse the original scientific rejection.
"""
import ast
import base64
import hashlib
import io
import json
import math
import struct
import zipfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
E = ROOT / "evidence"
SOURCE = "93a45fc0561cd4c958dfc37cf56e2a69123aa64d"
FIELDS = "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
CANDIDATE_SHA = {
    "hcsn_posterior_probe": "d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd",
    "ewma_posterior_probe": "0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7",
}
FAMILIES = ("static_iid", "markov_iid", "forced_iid", "static_long_shift",
            "markov_high_hazard", "double_switch")


def read(name):
    return json.loads((E / name).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def fraction(x):
    return Fraction(str(x))


def save_new(path, raw):
    if path.exists():
        assert path.read_bytes() == raw, "Refuse to replace a different artifact"
    else:
        with path.open("xb") as f:
            f.write(raw)


def audit():
    summary = read("SUMMARY.json")
    identity = read("EXECUTION_IDENTITY.json")
    checker = read("INDEPENDENT_CHECK.json")
    status = read("RUNTIME_STATUS.json")
    stdout = read("RUNTIME_STDOUT.json")["stdout_record"]
    posthoc = read("POSTHOC_RECORDS.json")
    retrieval = read("FIELDS_RETRIEVAL.json")
    raw = base64.b64decode(retrieval["content"], validate=False)
    assert len(raw) == 2606 and digest(raw) == FIELDS
    assert retrieval["encoding"] == "base64"
    expected_names = {r+s for r in ("hcsn", "ewma")
                      for s in ("_prior", "_posterior_probe")}
    field_report = {}
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert set(archive.namelist()) == {n+".npy" for n in expected_names}
        for name in sorted(expected_names):
            data = archive.read(name+".npy")
            assert data[:8] == b"\x93NUMPY\x01\x00"
            header_length = struct.unpack("<H", data[8:10])[0]
            header = ast.literal_eval(data[10:10+header_length].decode("latin1"))
            assert header == {"descr": "<f4", "fortran_order": False, "shape": (2,48)}
            values_raw = data[10+header_length:]
            assert len(values_raw) == 384
            values = struct.unpack("<96f", values_raw)
            assert all(math.isfinite(x) for x in values)
            assert all(values[j] == -values[48+j] for j in range(48))
            if name in CANDIDATE_SHA:
                assert digest(values_raw) == CANDIDATE_SHA[name]
            arrays[name] = values
            field_report[name] = {
                "shape": [2,48], "dtype": "<f4", "payload_bytes": len(values_raw),
                "payload_sha256": digest(values_raw), "finite": True, "centered": True}
    for r in ("hcsn", "ewma"):
        parent = arrays[r+"_prior"]
        assert all(v == 0 for v in parent[24:48]+parent[72:96])
        a = arrays[r+"_posterior_probe"]
        delta = [Fraction(a[48+j])-Fraction(a[j]) for j in range(48)]
        assert all(delta[24+2*j] == -delta[25+2*j] for j in range(12))
        actual = {str(j): float(delta[24+2*j]) for j in range(12) if delta[24+2*j]}
        assert actual == posthoc["stored_coefficients"][r]["posterior_plus_coefficients"]
        field_report[r+"_posterior_probe"]["q_pair_antisymmetry"] = True
        field_report[r+"_posterior_probe"]["nonzero_q_pair_score_coefficients"] = actual
    save_new(E/"POSTERIOR_FIELDS_V1.npz", raw)

    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["output_complete"] and status["output_durable"]
    assert status["terminal_publication_confirmed"]
    assert not status["automatic_retry"] and not status["timed_out"]
    assert status["log_bytes"]["stdout"] == {"seen":4256, "stored":4256}
    assert stdout["status"] == "completed" and stdout["scientific_submit_attempts"] == 1
    assert stdout["scientific_archive"]["sha256"] == summary["raw_archive"]["sha256"]
    assert stdout["scientific_archive"]["bytes"] == summary["raw_archive"]["bytes"]
    for x in (identity, checker, summary["main"], stdout):
        assert x["source_commit"] == SOURCE
    assert identity["field_archive_sha256"] == checker["field_archive_sha256"] == FIELDS
    assert identity["main_exit_code"] == identity["cold_exit_code"] == identity["checker_exit_code"] == 0
    assert identity["scientific_resubmissions"] == 0
    assert checker["science_execution_id"] == summary["main"]["execution_id"] == identity["science_execution_id"]
    for name in ("PROTOCOL_ZH.md", "contract.py"):
        p = "tools/hcsn/posterior_validation_20261230_r4/"+name
        assert digest((E/name).read_bytes()) == identity["source_sha256"][p] == stdout["frozen_file_sha256"][p]
    assert identity["combined_scientific_seconds"] <= identity["budgets"]["combined_scientific_seconds"]
    assert summary["main"]["completed_episodes"] == summary["main"]["inputs_generated"] == 1536
    assert summary["main"]["seed_pairs_started"] == 768
    assert summary["main"]["lp_calls"] == summary["main"]["optimizer_calls"] == summary["main"]["calibration_calls"] == 0
    assert summary["main"]["field_selection"] is False
    assert summary["main"]["source_unchanged"] and summary["main"]["field_unchanged"]
    assert checker["mechanical_checks_pass"] and checker["q_reference_tolerance_pass"]
    assert checker["maximum_q_error_upper"] <= 1e-12
    assert all(v == 0 for v in checker["ideal_q_decision_ambiguous"].values())
    assert checker["exact_bank_vs_float_decision_changes"] == 0
    assert checker["total_core_calls_verified"] == (
        summary["main"]["ledger"]["core_calls_completed"] +
        summary["cold_ledger"]["core_calls_completed"]) == 252034
    assert checker["total_float_bank_updates_verified"] == 122944
    assert checker["total_float_hypothesis_updates_verified"] == 1475328

    table = []
    decisions = {}
    for representation in ("hcsn", "ewma"):
        passed = []
        deltas = []
        for family in FAMILIES:
            q = summary["quality"][family]
            c = q["primary_comparisons"][representation]
            assert sum(c[k] for k in ("repairs","regressions","both_correct","both_wrong")) == 256
            candidate = Fraction(c["repairs"]+c["both_correct"],256)
            parent = Fraction(c["regressions"]+c["both_correct"],256)
            delta = Fraction(c["repairs"]-c["regressions"],256)
            assert fraction(q["accuracies"][representation+"_posterior"]) == candidate
            assert fraction(q["accuracies"][representation+"_parent"]) == parent
            assert fraction(c["mean_accuracy_change"]) == delta
            threshold = Fraction(5,100) if family.startswith("static") else Fraction(-2,100)
            passes = delta >= threshold
            assert summary["main"]["task_admission"][representation]["gates"][family] == passes
            passed.append(passes)
            deltas.append(delta)
            table.append(dict(representation=representation, family=family,
                parent_accuracy=str(parent), candidate_accuracy=str(candidate),
                change=str(delta), change_pp=float(100*delta),
                repairs=c["repairs"], regressions=c["regressions"],
                threshold=str(threshold), finite_family_pass=passes))
        overall = all(passed)
        assert not overall
        assert summary["main"]["task_admission"][representation]["finite_panel_budget_pass"] == overall
        assert checker["field_qualification"][representation] == {
            "finite_panel_budget_pass": False,
            "ideal_q_decision_stability_pass": True,
            "combined_finite_panel_and_numeric_pass": False}
        assert summary["main"]["task_admission"][representation]["deployment_adopted"] is False
        decisions[representation] = dict(
            finite_panel_pass=overall, ideal_q_decision_stable=True,
            original_combined_admission=False,
            failing_families=[f for f,p in zip(FAMILIES,passed) if not p],
            equal_family_change=str(sum(deltas)/len(deltas)))
    assert posthoc["posthoc"] and posthoc["status"] == "completed"
    assert posthoc["source_validation_commit"] == SOURCE
    for k in ("new_seeds","model_forward_calls","filter_calls","optimizer_calls",
              "lp_calls","candidate_changes","threshold_changes"):
        assert posthoc[k] == 0
    return dict(
        schema="hepta.posterior-followthrough.read-only-audit.v1",
        read_only_audit_pass=True,
        scope="Identity and exact saved-summary arithmetic only; not a revalidation of raw trajectories.",
        main_head="ec32807cbe5e5410f1e1dade0e5117c2612612c4",
        source_commit=SOURCE, authoritative_job_id=status["job_id"],
        source_protocol_and_contract_sha256_match=True,
        frozen_npz_sha256=FIELDS, frozen_field_payloads=field_report,
        original_runtime_terminal="succeeded", original_scientific_qualification=decisions,
        primary_gate_table=table,
        independent_units_per_family=128, recorded_episodes_per_family=256,
        original_numeric_check=dict(
            q_error_upper=checker["maximum_q_error_upper"],
            readout_error_upper=checker["maximum_readout_error_upper"]),
        pointwise_hoeffding_halfwidth_pp=100*math.sqrt(2*math.log(40)/128),
        simultaneous_12_hoeffding_halfwidth_pp=100*math.sqrt(2*math.log(480)/128),
        this_review_new_model_calls=0, this_review_new_generator_calls=0,
        this_review_new_filter_calls=0, this_review_new_lp_calls=0,
        this_review_new_bp_calls=0, this_review_full_scientific_zip_downloaded=False,
        this_review_full_raw_1536_records_revalidated=False,
        production_adoption=False,
        action="Do not repeat the completed panel or adopt either rejected field.")


if __name__ == "__main__":
    result = audit()
    raw = (json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    save_new(ROOT/"READ_ONLY_AUDIT.json",raw)
    print(json.dumps({
        "read_only_audit_pass":result["read_only_audit_pass"],
        "original_task_admission":{r:v["original_combined_admission"]
            for r,v in result["original_scientific_qualification"].items()},
        "new_scientific_calls":0,
        "output":str(ROOT/"READ_ONLY_AUDIT.json"),
        "sha256":digest(raw)},ensure_ascii=False))
