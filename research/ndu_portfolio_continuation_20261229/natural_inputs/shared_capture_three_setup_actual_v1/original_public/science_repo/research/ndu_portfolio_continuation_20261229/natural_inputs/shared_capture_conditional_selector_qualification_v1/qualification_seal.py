"""Prerequisite links and a one-way seal before independent reference or future scoring."""
from pathlib import Path

from .qualification_io import decoded, read, identity, write
from .qualification_inputs import DATA_FREEZE
from shared_capture_conditional_selector_v1.native_runner import BINARY_PIN

QUAL_PIN={"bytes":8991,"sha256":"a7c4aaca0e8fc44dbafc18f82cf1c1b37c2a65c7623f8f8067cd6be05a3645b7"}
RUN_PIN={"bytes":3130,"sha256":"356dd4d210c5ca931f32622476a749a614f66d09ac6e3cfe090a526a58665eba"}
NATIVE_SOURCE_SHA="7a6570cde3578b52daa0c821e11892f19a1e72f9edac1c14e2e70352cd57fc96"

def prerequisites(inputs):
    if (inputs.pin_for("native_evidence/QUALIFICATION.json")!=QUAL_PIN
            or inputs.pin_for("native_evidence/FINAL_SCIENCE_RECEIPT.json")!=RUN_PIN
            or inputs.pin_for("native_evidence/SOURCE_FREEZE.json")["sha256"]!=NATIVE_SOURCE_SHA):
        raise ValueError("original independently qualified native prerequisites")
    q=decoded(inputs.load("native_evidence/QUALIFICATION.json"))
    r=decoded(inputs.load("native_evidence/FINAL_SCIENCE_RECEIPT.json"))
    inputs.load("native_evidence/SOURCE_FREEZE.json")
    if (q.get("passed") is not True or q["binary"]!=BINARY_PIN
            or [q[k] for k in ("valid_cases","malformed_cases","exact_policy_evaluations",
                "decimal_policy_evaluations")]!=[26,22,36,139]
            or r.get("passed") is not True or r["scientific_child_exit_code"]!=0
            or r["binary_before"]!=BINARY_PIN or r["binary_after"]!=BINARY_PIN
            or r["sources_unchanged"] is not True):
        raise ValueError("real original stochastic-native success")
    seal=decoded(inputs.load("original_collection/COLLECTION_SEAL.json"))
    receipt=decoded(inputs.load("original_collection/COLLECTOR_RECEIPT.json"))
    if (seal.get("complete") is not True or seal.get("passed") is not True
            or receipt.get("complete") is not True or receipt.get("passed") is not True
            or seal["source_freeze"]["sha256"]!=DATA_FREEZE
            or receipt["source_freeze"]!=seal["source_freeze"]
            or receipt["completed"]!=seal["completed"] or len(seal["completed"])!=34
            or seal["model_family_generation"]!=inputs.manifest["model_family_generation"]
            or seal["policy_manifest"]!=inputs.pin_for("policy/POLICY_MANIFEST.json")
            or seal["policy_inputs_include_no_future_values"] is not True):
        raise ValueError("actual full-capture collection prerequisite")
    return dict(native_qualification=QUAL_PIN,native_run=RUN_PIN,
        native_source_sha256=NATIVE_SOURCE_SHA,collection=inputs.pin_for("original_collection/COLLECTION_SEAL.json"),
        collection_receipt=inputs.pin_for("original_collection/COLLECTOR_RECEIPT.json"),
        future_targets_or_test_scores_read=False,original_scoring_deep_check_deferred_until_seal=True)

def seal_choices(output,cases,recovery,source_freeze):
    output=Path(output);files={}
    names=("RESULT.json","CASE_GATE.json","UNSUPPORTED.json","EMISSIONS.f32",
        "OWNER_FINAL.json","STAGE_COSTS.json","repeat_paid_plan.json")
    for item in cases:
        where=output/item["directory"]
        for name in names:
            p=where/name
            if p.is_file():files[str(p.relative_to(output))]=identity(read(p,empty=True))
        if (where/"native").is_dir():
            for p in sorted((where/"native").rglob("*")):
                if p.is_file():files[str(p.relative_to(output))]=identity(read(p,empty=True,maximum=8*1024*1024))
    recovery_case=None
    if recovery is not None:
        where=output/"recovery"
        for name in (*names,"COMMITTED_EXIT.json","PAID_VALUE.json","RESUME_INITIAL.json",
                     "RESUME_GATE.json","RECOVERY_COMPARISON.json"):
            p=where/name
            if p.is_file():files[str(p.relative_to(output))]=identity(read(p,empty=True))
        for p in sorted((where/"native").rglob("*")):
            if p.is_file():files[str(p.relative_to(output))]=identity(read(p,empty=True,maximum=8*1024*1024))
        recovery_case=dict(directory="recovery",policy="ndu",complete=True,
                           result=files["recovery/RESULT.json"])
    seal=dict(schema="hepta.conditional-selector-selection-seal.v1",complete=True,
        cases=cases,recovery_case=recovery_case,files=files,source_freeze=source_freeze,
        policy_reselection_after_seal=False,current_future_values_read_before_seal=False,
        independent_roots_evaluated_before_seal=0)
    pin=write(output/"SELECTION_SEAL.json",seal)
    return seal,pin

def verify_seal_files(output,seal):
    for name,pin in seal["files"].items():
        read(Path(output)/name,pin,maximum=8*1024*1024,empty=True)
    return dict(seal["files"])
