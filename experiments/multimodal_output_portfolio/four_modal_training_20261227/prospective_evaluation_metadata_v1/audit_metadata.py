"""Read two pinned metadata files only; no episode selection or payload access."""
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUTS = {
    "exposure": {"path": "/workspace/scratch/29c21622cfa1/ndu_withheld_metadata_audit_v1/EXPOSURE_LEDGER.json", "bytes": 80271, "sha256": "1c342a2855678c80b3e6a7f7cdf672214a608b2b7e15fda8ac4c1615983bfa5e"},
    "selected": {"path": "/workspace/scratch/29c21622cfa1/ndu_withheld_metadata_audit_v1/metadata_originals/SELECTED_METADATA.original.json", "bytes": 8351, "sha256": "7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"},
}
RESERVED = ("P17", "P37")


def write_once(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)


def main():
    checks = []

    def require(name, value):
        checks.append({"name": name, "passed": bool(value)})
        if not value:
            raise ValueError(name)

    parsed = {}
    for name, pin in INPUTS.items():
        raw = Path(pin["path"]).read_bytes()
        require(name + ".bytes", len(raw) == pin["bytes"])
        require(name + ".sha256", hashlib.sha256(raw).hexdigest() == pin["sha256"])
        parsed[name] = json.loads(raw)
    e, s = parsed["exposure"], parsed["selected"]
    rows = e["known_rows"]
    rr = [x for x in rows if x["cohort"] == "range_development16"]
    oo = [x for x in rows if x["cohort"] == "original16"]
    participants = sorted({x["participant_id"] for x in rows})
    require("ledger.complete_for_two_manifests", e["complete_for_the_two_bound_manifests"] is True)
    require("ledger.not_complete_for_all_history", e["complete_for_all_historical_project_or_owner_data_access"] is False)
    require("ledger.32_rows_and_participants", len(rows) == len(participants) == 32)
    require("ledger.two_sixteen_row_cohorts", len(rr) == len(oo) == 16)
    require("ledger.exclusion_exact", participants == e["participant_wide_exclusion"])
    require("original.roles", collections.Counter(x["historical_role"] for x in oo) == {"train": 8, "eval": 8})
    require("range.roles", {x["historical_role"] for x in rr} == {"generation_and_scoring_development"})
    require("range.ordinal_sequence", [x["ordinal"] for x in rr] == list(range(16)))
    require("selected.same_ordered_identities", [(x["episode_id"], x["participant_id"]) for x in rr] == [(x["episode_id"], x["participant_id"]) for x in s["selected"]])
    require("selected.group_identity", all(x["group_id"] == "participant:" + x["participant_id"] for x in s["selected"]))
    for p in RESERVED:
        require(p + ".absent_bound_cohorts", p not in participants)
        require(p + ".absent_selected", all(x["participant_id"] != p for x in s["selected"]))
    require("annotations.previously_read", e["raw_annotation_file_reads_previously_reported"] is True)
    require("annotations.no_never_opened_claim", e["label_file_never_opened_claim"] is False)
    require("pretraining.unknown", e["foundation_pretraining_overlap"] == "UNKNOWN")
    require("history.unknown_not_unexposed", e["unknown_history_is_not_unexposed"] is True)
    require("selection.no_substitution", s["automatic_substitution"] is False)
    require("selection.original_metadata_only", s["new_annotation_or_media_read"] is False)
    findings = {
        "schema": "repo-audit.prospective-evaluation-metadata-findings.v1",
        "source_pins": INPUTS,
        "reserved_participants_named_by_parent": list(RESERVED),
        "known_rows": [{k: x[k] for k in ("cohort", "ordinal", "episode_id", "participant_id", "historical_role")} for x in rows],
        "known_distinct_participant_count": len(participants),
        "participant_wide_exclusion": participants,
        "selected16_order_matches_range_cohort": True,
        "official_validation_rows_already_in_range_development": [x["episode_id"] for x in s["selected"] if x["public_split"] == "validation"],
        "reserved_status": {p: {
            "absent_from_two_bound_cohorts": True,
            "episodes_selected_by_this_review": [],
            "participant_globally_unexposed_to_project_or_owner": "UNKNOWN",
            "particular_future_target_payload_generated_read_or_scored_before": "UNKNOWN",
            "foundation_pretraining_overlap": "UNKNOWN",
            "evaluation_performed": False,
        } for p in RESERVED},
        "annotation_file_reads_previously_reported": True,
        "annotation_file_metadata_only": e["raw_annotation_history"],
        "annotation_interpretation": "File-level annotation exposure is known; a particular future episode's media-derived target exposure/use is not determined by this review.",
        "full_project_or_owner_history_complete": False,
        "allowed_current_claim": "Reserved participants absent from two explicitly bound historical cohorts; comprehensive prior exposure is not established.",
        "allowed_later_claim_if_freeze_contract_passes": "Prospective frozen-policy evaluation outside those two cohorts, retaining annotation-history and pretraining uncertainty.",
        "unsupported_claims": ["globally untouched holdout", "label files never opened", "IID population sample", "absence of pretraining overlap", "population generalization established by two participants"],
        "current_audit_reads": {"metadata_files": 2, "target_payloads": 0, "annotation_csv_bodies": 0, "media": 0, "F32": 0, "weights": 0},
        "current_execution": {"new_selection": 0, "model": 0, "encoder": 0, "native": 0, "codec": 0, "START": 0, "Git_write": 0},
    }
    write_once("SOURCE_PINS.json", {"schema": "repo-audit.metadata-pins.v1", "inputs": INPUTS})
    write_once("METADATA_FINDINGS.json", findings)
    write_once("METADATA_CHECKS.json", {"schema": "repo-audit.metadata-checks.v1", "passed": True, "check_count": len(checks), "checks": checks, "scientific_or_payload_execution": False})
    print(json.dumps({"passed": True, "checks": len(checks), "metadata_files": 2, "known_participants": len(participants), "reserved": list(RESERVED), "new_data_selected": False}))


if __name__ == "__main__":
    main()
