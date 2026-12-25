"""Stdlib admission of the preserved failed attempt; no scientific replay."""
import json
import math
from pathlib import Path
from feasible_identity import admit_source,identity

def read(root,name):
    return json.loads((Path(root)/name).read_bytes())

def compare_members(previous,current,original_root,current_root,evidence):
    if set(current)!=set(previous)|set(evidence["added_members"]):
        raise ValueError("The exact continuation source file set differs")
    changed={name for name in previous if previous[name]!=current[name]}
    if changed!=set(evidence["modified_members"]):
        raise ValueError("A reused scientific or protocol member changed")
    original=(Path(original_root)/"feasible_training.py").read_text()
    before='store.journal("after_trial",iteration=iteration,**event)'
    after='store.journal("after_trial",iteration=iteration,trial_event=event)'
    if original.count(before)!=1 or (Path(current_root)/"feasible_training.py").read_text()!=original.replace(before,after):
        raise ValueError("The optimizer repair exceeds the single journal consumer")
    return sorted(set(previous)-changed)

def summaries(phase,evidence):
    atomic=read(phase,"INDEPENDENT_LAW_RESULT.json")
    derivatives=read(phase,"EXTERNAL_VJP_QUALIFICATION.json")
    gates=read(phase,"TWO_PHASE_GATE_CASES.json")
    if (atomic["status"]!="passed" or atomic["physical_atoms"]!=1260
            or atomic["absolute_ce_error"]>4e-13 or atomic["maximum_path_mass_error"]>3e-14):
        raise ValueError("The retained atom qualification did not complete")
    if (derivatives["status"]!="passed" or derivatives["comparisons"]!=30
            or derivatives["omitted_controls"]!=6 or derivatives["omitted_comparisons"]!=12
            or derivatives["baseline_input_comparisons"]!=4
            or derivatives["finite_difference_forward_calls"]!=84
            or len(derivatives["rows"])!=30 or len(derivatives["controls"])!=6
            or len(derivatives["baseline_input_rows"])!=4):
        raise ValueError("The retained derivative matrix is incomplete")
    if any(not math.isfinite(row["scaled_error"]) or row["scaled_error"]>2e-7
           for row in derivatives["rows"]):
        raise ValueError("A retained derivative comparison failed")
    for control in derivatives["controls"]:
        if control["gradient_difference_norm"]<=1e-12 or len(control["checks"])!=2:
            raise ValueError("A retained omission is not a successful negative control")
        for row in control["checks"]:
            if row["omitted_error"]<=max(1e-12,20*row["complete_error"]):
                raise ValueError("A retained omission did not expose its missing chain")
    if any(max(row["baseline_error"],row["constraint_error"])>2e-7
           for row in derivatives["baseline_input_rows"]):
        raise ValueError("A retained baseline or constraint input comparison failed")
    if (gates["status"]!="passed" or gates["gate_cases"]!=3
            or gates["pre_evaluation_failures"]!=4 or gates["physical_model_calls"]!=0
            or len(gates["rows"])!=3 or len(gates["failures"])!=4
            or any(row["status"]!="expected_refusal" for row in gates["failures"])):
        raise ValueError("The retained pure search slice is incomplete")
    records=[json.loads(line) for line in (Path(phase)/"journal.jsonl").read_text().splitlines()]
    spans=[r["wall_seconds"] for r in records if r["phase"]=="after_shared_forward_two_reverses"]
    if len(spans)!=1 or not all(math.isfinite(v) and v>0 for v in (derivatives["f_max"],spans[0])):
        raise ValueError("The original complete measured spans are missing")
    prefix=Path(phase)/"fixture_continuous"
    metrics=[read(prefix/name,"metrics.json") for name in
             ("anchor_full_tree","iteration01_restoration_gradient","iteration01_restoration_trial00")]
    if sorted(row["assessment_id"] for row in metrics)!=[0,1,2]:
        raise ValueError("The original paid pure fixture prefix differs")
    decision=read(prefix/"iteration01_restoration_trial00","decision.json")
    if decision["status"]!="accepted" or decision["phase"]!="restoration":
        raise ValueError("The preserved trial decision changed")
    if (prefix/"SEGMENT_SEAL.json").exists() or (Path(phase)/"QUALIFICATION.json").exists():
        raise ValueError("The failed first attempt cannot be relabeled complete")
    return {"atomic":atomic,"derivatives":derivatives,"search":gates,
            "original_f_max":derivatives["f_max"],"original_g_max":spans[0],
            "original_pure_prefix":evidence["original_pure_prefix"]}

def admit(first_phase,first_source,current_source,current_expected,old):
    current_source=Path(current_source).resolve()
    evidence=read(current_source,"QUALIFICATION_REUSE_BINDING.json")
    current=admit_source(current_source,current_expected)
    previous=admit_source(first_source,evidence["original_source_manifest_sha256"])
    rows=old.verify_phase(first_phase,evidence["original_phase_manifest_sha256"])
    for name,row in evidence["required_result_members"].items():
        if rows.get(name)!=row:
            raise ValueError("A required original result identity differs: "+name)
    unchanged=compare_members(previous,current,first_source,current_source,evidence)
    receipt=read(first_phase,"PHASE_RECEIPT.json")
    if (receipt["status"]!="failed" or receipt["mode"]!="qualification"
            or receipt["error"]!=evidence["original_error"]
            or receipt["binding"]!=evidence["original_binding"]
            or receipt["binding"]["environment"]!=old.check_environment()):
        raise ValueError("The preserved first failure, binding or environment differs")
    result=summaries(first_phase,evidence)
    return {"schema":"hepta.external-feasibility.qualification-reuse.v1","status":"admitted",
        "original_status_remains":"failed","original_source_commit":evidence["original_source_commit"],
        "original_source_manifest_sha256":evidence["original_source_manifest_sha256"],
        "original_phase_manifest_sha256":evidence["original_phase_manifest_sha256"],
        "original_binding":receipt["binding"],"all_original_result_files_checked":len(rows),
        "unchanged_members":unchanged,"modified_members":evidence["modified_members"],
        "reused_slices":evidence["reused_slices"],"original_pure_prefix":result["original_pure_prefix"],
        "original_f_max":result["original_f_max"],"original_g_max":result["original_g_max"],
        "original_archives":evidence["original_archives"],
        "science_or_fixture_calls_in_admission":0}

