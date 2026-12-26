"""Independent success bindings for the restored environment and all model assets."""
from pathlib import Path
from hashlib import sha256
import importlib.metadata
import platform
import sys
from fresh_io import parse
from range_encode_common import (
    need, pin, identity, member_map, joined_membership, ENVIRONMENT_ROOT, ENVIRONMENT_COMMIT,
    ENVIRONMENT_SOURCE_SHA, MODEL_ROOT, MODEL_COMMIT, MODEL_SOURCE_SHA, PYTHON, PYTHON_SHA)
from fresh_model_admission import API_SHA, LOCK_SHA, MODEL_REV

ENV_FILES = {"RESULT.json", "PROCESS.json", "RECEIPT.json", "ADMISSION.json",
             "ACTUAL_ENVIRONMENT.json", "CONTROL_MANIFEST.json"}
MODEL_FILES = {"RESULT.json", "PROCESS.json", "RECEIPT.json", "ADMISSION.json",
               "ASSETS_COMPLETE.json", "RETURNED_ASSET_RESULT.json",
               "CONTROL_MANIFEST.json", "JOURNAL_CLOSE.json"}

def read_controls(entry, wanted, root, label, reader):
    need(type(entry) is dict and set(entry) == {"normal", "files", "root_success_authority"},
         "Exact independent restored-asset binding")
    need(type(entry["files"]) is dict and set(entry["files"]) == wanted, "Fixed public asset controls")
    values = {}
    for name in sorted(wanted):
        body = reader.relative(root, name, entry["files"][name], label+"_"+name, cap=16*1024**2)
        values[name] = parse(body)
    normal = reader.normal(entry["normal"], label)
    authority = entry["root_success_authority"]
    need(type(authority) is dict and set(authority) == {
        "normal_job_id", "archive", "complete_control_archive_verified_by_root",
        "original_success_readback_verified_by_root"}, "Explicit asset predecessor authority")
    pin(authority["archive"])
    need(authority["normal_job_id"] == normal["job_id"]
         and authority["complete_control_archive_verified_by_root"] is True
         and authority["original_success_readback_verified_by_root"] is True,
         "Root accepts the actual successful original archive/readback, never an unexecuted template")
    return values, normal, authority

def clean(process, receipt):
    for value in (process, receipt):
        need(value.get("status") == "PASSED" and value.get("error") is None
             and value.get("finalization_errors") == [], "Original asset phase fully finalized")
        need(value.get("model_imports") == 0 and value.get("science_calls") == 0,
             "Recovery remains separate from new encoder execution")

def environment(entry, source, reader, output):
    v, normal, authority = read_controls(entry, ENV_FILES, ENVIRONMENT_ROOT, "environment", reader)
    expected = parse(source["UPSTREAM_ENVIRONMENT.json"])
    need(entry["files"] == expected["files"], "Actual V4 environment control originals remain fixed")
    need(normal["job_id"] == "1a2b3167b86-d253-30f55", "Original successful V4 environment job")
    result, process, receipt, actual = (v[k] for k in (
        "RESULT.json", "PROCESS.json", "RECEIPT.json", "ACTUAL_ENVIRONMENT.json"))
    clean(process, receipt)
    need(result.get("schema") == "hepta.encoder-recovery.result.v1"
         and result.get("role") == "environment" and result.get("status") == "PASSED"
         and result.get("source_manifest_sha256") == ENVIRONMENT_SOURCE_SHA
         and result.get("actual_source_commit") == ENVIRONMENT_COMMIT,
         "Published exact V4 restoration succeeded")
    need(result["result"].get("complete_declared_old_lock_and_ten_transformer_sources_match") is True
         and result["result"].get("environment") == actual, "Actual restored environment return")
    need(process.get("job_before") == process.get("job_after") == normal["job_id"]
         and receipt.get("archive") == authority["archive"], "Actual environment job/archive identity")
    need(v["CONTROL_MANIFEST.json"].get("finalization_errors") == [], "Original asset manifest finalization completed")
    members = member_map(v["CONTROL_MANIFEST.json"])
    joined_membership(members, entry["files"], ("RECEIPT.json", "CONTROL_MANIFEST.json"))
    need(members["source/SOURCE_MANIFEST.json"]["sha256"] == ENVIRONMENT_SOURCE_SHA,
         "Original environment source closure in archive")
    lock_raw, api_raw = source["RUNTIME_LOCK.original.json"], source["MODEL_API.original.json"]
    need(identity(lock_raw)["sha256"] == LOCK_SHA and identity(api_raw)["sha256"] == API_SHA,
         "Original 39-package and 15-asset locks unchanged")
    lock = parse(lock_raw)
    need(actual.get("schema") == "hepta.restored-encoder.environment.v1"
         and actual.get("python") == lock["python"] == platform.python_version()
         and actual.get("packages") == lock["packages"]
         and actual.get("transformers_sources") == lock["transformers_sources"]
         and actual.get("executable") == PYTHON and actual.get("executable_sha256") == PYTHON_SHA,
         "Original lock and actual desktop executable are separately bound")
    need(platform.system() == "Linux" and str(Path(sys.executable)) == PYTHON,
         "Use the actual restored desktop Python, not a guessed historical path")
    from fresh_io import stable
    executable_raw = stable(Path(sys.executable).resolve(), 32*1024**2)
    need(sha256(executable_raw).hexdigest() == PYTHON_SHA, "Actual executing Python bytes")
    packages = {}
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name")
        if name is None:
            continue
        key = name.lower().replace("_", "-").replace(".", "-")
        need(key not in packages, "Duplicate distribution is outside the restored profile")
        packages[key] = dist.version
    need(packages == lock["packages"] and len(packages) == 39,
         "All and only the original 39 installed package versions")
    report = {"source_commit": ENVIRONMENT_COMMIT, "source_manifest_sha256": ENVIRONMENT_SOURCE_SHA,
        "normal": normal, "archive_authority": authority, "actual_executable": sys.executable,
        "resolved_executable": str(Path(sys.executable).resolve()), "executable_sha256": PYTHON_SHA,
        "runtime_lock_sha256": LOCK_SHA, "model_api_sha256": API_SHA,
        "package_count": 39, "transformers_source_count": 10,
        "transformers_and_assets_rehashed_by_original_loader_before_any_forward": True,
        "old_historical_python_path_not_claimed_restored": True}
    output.json("ENVIRONMENT_ADMISSION.json", report)
    return api_raw, lock_raw

