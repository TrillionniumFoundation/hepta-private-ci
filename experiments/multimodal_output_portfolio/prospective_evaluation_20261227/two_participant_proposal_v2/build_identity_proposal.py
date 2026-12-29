"""Fixed identity-only V2 proposal. No source URL, private target or payload is opened."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
RESIDUAL = WORK / "ndu_withheld_metadata_audit_v1/RESIDUAL_INVENTORY_AND_GATES.json"
RESIDUAL_PIN = (5524, "078428629df3bd682072c4a35a44962629f7381085d433740afaa40cec306700")
OBSERVED = WORK / "ndu_text_block_owner_v2_runner/source/bindings/OBSERVED_MANIFEST.original.json"
OBSERVED_PIN = (10782, "3032ea5e97263948215fd9639447903c9538ca925a52c92e1e348e926698a3e8")


def pin(path, expected):
    raw = path.read_bytes()
    actual = len(raw), hashlib.sha256(raw).hexdigest()
    if actual != expected:
        raise ValueError("Changed actual metadata")
    return json.loads(raw)


def validate_identity_scope(proposal):
    """A metadata check, never an execution or scientific-read authorization."""
    if proposal["schema"] != "ndu.text-block.prospective-identity-proposal.v2":
        raise ValueError("Separate V2 identity")
    train, test = proposal["train"], proposal["test_proposed"]
    if len(train) != 2 or len(test) != 2:
        raise ValueError("Fixed N2 train/N2 test identity counts")
    groups = [r["participant_id"] for r in train + test]
    if groups != ["P25", "P30", "P17", "P37"] or len(set(groups)) != 4:
        raise ValueError("Two old training and two distinct proposed test participants")
    if proposal["entire_participant_embargo"] != {
        "P17": ["P17_01", "P17_02", "P17_03", "P17_04"],
        "P37": ["P37_101", "P37_102", "P37_103"],
    }:
        raise ValueError("Every current video of the two test participants stays excluded from training")
    if proposal["never_label_read_claim"] is not False or proposal["foundation_pretraining_overlap"] != "UNKNOWN":
        raise ValueError("Do not turn missing historical knowledge into non-exposure")
    if proposal["science_authorized"] is not False or proposal["authority"] != "DENY_ALL":
        raise ValueError("Metadata proposals cannot authorize new science")
    return {"identity_counts_and_group_separation_checked": True,
            "history_or_payload_admission_proved": False, "science_calls": 0}


def main():
    remaining = pin(RESIDUAL, RESIDUAL_PIN)["rows"]
    observed = pin(OBSERVED, OBSERVED_PIN)["rows"]
    by_group = {g: sorted((r for r in remaining if r["participant_id"] == g), key=lambda r: r["episode_id"])
                for g in ("P17", "P37")}
    train = [{"episode_id": observed[i]["episode_id"], "participant_id": observed[i]["group_id"].removeprefix("participant:"),
              "original_ordinal": i, "exposure": "KNOWN_DEVELOPMENT_TRAINING",
              "observed_payload_descriptors": observed[i]["inputs"],
              "private_target_commitment": observed[i]["private_target_commitment"]}
             for i in (0, 1)]
    proposal = {
        "schema": "ndu.text-block.prospective-identity-proposal.v2", "authority": "DENY_ALL",
        "science_authorized": False, "replaces_v1_success": False,
        "v1_status": "FOUR_NEW_GROUPS_UNSATISFIABLE_IN_BOUND_INVENTORY",
        "train": train, "test_proposed": [by_group[g][0] for g in ("P17", "P37")],
        "selection_rule": "lexicographic first video ID within each fixed participant, using public metadata only",
        "entire_participant_embargo": {g: [r["episode_id"] for r in rows] for g, rows in by_group.items()},
        "all_seven_test_candidate_identities": remaining,
        "inventory_source": {"path": str(RESIDUAL), "bytes": RESIDUAL_PIN[0], "sha256": RESIDUAL_PIN[1]},
        "base_owner": "f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66",
        "new_T_initialization": "explicit exact zero, never reinitialize old23 blocks",
        "whole_train_validation_annotation_csv_previously_acquired": True,
        "never_label_read_claim": False,
        "complete_owner_fit_selection_score_history_exclusion": "NOT_ESTABLISHED",
        "foundation_pretraining_overlap": "UNKNOWN",
        "new_target_media_embedding_or_model_reads": 0,
        "not_an_IID_or_population_generalization_claim": True,
        "missing_before_execution": [
            "Complete actual ancestor-owner and data-access scope or a deliberately weaker root-approved claim",
            "Final development algorithm and both trained T owner identities, frozen before test inputs/targets",
            "New source-asset acquisition pins and window/observation producer, no old sixteen-row ABI substitution",
            "New public observation/embedding manifests and private target commitments",
            "Test-only runner with all actual calls, costs, returns and source/normal resource limits fixed",
            "Same-information static/Direct/selected-path reporting and no test-driven model reselection",
        ],
    }
    checks = validate_identity_scope(proposal)
    raw = (json.dumps(proposal, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    path = ROOT / "IDENTITY_SELECTION_INPUT.proposed.json"
    with path.open("xb") as handle:
        handle.write(raw)
    print(json.dumps({"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "checks": checks}, ensure_ascii=False))


if __name__ == "__main__":
    main()
