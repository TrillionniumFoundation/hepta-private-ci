"""Actual CLI gates for the separately reviewed adapter qualification."""
from pathlib import Path
from handle_actual_common import require, check_records
from handle_actual_bindings import size_hash
from handle_actual_contract import ACTUAL_FREEZE_SCHEMA, REVIEW_FREEZE_SCHEMA

PLANNED = {"actual_runs": 1, "message_admissions": 5, "initial_state_admissions": 1,
    "applies": 12, "exports": 10, "named_comparisons": 13, "private_input_JSON_documents": 4,
    "new_qualification_named_cases": 8, "NPZ_reads": 0, "model_forwards": 0,
    "optimizer_calls": 0, "candidate_constructions": 0, "binary_encodes": 0,
    "binary_decodes": 0, "physical_network_experiments": 0}
QUALIFICATION_KEYS = ("ADAPTER_CONTROLS.json", "ADAPTER_QUALIFICATION_OPERATOR.json",
                      "SOURCE_REVIEW_MANIFEST_V1.json", "ROOT_ACTUAL_REVIEW_V1.json")


def validate_freeze(frozen):
    require(type(frozen) is dict and set(frozen) == {"schema", "status", "files",
        "planned", "source_review_sha256", "entrypoint", "qualification"}, "actual freeze fields")
    require(frozen["schema"] == ACTUAL_FREEZE_SCHEMA and
            frozen["status"] == "qualified_root_reviewed_actual_not_started",
            "qualified actual freeze required; source-review manifests cannot run actual")
    require(frozen["planned"] == PLANNED and frozen["entrypoint"] == "run_handle_actual.py",
            "fixed actual execution plan")
    check_records(frozen["files"])
    base = Path(__file__).resolve().parent
    require(all(Path(row["path"]).resolve().is_relative_to(base)
                for row in frozen["files"].values()), "source/evidence files stay in adapter package")
    require(all(k in frozen["files"] for k in QUALIFICATION_KEYS) and
            "INPUT_BINDINGS_V1.json" in frozen["files"], "actual evidence roster")
    require(frozen["qualification"] == {"attempts": 1, "named_cases": 8, "passed": True,
                                       "old_suites_rerun": 0}, "one new adapter qualification")
    require(frozen["files"]["SOURCE_REVIEW_MANIFEST_V1.json"]["sha256"] ==
            frozen["source_review_sha256"], "review snapshot link")


def validate_new_evidence(docs, frozen):
    controls = docs["ADAPTER_CONTROLS.json"]
    receipt = docs["ADAPTER_QUALIFICATION_OPERATOR.json"]
    source = docs["SOURCE_REVIEW_MANIFEST_V1.json"]
    review = docs["ROOT_ACTUAL_REVIEW_V1.json"]
    sha = frozen["source_review_sha256"]
    require(source["schema"] == REVIEW_FREEZE_SCHEMA and
            source["status"] == "prepared_not_executed", "immutable source-review snapshot")
    require(set(frozen["files"]) == set(source["files"]) | set(QUALIFICATION_KEYS),
            "actual adds only the four declared qualification/review records")
    for key, row in source["files"].items():
        require(frozen["files"].get(key) == row, "source review/actual source mismatch: " + key)
    require(controls["schema"] == "hepta.verified-handles.actual-adapter-controls.v1" and
            controls["source_review_sha256"] == sha and
            controls["attempted"] == controls["passed"] == 8 and
            controls["all_nested_children_terminal"] is True, "new eight-case adapter result")
    require(receipt["schema"] == "hepta.verified-handles.actual-adapter-qualification.v1" and
            receipt["status"] == "passed" and receipt["source_review_sha256"] == sha and
            receipt["source_unchanged"] is True and receipt["retries"] == 0,
            "new qualification operator")
    require(receipt["controls"] == size_hash(frozen["files"]["ADAPTER_CONTROLS.json"]),
            "new qualification result identity")
    child = receipt["child"]
    require(child["child_terminal_received"] is True and child["child_exit_code"] == 0 and
            child["terminal_unknown"] is False and child["wall_timed_out"] is False,
            "known new qualification terminal state")
    for key in ("actual_private_JSON_parses", "real_Arena_API_calls", "NPZ_reads",
                "model_forwards", "optimizer_calls", "old_qualification_suites_rerun"):
        require(controls[key] == 0, "synthetic-only adapter qualification")
    require(review["schema"] == "hepta.verified-handles.actual-root-review.v1" and
            review["accepted"] is True and review["source_review_sha256"] == sha and
            review["qualification_result_sha256"] == receipt["controls"]["sha256"],
            "root review binds this source and qualification")

