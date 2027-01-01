"""Assemble source identities and explicit coverage for the HCSN branch audit."""
import collections
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFESTS = [
    "HCSN_Branch_Reviewed_Sources_20261221.json",
    "HCSN_Branch_Additional_Sources_20261221.json",
    "HCSN_Branch_Deep_Sources_20261221.json",
    "HCSN_Branch_Result_Sources_20261221.json",
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    tree = json.loads((ROOT / "HCSN_Branch_Tree_Audit_20261221.json").read_text())
    rust = json.loads((ROOT / "HCSN_Branch_Rust_Source_Scan_20261221.json").read_text())
    sources = []
    for name in MANIFESTS:
        for item in json.loads((ROOT / name).read_text()):
            row = dict(item)
            data = (ROOT / row["local_file"]).read_bytes()
            row["source_manifest"] = name
            row["retrieved_bytes"] = len(data)
            row["sha256"] = hashlib.sha256(data).hexdigest()
            row["full_file_retrieved"] = row.get("requested_lines") is None
            if row["full_file_retrieved"]:
                blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                row["git_blob_verified"] = blob == row["blob"]
                if not row["git_blob_verified"]:
                    raise ValueError((row["path"], blob, row["blob"]))
            else:
                row["git_blob_verified"] = None
            sources.append(row)
    unique_sources = {(s["ref"], s["path"]) for s in sources}
    assert len(sources) == len(unique_sources) == 52
    source_tips = {s["ref"] for s in sources}
    source_counts = collections.Counter(s["ref"] for s in sources)
    statuses = collections.Counter()
    with gzip.open(ROOT / "HCSN_Branch_Content_Index_20261221.jsonl.gz", "rt") as handle:
        for line in handle:
            statuses[json.loads(line)["main_status"]] += 1
    assert sum(statuses.values()) == tree["unique_path_blob_mode_records"] == 55561
    findings = [
        {
            "id": "same-model-numpy-reverse-preexists",
            "tip": "c3a090dc05ece8a6c821cd9fc39fd489ec33d38b",
            "path": "research/hcsn_continuous_boundary/mathematics/fv_adjoint/full_network_adjoint.py",
            "blob": "d8b355fe5fd47fe41a2b65293de886db9d5ca0c2",
            "classification": "same declared 166-parameter FV/B3/exact-FIFO law; independent manual NumPy reverse",
            "coverage": {"hidden_parameters": 76, "direct_readout_parameters": 90, "fixed_zoh_amplitudes": 15},
            "reported_hidden_fd_error": 9.681811559067444e-11,
            "reported_input_fd_error": 1.1960725812554251e-10,
            "reported_wall_seconds": 80.3771906539987,
            "new_execution_in_this_audit": False,
            "consequence": "Current native Rust work is a port/current-format qualification, not first full-network sensitivity. Existing continuum theorem is source-reviewed, not independently re-proved here.",
        },
        {
            "id": "native-boundary-inclusive-r22-preexists",
            "tip": "0640b7a9b7aa07a98cb56abc32f734222229cc51",
            "path": "tools/hcsn/native_value_channels_r22_20261102/equity_near_boundary.rs",
            "blob": "f7b4251858edf68ab42b9f510a5b30a3b0c0bf58",
            "classification": "same financial model/profile; 10th-order ODE Taylor plus quintic blend, all 10 Dual coordinates",
            "domain": [0.0, 0.6],
            "pure_taylor_upper": 0.0025,
            "blend_upper": 0.005,
            "reported_value_rows": 1573,
            "reported_jacobian_entries": 2200,
            "reported_box_corners": 512,
            "reported_prior_domain_exact_rows": 520,
            "reported_max_near_equity_relative_error": 5.374182816943113e-16,
            "reported_max_scaled_jacobian_error": 1.5086282081153946e-11,
            "reported_wall_seconds": 311.5217491190001,
            "new_execution_in_this_audit": False,
            "consequence": "New direct Green quadrature differs numerically, but boundary inclusion and Green oracle were already implemented/reported in a branch.",
        },
        {
            "id": "native-hcsnq001-inference-identical",
            "path": "codex-rs/hepta-neuron/src/hcsn_qvi.rs",
            "blob": "2494aed61430e9b3b712dd669d8b1e8de253cc67",
            "sha256": "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28",
            "selected_tips_containing_same_path": 27,
            "all_same_as_pinned_main": True,
            "finding": "No other same-model native Rust JVP/VJP/body-training entry located in selected source/path scan.",
            "not_a_universal_absence_claim": True,
        },
        {
            "id": "agentd-read-only-consumer",
            "tip": "c3a090dc05ece8a6c821cd9fc39fd489ec33d38b",
            "path": "codex-rs/hepta-agentd/src/hcsn_qvi_model.rs",
            "blob": "823f517d87b17586db5f59bfff10ae7f048d9a6f",
            "finding": "Read-only HCSNQ001 model consumption through existing signed artifact owner and forward call.",
            "current_runtime_compilation_or_adoption_checked": False,
        },
        {
            "id": "hx-native-training-different-model",
            "tip": "f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1",
            "path": "research/hcsn_hx_wire_20261214/rust_debt",
            "classification": "different HX/debt endpoint dynamics, 16+16 cells, 1786 parameters",
            "finding": "Rust/C++ forward, reverse, Adam and protected readout editing already exist.",
            "new_execution_in_this_audit": False,
        },
        {
            "id": "transport-ggn-is-frozen-body-head",
            "tip": "ce1e327e74d148d876d3ad6d2276eac7cfed2e7e",
            "path": "qualification/hcsn-transport-ggn-20261129/transport_solver.py",
            "blob": "822bd049b5d9fc062460e153f1fa225250678e41",
            "head_shape": [96, 256],
            "encoder_frozen": True,
            "reported_joint_pass": {"ggn": [17, 18], "bp32": [18, 18], "bp64": [18, 18]},
            "reported_complete_child_median_wall_seconds": {"ggn": 13.879872, "bp32": 10.235189, "bp64": 21.170845},
            "consequence": "Not HCSNQ001 body training; no equal-quality advantage over BP32 established.",
        },
        {
            "id": "wsp-real-checkpoints-negative",
            "tip": "7a7083b305e4a3d5cf2d31b98e7e90b82a065752",
            "path": "research/wsp_causal_scope_hcsn_20261220",
            "fixed_body_parameters": 76,
            "checkpoints": 2,
            "nonzero_candidates": 12,
            "reported_all_candidates_official_accuracy_declined": True,
            "consequence": "Lower proxy MSE did not establish task benefit; official test has existing exposure.",
        },
    ]
    branch_rows = []
    for row in tree["branches"]:
        branch_rows.append({
            "tip": row["tip"],
            "refs": row["refs"],
            "tree": row["tree"],
            "tree_identity_review_complete": True,
            "content_counts": row["content_counts"],
            "semantically_reviewed_source_count": source_counts[row["tip"]],
            "review_status": "selected sources reviewed; whole branch not semantically complete" if row["tip"] in source_tips else "tree and blob identities only",
        })
    artifacts = [
        "remote_heads.tsv",
        "HCSN_Branch_Tree_Audit_20261221.json",
        "HCSN_Branch_Content_Index_20261221.jsonl.gz",
        "HCSN_Branch_Rust_Source_Scan_20261221.json",
        "HCSN_Branch_Audit_20261221_ZH.md",
        "HCSN_HX_Prior_Comparisons_20261221_ZH.md",
        "hcsn_original_training_inputs/RESTORE_RECEIPT.json",
        "hcsn_original_training_inputs/ENCODING_RECEIPT.json",
    ] + MANIFESTS
    output = {
        "schema": "hepta.hcsn.branch-audit.20261221.v1",
        "client_date": "2026-12-21",
        "client_timezone": "America/New_York",
        "base_commit": tree["base_commit"],
        "base_identity": tree["base_identity"],
        "heads_count": tree["heads_count"],
        "heads_sha256": tree["heads_file_sha256"],
        "selection": {
            "primary_ref_regex": "hcsn|rrsnn|rollover|continuous[-_]?spik",
            "primary_ref_matches": 243,
            "primary_unique_tips": 241,
            "tip_metadata_exclusions": [
                {"tip": "ed20c5f77ef58cec5bd898701f05c20c1b857403", "ref": "fix/hepta-2215-independent-custody-rollover-fsync-20261015", "reason": "independent custody/WAL rollover, based on tip metadata; inherited history not semantically audited"},
                {"tip": "160b42be30bc7ee42244f4c9485a4d64dc5e9180", "ref": "work/plasticity-rollover-conservation-20261003", "reason": "generic plasticity rollover documentation, based on tip metadata; inherited history not semantically audited"},
            ],
            "additional_wsp_refs": 21,
            "additional_sensitivity_ref": "test/pft-sensitivity-v4-20261126-8a32",
            "selected_refs": 263,
            "selected_unique_tips": 261,
            "generic_hia_only_refs_included": False,
        },
        "coverage": {
            "complete_tip_trees_compared": len(branch_rows),
            "path_regex": tree["path_rule"],
            "unique_path_blob_mode_records": sum(statuses.values()),
            "content_counts": dict(statuses),
            "semantically_reviewed_source_entries": len(sources),
            "tips_with_selected_semantic_reviews": len(source_tips),
            "tree_only_tips": len(branch_rows) - len(source_tips),
            "rust_source_blobs_fully_read_and_searched": rust["source_blobs"],
            "rust_source_path_blob_versions": rust["source_path_blob_records"],
            "rust_source_bytes": rust["source_bytes"],
            "all_rust_lines_semantically_audited": False,
            "archives_scanned": False,
            "all_5844_branches_semantically_audited": False,
            "all_research_experiments_replayed": False,
            "all_full_source_snapshots_git_blob_verified": True,
        },
        "method": {
            "git_compare_files_truncation_observed": 300,
            "complete_comparison_source": "full recursive git trees for all selected tips; exact blob equality also checked at alternate main paths",
            "fetch_scope": "depth=1 blob:none for selected tip SHA; explicit relevant blob retrieval only",
            "branches_checked_out_merged_or_deleted": False,
            "tree_inventory_wall_seconds": tree["wall_seconds"],
            "statistical_experiment_values": "inherited reports only, not new measurements",
            "mathematical_claims": "source and model-identity review; no independent complete reproving of inherited continuum prerequisites",
        },
        "findings": findings,
        "branches": branch_rows,
        "sources": sources,
        "training_input_restoration": {
            "fit_examples": 5999,
            "validation_examples": 1495,
            "fit_inputs_sha256": "02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b",
            "validation_inputs_sha256": "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6",
            "validation_byte_identical_to_frozen_main_fixture": True,
            "official_test_opened_or_evaluated_in_restoration": False,
            "normalization_source": "7a7083b305e4a3d5cf2d31b98e7e90b82a065752:research/wsp_causal_scope_hcsn_20261220/study/study.py",
            "schema": "8-byte HCSNI01 NUL; BE u32 N,unique=8,repeats=10; LE f32[N,8,5]; u8[N] labels",
        },
        "open_scope_and_research_items": [
            "Current native-format derivative/parameter/input qualification remains distinct from inherited Python/theory evidence.",
            "Body-only equal-objective/equal-subspace/equal-budget training comparison on real fit inputs is separate work.",
            "Exposed development and historical official test cannot be relabeled independent blind tests.",
            "No general multimodal superiority, equal-quality training-time superiority or energy advantage established.",
            "Read-only Agentd consumer needs current-runtime dependency and functional qualification before adoption.",
            "246 selected tips have only tree-level review; unselected refs and compressed archives are outside semantic coverage.",
        ],
        "artifacts": [{"path": name, "sha256": digest(ROOT / name), "bytes": (ROOT / name).stat().st_size} for name in artifacts],
    }
    target = ROOT / "HCSN_Branch_Audit_20261221.json"
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"report": target.name, "sources": len(sources), "source_tips": len(source_tips),
                      "all_full_sources_blob_verified": True, "bytes": target.stat().st_size,
                      "sha256": digest(target)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
