"""Prepare only the reviewed incremental evidence; never run project/science code."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "publication_media_restoration_v1"
PREFIX = "experiments/multimodal_output_portfolio/control/continuation_20261217/"
entries, known = {}, set()

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def collect_known(value):
    if isinstance(value, dict):
        oid = value.get("git_blob")
        if isinstance(oid, str) and len(oid) == 40 and all(c in "0123456789abcdef" for c in oid):
            known.add(oid)
        for child in value.values():
            collect_known(child)
    elif isinstance(value, list):
        for child in value:
            collect_known(child)

def add(path, origin):
    path = path.resolve()
    assert path.is_relative_to(ROOT) and path.is_file(), path
    raw = path.read_bytes()
    assert len(raw) <= 2 * 1048576, (path, len(raw))
    try:
        raw.decode("utf-8")
        binary = False
    except UnicodeDecodeError:
        binary = True
    target = PREFIX + path.relative_to(ROOT).as_posix()
    item = dict(local_path=str(path), repo_path=target, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), git_blob=blob(raw),
                binary=binary, origin=origin)
    if target in entries:
        assert entries[target] == item
    entries[target] = item

folders = [
    "full_theta_media_receiver_v1",
    "full_theta_feasibility_restoration_design_v1",
    "full_theta_feasibility_restoration_peer_v1",
    "full_theta_text_feasible_boundary_peer_v1",
    "cell_split_shared_component_contract_v1",
    "nextest_codex_runtime_dependency_review_v1",
    "hia_current_manifest_observation_v1",
    "memory_historical_witness_adjacent_reuse_v1",
    "f21_test_host_startup_owner_v1",
]
for name in folders:
    folder = ROOT / name
    assert folder.is_dir(), folder
    delivery = folder / "DELIVERY.json"
    if delivery.exists():
        collect_known(json.loads(delivery.read_bytes()))
        known.add(blob(delivery.read_bytes()))
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or "ROOT_PATCH_REPLAY" in path.parts:
            continue
        if path.name.startswith("ROOT_GIT_") or path.suffix in (".pyc", ".sqlite3"):
            continue
        if name == "nextest_codex_runtime_dependency_review_v1" and "sources" in path.parts:
            continue
        add(path, "reviewed source, static proof, normal original process observation or independent reception")

folder = ROOT / "main_bbe2_remaining_source_audit_v1/batch_26_numeric_checkpoint_automation_consumers_9b849"
delivery = json.loads((folder / "DELIVERY.json").read_bytes())
collect_known(delivery)
known.add(blob((folder / "DELIVERY.json").read_bytes()))
for row in delivery["payload_files"]:
    path = Path(row["local_path"]) if "local_path" in row else folder / row["file"]
    raw = path.read_bytes()
    assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    assert blob(raw) == row["git_blob"]
    add(path, "complete source-read audit metadata")
for path in sorted(folder.iterdir()):
    if path.is_file() and (path.name.startswith("ROOT_") or path.name == "DELIVERY.json"):
        if not path.name.startswith("ROOT_GIT_"):
            target = PREFIX + path.relative_to(ROOT).as_posix()
            if target not in entries:
                add(path, "independent ROOT audit acceptance and preserved metadata-schema failure")

bank = ROOT / "neural_media_original_bank_reception_v1/archive_parts_v1"
for name in ("REASSEMBLE.py", "README.md"):
    add(bank / name, "verified original input-media archive reassembly")
add(ROOT / "ROOT_JOIN_DURABLE_LOGS.py", "normal durable original byte-range log reassembly")
for path in sorted(OUT.iterdir()):
    if path.is_file() and path.name not in ("PUBLICATION_QUEUE.json", "ROOT_PUBLICATION.json"):
        add(path, "this incremental research and engineering progress")
add(Path(__file__), "incremental publication preparation source")

old = {}
for name in ("publication_rate_encoder_native_v1", "publication_full_theta_received_v1"):
    old.update({r["repo_path"]: r["git_blob"] for r in json.loads((ROOT / name / "PUBLICATION_QUEUE.json").read_bytes())["entries"]})
rows = [r for r in sorted(entries.values(), key=lambda x: x["repo_path"])
        if old.get(r["repo_path"]) != r["git_blob"]]
for row in rows:
    row["already_immutable_delivered"] = row["git_blob"] in known
queue = dict(schema="hepta.media-restoration-reviewed-publication.v1",
             repository="TrillionniumFoundation/hepta-private-ci",
             branch="research/ndu-controlled-generation-20261213",
             expected_parent="60a9acae5b1ce45fe07952eede1140557bf9f0fc",
             base_tree="6c382fc0bc648f86aae822accaca54651c23a6ee",
             entries=rows, path_count=len(rows), unique_blobs=len({r["git_blob"] for r in rows}),
             total_path_bytes=sum(r["bytes"] for r in rows),
             accepted_fixed_audit_paths=1293, accepted_observed_dd25_audit_paths=1295,
             whole_repository_audit_complete=False,
             source_identity_receiver_normal=True, rational_receiver_normal=True,
             media_target_score_receiver_normal=True,
             science_selected=None, science_deployment_accepted=False,
             phase1_new_experiment_executed=False,
             cell_shared_component_original_tests=dict(passed=90, skipped=0),
             memory_original_capacity_case_passed=True, memory_full_crate_pending=True,
             agentd_original_full_crate=dict(passed=320, failed=3, timed_out=4, skipped=6),
             original_failed_or_unknown_work_preserved=True)
with (OUT / "PUBLICATION_QUEUE.json").open("x") as f:
    json.dump(queue, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(json.dumps({k:v for k,v in queue.items() if k != "entries"}))