def model(entry, source, reader, output):
    v, normal, authority = read_controls(entry, MODEL_FILES, MODEL_ROOT, "model", reader)
    need(normal["job_id"] == "1a2b3c42b4b-d253-33030", "Original bounded recovery job, no retry substitution")
    result, process, receipt = (v[k] for k in ("RESULT.json", "PROCESS.json", "RECEIPT.json"))
    clean(process, receipt)
    need(result.get("schema") == "hepta.model-bounded-resume.result.v1"
         and result.get("status") == "PASSED" and result.get("role") == "complete_fixed_model_assets"
         and result.get("actual_source_commit") == MODEL_COMMIT
         and result.get("source_manifest_sha256") == MODEL_SOURCE_SHA,
         "Actual complete fixed-asset recovery at the published identity")
    need(receipt.get("actual_source_commit") == MODEL_COMMIT
         and receipt.get("source_manifest_sha256") == MODEL_SOURCE_SHA
         and receipt.get("public_archive") == authority["archive"]
         and receipt.get("large_assets_retained_on_host") is True,
         "Successful original recovery public archive and asset ownership")
    for value in (process, receipt):
        need(value.get("job_before") == value.get("job_after") == normal["job_id"],
             "Original recovery job identity unchanged")
    answer = result["result"]
    need(answer == v["ASSETS_COMPLETE.json"] == v["RETURNED_ASSET_RESULT.json"],
         "Complete asset answer is identical in every final control")
    need(answer.get("schema") == "hepta.model-bounded-resume.assets.v1"
         and answer.get("model_root") == MODEL_ROOT+"/assets"
         and answer.get("revision") == MODEL_REV
         and answer.get("members") == 15 and answer.get("models_created") == 1
         and answer.get("reused_prefix_bytes") == 477237522
         and answer.get("old_bounded_run_body_bytes_reused") == 808976384
         and answer.get("old_bounded_run_status") == "FAILED"
         and answer.get("complete_model_windows_original_plus_new") == 483
         and answer.get("new_range_windows_completed") == 117
         and answer.get("new_asset_bytes_expected") == answer.get("new_asset_bytes_durable") == 239565963
         and answer.get("all_fifteen_complete_fixed_hashes_verified") is True
         and answer.get("old_failed_attempts_preserved") is True
         and answer.get("model_imports") == 0 and answer.get("science_calls") == 0,
         "All fifteen original model files, no partial accepted as an asset")
    api = parse(source["MODEL_API.original.json"])
    assets = answer["assets"]
    need(set(assets) == {r["rfilename"] for r in api["siblings"]}, "Exactly the original fifteen asset names")
    for row in api["siblings"]:
        record = pin(assets[row["rfilename"]])
        need(record["bytes"] == row["size"], "Exact original model asset length")
        if "lfs" in row:
            need(record["sha256"] == row["lfs"]["sha256"], "Exact locked LFS asset SHA")
    members = member_map(v["CONTROL_MANIFEST.json"])
    joined_membership(members, entry["files"], ("RECEIPT.json", "CONTROL_MANIFEST.json"))
    need(v["CONTROL_MANIFEST.json"].get("finalization_errors") == []
         and members["source/SOURCE_MANIFEST.json"]["sha256"] == MODEL_SOURCE_SHA,
         "Complete successful model recovery manifest and source closure")
    for name, record in assets.items():
        need(members.get("assets/"+name) == record, "All complete model asset identities are inventoried")
    close = v["JOURNAL_CLOSE.json"]
    need(close.get("last_tag") == "ROLE_FINISHED" and type(close.get("events")) is int and close["events"] > 0
         and members.get("JOURNAL.jsonl") == {k: close[k] for k in ("bytes", "sha256")},
         "Original successful journal closed")
    output.json("MODEL_ADMISSION.json", {
        "normal": normal, "source_commit": MODEL_COMMIT, "source_manifest_sha256": MODEL_SOURCE_SHA,
        "archive_authority": authority, "model_root": MODEL_ROOT+"/assets", "assets": assets,
        "independent_current_file_rehash_before_and_after_forwards":
            "Unchanged fresh_model_admission.asset_identity and Encoder.finish",
        "model_downloads_in_encoder": 0, "old_failed_recoveries_relabelled": False})
    return MODEL_ROOT+"/assets"
