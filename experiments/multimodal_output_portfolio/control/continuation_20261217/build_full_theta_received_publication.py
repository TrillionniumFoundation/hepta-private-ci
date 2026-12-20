"""Prepare an incremental publication of reviewed work; never execute project/science code."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "publication_full_theta_received_v1"
PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/"
entries = {}
known = set()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def known_objects(value):
    if isinstance(value, dict):
        oid = value.get("git_blob")
        if isinstance(oid, str) and len(oid) == 40 and all(c in "0123456789abcdef" for c in oid):
            known.add(oid)
        for child in value.values():
            known_objects(child)
    elif isinstance(value, list):
        for child in value:
            known_objects(child)


def add(path, origin):
    path = path.resolve()
    assert path.is_relative_to(ROOT) and path.is_file(), path
    raw = path.read_bytes()
    try:
        raw.decode("utf-8")
        binary = False
    except UnicodeDecodeError:
        binary = True
    target = PREFIX + path.relative_to(ROOT).as_posix()
    row = {"local_path": str(path), "repo_path": target, "bytes": len(raw),
           "sha256": hashlib.sha256(raw).hexdigest(), "git_blob": blob(raw),
           "binary": binary, "origin": origin}
    assert len(raw) <= 2 * 1048576, (path, len(raw))
    if target in entries:
        assert all(entries[target][key] == row[key] for key in ("local_path", "repo_path", "bytes", "sha256", "git_blob", "binary"))
    else:
        entries[target] = row


folders = [
    "neural_media_recursive_ndu_shared_step_design_v1", "neural_media_recursive_ndu_shared_step_peer_v1",
    "nonlinear_ndu_policy_difference_v1", "nonlinear_ndu_policy_difference_peer_v1",
    "nonlinear_ndu_partition_change_append_v1", "ndu_allocation_merton_structure_v1",
    "ndu_allocation_merton_structure_peer_v1", "signed_ndu_interval_extension_v1",
    "ndu_continuous_training_adjoint_v1", "ndu_continuous_training_adjoint_peer_v1",
    "full_theta_identity_receiver_v1", "full_theta_identity_receiver_v2", "full_theta_rational_receiver_v1",
    "memory_historical_witness_adjacent_reuse_v1", "f16_capacity_phase_timing_v1",
    "f21_test_host_startup_owner_v1", "compact_capacity_guard_v1",
]
for name in folders:
    folder = ROOT / name
    assert folder.is_dir(), folder
    delivery = folder / "DELIVERY.json"
    if delivery.exists():
        known_objects(json.loads(delivery.read_text()))
        known.add(blob(delivery.read_bytes()))
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or "ROOT_PATCH_REPLAY" in path.parts:
            continue
        if path.name.startswith("ROOT_GIT_") or path.suffix in (".pyc", ".sqlite3"):
            continue
        add(path, "reviewed source, original observations, independent reception or static proof")

audit = ROOT / "main_bbe2_remaining_source_audit_v1"
for name in ["batch_23_artifact_bellman_evaluation_consumers_9b849",
             "batch_24_control_plane_planner_ndu_9b849", "batch_25_cell_numeric_policy_consumers_9b849"]:
    folder = audit / name
    delivery = json.loads((folder / "DELIVERY.json").read_text())
    known_objects(delivery)
    known.add(blob((folder / "DELIVERY.json").read_bytes()))
    for row in delivery["payload_files"]:
        path = Path(row["local_path"])
        raw = path.read_bytes()
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert blob(raw) == row["git_blob"]
        add(path, "complete source-read audit metadata")
    for path in sorted(folder.iterdir()):
        if path.is_file() and (path.name.startswith(("ROOT_", "ERRATUM_")) or path.name == "DELIVERY.json"):
            if not path.name.startswith("ROOT_GIT_"):
                add(path, "independent ROOT audit acceptance")

for path in sorted((audit / "main_dd25_four_prompt_delta_v1").rglob("*")):
    if path.is_file() and "sources" not in path.parts and "__pycache__" not in path.parts and not path.name.startswith("ROOT_GIT_"):
        add(path, "complete fixed-tree transition and independent acceptance")

bank = ROOT / "neural_media_original_bank_reception_v1"
for path in [bank / "ROOT_ORIGINALS.json", bank / "ROOT_RECEIVED.json"]:
    add(path, "original input media bank byte reception")
for path in sorted((bank / "archive_parts_v1").iterdir()):
    if path.is_file():
        add(path, "lossless original input-media archive transport")

for path in sorted(OUT.iterdir()):
    if path.is_file() and path.name not in ("PUBLICATION_QUEUE.json", "ROOT_PUBLICATION.json"):
        add(path, "this research progress, exact data and scientific figure")
add(Path(__file__), "incremental publication preparation source")

previous = json.loads((ROOT / "publication_rate_encoder_native_v1/PUBLICATION_QUEUE.json").read_text())
old = {row["repo_path"]: row["git_blob"] for row in previous["entries"]}
rows = [row for row in sorted(entries.values(), key=lambda r: r["repo_path"])
        if old.get(row["repo_path"]) != row["git_blob"]]
for row in rows:
    row["already_immutable_delivered"] = row["git_blob"] in known
queue = {"schema": "hepta.full-theta-reviewed-publication.v1", "repository": "TrillionniumFoundation/hepta-private-ci",
         "branch": "research/ndu-controlled-generation-20261213",
         "expected_parent": "70f17eabeebe01fe45df65831fbd2e0063a22c4c",
         "base_tree": "81fb2ba6c66e137b7458b1ed603332e9ba8cb7be",
         "entries": rows, "path_count": len(rows), "unique_blobs": len({r["git_blob"] for r in rows}),
         "total_path_bytes": sum(r["bytes"] for r in rows), "accepted_fixed_audit_paths": 1243,
         "accepted_observed_dd25_audit_paths": 1245, "whole_repository_audit_complete": False,
         "science_selected": None, "science_deployment_accepted": False,
         "source_identity_receiver_normal": True, "rational_receiver_normal": True,
         "media_target_score_receiver_pending": True, "original_raw_archive_in_parent": True}
with (OUT / "PUBLICATION_QUEUE.json").open("x") as stream:
    json.dump(queue, stream, ensure_ascii=False, indent=2)
    stream.write("\n")
print(json.dumps({key: value for key, value in queue.items() if key != "entries"}))
