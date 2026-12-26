"""Two explicit stages after one closed ORT acquisition; no numerical forward."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2")
LEGACY_ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1")
ORT_PIN = {"bytes": 17097531, "sha256": "557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13"}
SOURCE = ROOT / "source_v2"
STARTED = time.monotonic()
def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)

def signature(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def boot_read(path, cap):
    need(path.resolve(strict=True) == path, "canonical_boot_input")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "bounded_boot_input")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        need(signature(os.fstat(stream.fileno())) == signature(before), "boot_open_identity")
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and signature(os.fstat(stream.fileno())) == signature(before),
             "boot_complete_identity")
    need(signature(path.stat()) == signature(before), "boot_after_identity")
    return raw, {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

need(len(sys.argv) == 5 and sys.argv[1] == "--stage"
     and sys.argv[2] in ("acquire", "install") and sys.argv[3] == "--auth-sha256",
     "fixed_stage_arguments")
STAGE = sys.argv[2]
AUTH_PATH = ROOT / "transport_v2" / ("AUTH." + STAGE + ".json")
auth_raw, auth_pin = boot_read(AUTH_PATH, 1 << 20)
need(auth_pin["sha256"] == sys.argv[4], "approved_auth_complete_sha")
AUTH = json.loads(auth_raw)
need(AUTH["schema"] == "hepta.minilm.staged-deployment-authorization.v3"
     and AUTH["approved"] is True and AUTH["stage"] == STAGE
     and AUTH["source"] == str(SOURCE), "actual_stage_authorization")
freeze_raw, freeze_pin = boot_read(SOURCE / "SOURCE_FREEZE.json", 1 << 20)
need(freeze_pin == AUTH["source_freeze"], "approved_source_freeze")
FREEZE = json.loads(freeze_raw)
need(FREEZE["schema"] == "hepta.minilm.staged-deployment-source-freeze.v3"
     and FREEZE["source"] == str(SOURCE) and len(FREEZE["files"]) <= 24,
     "bounded_fixed_source_manifest")
boot_sources = {}
for name, pin in sorted(FREEZE["files"].items()):
    need(name and "/" not in name and "\\" not in name and name not in (".", ".."),
         "source_basename_only")
    raw, actual = boot_read(SOURCE / name, 32 << 20)
    need(actual == pin, "source_before_import:" + name)
    boot_sources[name] = actual
need(sum(x["bytes"] for x in boot_sources.values()) <= 4 << 20, "source_total_cap")
sys.path.insert(0, str(SOURCE))
import byte_inputs as io
import owned_command as owner
import deploy_support as support
import deploy_wheels as wheels
need(io.ROOT == ROOT and io.SOURCE == SOURCE, "same_deployment_root")
DEADLINE = STARTED + (5160 if STAGE == "acquire" else 780)
FINAL_DEADLINE = STARTED + (5320 if STAGE == "acquire" else 860)
OUTPUT = ROOT / (STAGE + "_v2")
EXPECTED_NAMES = (["fetch_%02d" % i for i in range(1, 26)] if STAGE == "acquire" else
    ["bootstrap_private_venv", "offline_install_fixed_wheels",
     "offline_pip_check", "installed_distribution_inventory"])
LIMITS = {"host_seconds": 5400 if STAGE == "acquire" else 900,
          "work_seconds": 5160 if STAGE == "acquire" else 780,
          "final_seconds": 5320 if STAGE == "acquire" else 860,
          "memory_max_bytes": 1 << 30, "cpu_quota_percent": 100,
          "parent_read_bytes": 8 << 30, "parent_read_calls": 200000,
          "parent_write_bytes": 1 << 30, "root_disk_bytes": 2 << 30,
          "free_reserve_bytes": 2 << 30, "disk_sample_records": 640,
          "owner_attempts": len(EXPECTED_NAMES), "network_files": 25 if STAGE == "acquire" else 0,
          "network_payload_bytes": 56116969 if STAGE == "acquire" else 0,
          "network_sentinel_bytes": 126 if STAGE == "acquire" else 0,
           "network_primary_requests": 126 if STAGE == "acquire" else 0,
           "network_http_attempts": 630 if STAGE == "acquire" else 0,
           "network_read_calls": 12800 if STAGE == "acquire" else 0,
          "network_retries": 0, "numeric_forwards": 0}
need(AUTH["output"] == str(OUTPUT) and AUTH["limits"] == LIMITS, "exact_stage_contract")
STATE = {"schema": "hepta.minilm.staged-deployment-result.v3", "stage": STAGE,
         "passed": False, "first_error": None, "cleanup_errors": [], "commands": [],
         "source_before": boot_sources, "source_after": None, "auth_pin": auth_pin,
         "source_freeze": freeze_pin, "ABI_before": None, "ABI_after": None,
         "bootstrap_before": None, "bootstrap_after": None, "phases": {},
         "acquisitions": [], "resolved_inputs": None, "resolve_inputs_before": None,
         "resolve_inputs_after": None, "wheel_checks": {
             "archives": [], "entries": 0, "uncompressed_bytes": 0,
             "expanded_read_bytes": 0, "actual_metadata": None},
         "artifacts": [], "installed": None, "numeric_forward_calls": 0,
         "inference_library_imports": 0, "training_calls": 0, "retries": 0,
         "global_writer_absence_proven": False, "new_numeric_epoch_admitted": False,
         "limits": LIMITS, "prior_inputs_before": {}, "prior_inputs_after": None,
         "ort_binding": None, "acquisition_binding": None, "copied_ORT": None,
         "artifacts_before": None, "artifacts_after": None,
         "owner_runtime_before": None, "owner_runtime_after": None,
          "network_request_totals": None}
RESOLUTION_MANIFEST = None
PRIOR_INPUTS = {}
disk = support.Disk()
ENV = {"PATH": "/usr/bin:/bin", "HOME": str(OUTPUT / "home"),
       "TMPDIR": str(OUTPUT / "tmp"), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
       "TZ": "UTC", "PYTHONDONTWRITEBYTECODE": "1", "PIP_CONFIG_FILE": "/dev/null",
       "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_CACHE_DIR": "1",
       "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
       "TOKENIZERS_PARALLELISM": "false", "OMP_NUM_THREADS": "1",
       "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OMP_THREAD_LIMIT": "1"}

def invoke(name, argv, seconds, *, stdin=b"", stdout_cap=65536, stderr_cap=1 << 20):
    need(len(STATE["commands"]) < len(EXPECTED_NAMES)
         and name == EXPECTED_NAMES[len(STATE["commands"])], "fixed_ordered_owner_count")
    record = {"name": name, "argv": argv, "attempted": True, "receipt": None, "receipt_pin": None}
    STATE["commands"].append(record)
    primary = None
    try:
        return owner.run(argv, SOURCE, ENV, OUTPUT / "commands", name,
                         min(DEADLINE, time.monotonic() + seconds), stdout_cap,
                         stdin=stdin, stderr_limit=stderr_cap, disk_root=ROOT,
                         disk_limit=2 << 30, disk_measure=disk)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        path = OUTPUT / "commands" / (name + ".receipt.json")
        try:
            need(path.exists(), "owner_receipt_retained:" + name)
            receipt, pin, _ = support.read_json(path, FINAL_DEADLINE, 2 << 20)
            record["receipt"], record["receipt_pin"] = receipt, pin
        except BaseException as exc:
            STATE["cleanup_errors"].append({"role": "owner_receipt", "name": name,
                                            "type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise

def fetch(kind, index, url, target, expected, seconds):
    need(STAGE == "acquire" and (kind == "wheel" and 1 <= index < 20
         or kind == "model" and 20 <= index < 26), "only_remaining_twenty_five")
    cap = expected["bytes"]
    need(type(cap) is int and 0 < cap <= 32 << 20, "remaining_network_byte_budget")
    job = {"schema": "hepta.minilm.single-acquisition.v1", "kind": kind, "index": index,
           "url": url, "output": str(target),
           "bytes": None if expected is None else expected["bytes"],
           "sha256": None if expected is None else expected["sha256"],
           "byte_cap": cap, "deadline": min(DEADLINE, time.monotonic() + seconds),
           "socket_timeout": 10}
    job_path = OUTPUT / "jobs" / ("%02d.json" % index)
    io.write_json(job_path, job)
    job_pin = io.file_identity(job_path, DEADLINE)
    row = {"kind": kind, "index": index, "path": str(target), "expected": expected,
           "job_pin": job_pin, "complete": False, "prefix": None, "network": None}
    STATE["acquisitions"].append(row)
    name = "fetch_%02d" % index
    primary = None
    try:
        result = invoke(name, [sys.executable, "-I", "-S", "-B",
                        str(SOURCE / "deploy_network.py"), str(job_path), job_pin["sha256"]],
                        seconds + 30)
        value = json.loads(result["stdout"])
        ranged = cap > 524288
        spans = [{"index": i, "start": start, "end": min(start + 524288, cap) - 1}
                 for i, start in enumerate(range(0, cap, 524288))] if ranged else [
                     {"index": 0, "start": 0, "end": cap - 1}]
        need(value["schema"] == "hepta.minilm.remaining-acquisition-result.v2"
             and value["complete"] is True and value["error"] is None and not value["cleanup_errors"]
             and value["kind"] == kind and value["index"] == index
             and value["output"] == str(target) and value["https_chain_and_hostname_verified"] is True
             and value["range_mode"] is ranged and value["segment_bytes"] == 524288
             and value["retries"] == 0 and value["bytes"] == value["received_bytes"] == cap
             and value["request_attempts"] == value["completed_segments"] == len(spans)
             and value["http_open_attempts"] == len(spans) + value["redirects_followed"]
             and 0 <= value["redirects_followed"] <= 4 * len(spans)
             and 0 < value["network_read_calls"] <= 512
             and value["segments_expected"] == spans and len(value["segments"]) == len(spans)
             and all({k: observed[k] for k in ("index", "start", "end")} == span
                     and observed["complete"] is True and observed["eof_observed"] is True
                     and observed["response_closed"] is True and observed["flushed_fsynced"] is True
                     and observed["response_status"] == (206 if ranged else 200)
                     and observed["bytes"] == observed["received_bytes"] == span["end"] - span["start"] + 1
                     and len(observed["redirects"]) <= 4
                     and all(len(item) == 5 and item[4] is True for item in observed["redirects"])
                     for observed, span in zip(value["segments"], spans)), "closed_fixed_acquisition")
        actual, _, stamp = io.read_file(target, DEADLINE, cap)
        need(actual == {"bytes": value["bytes"], "sha256": value["sha256"]}
             and (expected is None or actual == expected), "download_full_readback")
        row["network"], row["actual"], row["metadata"] = value, actual, stamp
        row["complete"] = True
        return actual
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if not row["complete"] and target.exists():
            try:
                command = STATE["commands"][-1] if STATE["commands"] else {}
                receipt = command.get("receipt")
                if receipt and receipt.get("process_group_absent") is True:
                    pin, _, stamp = io.read_file(target, FINAL_DEADLINE, cap)
                    row["prefix"] = {"pin": pin, "metadata": stamp, "not_accepted": True}
                else:
                    row["prefix"] = {"not_hashed_possible_writer": True, "not_accepted": True}
            except BaseException as exc:
                row["prefix_error"] = {"type": type(exc).__name__, "message": str(exc)}
                STATE["cleanup_errors"].append({"role": "acquisition_prefix", "index": index,
                                                **row["prefix_error"]})
                if primary is None:
                    raise

def resolve_metadata(value, selection):
    need(type(value) is dict and type(value.get("urls")) is list
         and len(value["urls"]) <= 1024, "bounded_release_json")
    need(wheels.normalized(value["info"]["name"]) == selection["name"]
         and value["info"]["version"] == selection["version"], "fixed_release_identity")
    selected = [x for x in value["urls"] if x.get("filename") == selection["filename"]]
    need(len(selected) == 1, "one_exact_published_filename")
    row = selected[0]
    need(row["packagetype"] == "bdist_wheel" and row.get("yanked") is False
         and row["digests"]["sha256"] == selection["published_sha256"]
         and type(row["size"]) is int and 0 < row["size"] <= 32 << 20,
         "fixed_published_hash_and_size")
    import urllib.parse
    p = urllib.parse.urlsplit(row["url"])
    need(p.scheme == "https" and p.hostname == "files.pythonhosted.org"
         and p.port in (None, 443) and not p.username and not p.password
         and not p.fragment and not p.query
         and p.path.rsplit("/", 1)[-1] == selection["filename"], "exact_public_file_url")
    return {"name": selection["name"], "version": selection["version"],
            "filename": selection["filename"], "bytes": row["size"],
            "sha256": selection["published_sha256"], "url": row["url"],
            "requires_python_from_release": row.get("requires_python")}

def source_after():
    result = {}
    need(io.file_identity(SOURCE / "SOURCE_FREEZE.json", FINAL_DEADLINE) == freeze_pin,
         "unchanged_freeze")
    for name, pin in FREEZE["files"].items():
        actual = io.file_identity(SOURCE / name, FINAL_DEADLINE)
        need(actual == pin, "source_after:" + name)
        result[name] = actual
    need(io.file_identity(AUTH_PATH, FINAL_DEADLINE) == auth_pin, "unchanged_auth")
    return result

def consume_resolution():
    global RESOLUTION_MANIFEST
    binding = AUTH["resolution"]
    need(type(binding) is dict and binding["accepted_by_Root"] is True
         and type(binding["H"]) is dict and binding["H"].get("exit_code") == 0
         and binding["H"].get("complete") is True and binding["H"].get("durable") is True
         and binding["H"].get("terminal") is True
         and type(binding["H"].get("job_id")) is str and binding["H"]["job_id"]
         and type(binding["H"].get("request_digest")) is str
         and len(binding["H"]["request_digest"]) == 64,
         "actual_resolution_authority")
    root = LEGACY_ROOT / "resolve_v1"
    manifest, pin, _ = support.read_json(root / "OUTPUT_MANIFEST.json", DEADLINE)
    need(pin == binding["manifest_pin"] and manifest["schema"] ==
         "hepta.minilm.deployment-output-manifest.v1" and len(manifest["files"]) <= 256,
         "complete_actual_resolution_manifest")
    RESOLUTION_MANIFEST = manifest
    STATE["resolve_manifest_pin"] = pin
    observed = {}
    STATE["resolve_inputs_before"] = observed
    for name, expected in manifest["files"].items():
        relative = io.safe_relative(name)
        actual = io.file_identity(root / relative, DEADLINE)
        need(actual == expected, "resolution_original_pin:" + name)
        observed[name] = actual
    result, result_pin, _ = support.read_json(root / "RESULT.json", DEADLINE)
    legacy, legacy_pin, _ = support.read_json(SOURCE / "LEGACY_SOURCE_FREEZE.json", DEADLINE, 65536)
    prior_file(LEGACY_ROOT / "source_v1/SOURCE_FREEZE.json", legacy_pin, DEADLINE, 65536)
    for name, expected in sorted(legacy["files"].items()):
        need(name and "/" not in name and "\\" not in name and name not in (".", ".."),
             "legacy_source_basename")
        prior_file(LEGACY_ROOT / "source_v1" / name, expected, DEADLINE, 1 << 20)
    need(result_pin == binding["result_pin"] == manifest["files"]["RESULT.json"]
         and result["schema"] == "hepta.minilm.bounded-deployment-result.v1" and result["stage"] == "resolve"
         and result["passed"] is True and result["first_error"] is None
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["source_freeze"] == legacy_pin
         and result["source_before"] == result["source_after"] == legacy["files"]
         and [x["name"] for x in result["commands"]] == ["fetch_%02d" % i for i in range(20)]
         and all(owner_closed(x["receipt"]) for x in result["commands"]),
         "complete_closed_twenty_metadata_owners")
    resolved, resolved_pin, _ = support.read_json(root / "RESOLVED_INPUTS.json", DEADLINE)
    need(resolved_pin == binding["resolved_inputs_pin"]
         == manifest["files"]["RESOLVED_INPUTS.json"], "exact_resolved_inputs")
    fixed_raw = io.raw_file(SOURCE / "RESOLVED_INPUTS.original.json", DEADLINE)
    need(io.file_identity(root / "RESOLVED_INPUTS.json", DEADLINE) ==
         {"bytes": len(fixed_raw), "sha256": sha256(fixed_raw).hexdigest()}
         and json.loads(fixed_raw) == resolved, "same_frozen_actual_resolution_bytes")
    io.write_new(OUTPUT / "RESOLVED_INPUTS.json", fixed_raw)
    STATE["resolved_inputs_pin"] = resolved_pin
    STATE["resolved_inputs"] = resolved
    current = []
    for index, selection in enumerate(SELECTIONS):
        raw, _, _ = support.read_json(root / "metadata" / ("%02d.json" % index), DEADLINE, 2 << 20)
        current.append(resolve_metadata(raw, selection))
    need(resolved["schema"] == "hepta.minilm.resolved-wheel-inputs.v1"
         and current == resolved["wheels"] and len(current) == 20
         and sum(x["bytes"] for x in current) <= 96 << 20,
         "reconstruct_exact_resolution_from_raw")
    STATE["resolve_inputs_before"] = observed
    STATE["resolve_manifest_pin"] = pin
    STATE["bootstrap_resolution"] = result["bootstrap_after"]
    return current, manifest

def inspect_resolution_after(manifest):
    result = {}
    for name, pin in manifest["files"].items():
        actual = io.file_identity(LEGACY_ROOT / "resolve_v1" / name, FINAL_DEADLINE)
        need(actual == pin, "resolution_after:" + name)
        result[name] = actual
    need(io.file_identity(LEGACY_ROOT / "resolve_v1" / "OUTPUT_MANIFEST.json", FINAL_DEADLINE)
         == STATE["resolve_manifest_pin"], "resolution_manifest_after")
    return result

def prior_file(path, expected, deadline, cap=32 << 20, keep=False):
    key = str(path)
    need(type(expected) is dict and set(expected) == {"bytes", "sha256"}
         and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= cap,
         "bounded_prior_file_pin")
    if key not in PRIOR_INPUTS:
        need(len(PRIOR_INPUTS) < 384 and expected["bytes"] +
             sum(x["pin"]["bytes"] for x in PRIOR_INPUTS.values()) <= 128 << 20,
             "bounded_complete_prior_inputs")
    pin, raw, metadata = io.read_file(path, deadline, cap, keep=keep)
    need(pin == expected, "complete_prior_pin:" + str(path))
    item = {"pin": pin, "metadata": metadata}
    need(key not in PRIOR_INPUTS or PRIOR_INPUTS[key] == item, "prior_identity_during_admission")
    PRIOR_INPUTS[key] = item
    STATE["prior_inputs_before"] = dict(PRIOR_INPUTS)
    return raw


def prior_H(binding, label):
    H = binding["H"]
    need(binding["accepted_by_Root"] is True and type(H) is dict
         and H["exit_code"] == 0
         and all(H[k] is True for k in ("complete", "durable", "terminal"))
         and type(H["job_id"]) is str and H["job_id"]
         and type(H["request_digest"]) is str and len(H["request_digest"]) == 64
         and type(binding["publication"]) is str and len(binding["publication"]) == 40,
         "complete_prior_H:" + label)


def owner_closed(receipt):
    return (type(receipt) is dict and receipt.get("started") is True
            and receipt.get("passed") is True and receipt.get("returncode") == 0
            and receipt.get("wait_returned") is True and receipt.get("waitpid_ECHILD") is True
            and receipt.get("process_group_absent") is True and receipt.get("cleanup_error") is None
            and receipt.get("eof") == {"stdout": True, "stderr": True}
            and receipt.get("linux_subreaper", {}).get("restored") is True)


def complete_prior_outputs(binding, root, manifest_path, schema, deadline):
    prior_H(binding, str(root))
    raw = prior_file(manifest_path, binding["manifest_pin"], deadline, 65536, True)
    manifest = json.loads(raw)
    need(manifest["schema"] == schema and type(manifest["files"]) is dict
         and 1 <= len(manifest["files"]) <= 256, "bounded_original_output_manifest")
    for name, pin in sorted(manifest["files"].items()):
        relative = io.safe_relative(name)
        prior_file(root / relative, pin, deadline)
    return manifest


def consume_ort(resolved):
    binding = AUTH["ort_acquisition"]
    root = Path("/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v3")
    manifest = complete_prior_outputs(binding, root, root / "run_v1/OUTPUT_MANIFEST.json",
                                     "hepta.minilm.ort-segmented-output-manifest.v1", DEADLINE)
    row = resolved[0]
    expected = {"bytes": row["bytes"], "sha256": row["sha256"]}
    need(row["name"] == "onnxruntime" and expected == ORT_PIN, "fixed_original_ORT_selection")
    names = {"run_v1/RESULT.json", "run_v1/JOB.json",
             "wheelhouse_v1/" + row["filename"], "wheelhouse_v1/" + row["filename"] + ".prefix"}
    names |= {"run_v1/commands/acquire_ort_segments." + s for s in
              ("argv.json", "stdin.bin", "stdout.bin", "stderr.bin", "receipt.json")}
    need(set(manifest["files"]) == names and manifest["scope"] == str(root)
         and manifest["complete_wheel_inventory"] is True
         and manifest["installations"] == manifest["forwards"] == 0, "exact_closed_ORT_manifest")
    result_pin = manifest["files"]["run_v1/RESULT.json"]
    need(result_pin == binding["result_pin"], "exact_ORT_result_pin")
    result = json.loads(prior_file(root / "run_v1/RESULT.json", result_pin, DEADLINE, 4 << 20, True))
    receipt_pin = manifest["files"]["run_v1/commands/acquire_ort_segments.receipt.json"]
    receipt = json.loads(prior_file(root / "run_v1/commands/acquire_ort_segments.receipt.json",
                                   receipt_pin, DEADLINE, 2 << 20, True))
    need(result["schema"] == "hepta.minilm.ort-segmented-acquisition-result.v1"
         and result["passed"] is True and result["first_error"] is None
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["wheel_accepted_for_future_deployment"] is True
         and result["installation_attempts"] == result["numeric_forward_calls"] == result["retries"] == 0
         and result["numeric_epoch_admitted"] is False, "closed_ORT_is_only_acquisition")
    original_freeze, original_freeze_pin, _ = support.read_json(
        SOURCE / "ORT_SOURCE_FREEZE.json", DEADLINE, 65536)
    need(result["source_freeze"] == original_freeze_pin
         and result["source_before"] == result["source_after"]
         and {name: item["pin"] for name, item in result["source_before"].items()} ==
             original_freeze["files"]
         and result["original_before"] == result["original_after"]
         and result["owner_runtime_before"] == result["owner_runtime_after"],
         "complete_ORT_input_identity_closure")
    need(len(result["commands"]) == 1 and result["commands"][0]["name"] == "acquire_ort_segments"
         and result["commands"][0]["receipt"] == receipt
         and result["commands"][0]["receipt_pin"] == receipt_pin and owner_closed(receipt),
         "one_closed_ORT_Owner")
    response = result["response"]
    segments = [{"index": i, "start": start, "end": min(start + 524288, expected["bytes"]) - 1}
                for i, start in enumerate(range(4980736, expected["bytes"], 524288))]
    need(response["schema"] == "hepta.minilm.ort-segmented-response.v1"
         and response["complete"] is True and response["written_bytes"] == expected["bytes"]
         and response["written_sha256"] == expected["sha256"]
         and response["request_attempts"] == response["completed_segments"] == 24
         and response["retries"] == response["redirects_followed"] == 0
         and response["default_https_verified"] is True
         and response["network_bytes"] == expected["bytes"] - 4980736
         and response["seed_bytes"] == 4980736
         and response["segments_expected"] == segments and len(response["segments"]) == 24
         and all({k: row[k] for k in ("index", "start", "end")} == segment
                 and row["complete"] is True and row["response_status"] == 206
                 and row["response_closed"] is True and row["eof_observed"] is True
                 for row, segment in zip(response["segments"], segments)),
         "complete_twenty_four_segment_ORT_response")
    target = root / "wheelhouse_v1" / row["filename"]
    raw = prior_file(target, expected, DEADLINE, expected["bytes"], STAGE == "acquire")
    current = PRIOR_INPUTS[str(target)]
    need(result["wheel_observation"] == {"path": str(target), **current},
         "fresh_ORT_full_file_matches_closed_output")
    STATE["ort_binding"] = {"root": str(root), "H": binding["H"], "publication": binding["publication"],
                            "result_pin": result_pin, "manifest_pin": binding["manifest_pin"],
                            "wheel": {"path": str(target), **current}, "Owner_closed": True}
    return raw


def expected_artifacts(resolved, model, model_pin):
    files = {"wheelhouse_v1/" + row["filename"]: {"bytes": row["bytes"], "sha256": row["sha256"]}
             for row in resolved}
    files.update({"model_v1/" + name: {"bytes": row["bytes"], "sha256": row["sha256"]}
                  for name, row in model["files"].items()})
    files["model_v1/source.json"] = model_pin
    need(len(files) == 27 and sum(x["bytes"] for x in files.values()) == 73216651,
         "fixed_complete_twenty_plus_English_seven")
    return files


def artifact_snapshot(expected, deadline, saved=None):
    result = {}
    for name, pin in sorted(expected.items()):
        actual, _, metadata = io.read_file(ROOT / name, deadline, 32 << 20)
        need(actual == pin, "fixed_artifact_pin:" + name)
        result[name] = {"pin": actual, "metadata": metadata}
        need(saved is None or result[name] == saved[name], "fixed_artifact_metadata:" + name)
    return result


def consume_acquired(resolved, expected):
    binding = AUTH["remaining_acquisition"]
    root = ROOT / "acquire_v2"
    manifest = complete_prior_outputs(binding, root, root / "OUTPUT_MANIFEST.json",
                                     "hepta.minilm.staged-output-manifest.v3", DEADLINE)
    need(manifest["stage"] == "acquire", "remaining_acquisition_stage")
    result_pin, inputs_pin = manifest["files"]["RESULT.json"], manifest["files"]["ACQUIRED_INPUTS.json"]
    need(result_pin == binding["result_pin"] and inputs_pin == binding["acquired_inputs_pin"],
         "explicit_remaining_result_and_inventory")
    result = json.loads(prior_file(root / "RESULT.json", result_pin, DEADLINE, 32 << 20, True))
    inputs = json.loads(prior_file(root / "ACQUIRED_INPUTS.json", inputs_pin, DEADLINE, 2 << 20, True))
    need(result["schema"] == STATE["schema"] and result["stage"] == "acquire"
         and result["passed"] is True and result["first_error"] is None
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["source_freeze"] == freeze_pin
         and result["source_before"] == result["source_after"] == boot_sources
         and result["ABI_before"] == result["ABI_after"]
         and result["bootstrap_before"] == result["bootstrap_after"] == STATE["bootstrap_before"]
         and result["resolve_inputs_before"] == result["resolve_inputs_after"]
         and result["prior_inputs_before"] == result["prior_inputs_after"]
         and result["owner_runtime_before"] == result["owner_runtime_after"]
         and result["ort_binding"] == STATE["ort_binding"]
         and all(result["phases"].get(k) == "complete" for k in ("admission", "acquisition", "after"))
         and result["numeric_forward_calls"] == result["inference_library_imports"] ==
             result["training_calls"] == result["retries"] == 0
         and result["new_numeric_epoch_admitted"] is False, "closed_remaining_acquisition")
    need([x["name"] for x in result["commands"]] == ["fetch_%02d" % i for i in range(1, 26)]
         and all(owner_closed(x["receipt"]) for x in result["commands"])
         and len(result["acquisitions"]) == 25 and all(x["complete"] is True for x in result["acquisitions"]),
         "twenty_five_closed_new_acquisition_Owners")
    totals = result["network_request_totals"]
    need(totals["primary_requests"] == 126 and totals["body_bytes"] == 56116969
         and totals["http_open_attempts"] == 126 + totals["redirect_followups"] <= 630
         and 0 < totals["read_calls"] <= 12800, "finite_completed_acquisition_requests")
    need(inputs["schema"] == "hepta.minilm.staged-acquired-inputs.v3"
         and inputs["root"] == str(ROOT) and inputs["complete"] is True
         and inputs["files"] == result["artifacts_after"]
         and set(inputs["files"]) == set(expected)
         and {k: v["pin"] for k, v in inputs["files"].items()} == expected
         and inputs["resolved_inputs_pin"] == STATE["resolved_inputs_pin"]
         and inputs["ort_binding"] == STATE["ort_binding"]
         and inputs["network_indices"] == list(range(1, 26)), "all_twenty_seven_original_artifact_pins")
    current = artifact_snapshot(expected, DEADLINE, inputs["files"])
    STATE["artifacts_before"] = current
    STATE["acquisition_binding"] = {"H": binding["H"], "publication": binding["publication"],
        "result_pin": result_pin, "manifest_pin": binding["manifest_pin"],
        "acquired_inputs_pin": inputs_pin, "closed_Owners": 25, "complete": True}
    STATE["phases"]["acquisition_inputs"] = "complete"


def after_prior_inputs():
    observed = {}
    for path, before in sorted(PRIOR_INPUTS.items()):
        pin, _, metadata = io.read_file(Path(path), FINAL_DEADLINE, 32 << 20)
        observed[path] = {"pin": pin, "metadata": metadata}
        need(observed[path] == before, "prior_after_identity:" + path)
    need(observed == STATE["prior_inputs_before"], "complete_prior_set_unchanged")
    return observed


def owner_runtime(deadline):
    spec, _, _ = support.read_json(SOURCE / "OWNER_RUNTIME.json", deadline, 65536)
    need(spec["schema"] == "hepta.minilm.original-owner7-runtime.v1" and len(spec["files"]) == 15,
         "original_fifteen_Owner_runtime")
    result = {}
    for path, expected in sorted(spec["files"].items()):
        pin, _, metadata = io.read_file(Path(path), deadline, 32 << 20, single=False)
        need(pin == expected, "original_Owner_runtime_pin:" + path)
        result[path] = {"pin": pin, "metadata": metadata}
    return result


def transfer_seconds(size):
    need(type(size) is int and 0 < size <= 32 << 20, "exact_transfer_size")
    return (size + 20479) // 20480 + 60


def acquire_only(resolved, model, model_pin, ort_raw):
    for directory in ("wheelhouse_v1", "model_v1", "model_v1/1_Pooling", "model_v1/onnx"):
        support.fresh(ROOT / directory)
    ort_path = ROOT / "wheelhouse_v1" / resolved[0]["filename"]
    io.write_new(ort_path, ort_raw)
    pin, _, metadata = io.read_file(ort_path, DEADLINE, ORT_PIN["bytes"])
    need(pin == ORT_PIN, "create_only_ORT_copy_full_pin")
    STATE["copied_ORT"] = {"path": str(ort_path), "pin": pin, "metadata": metadata}
    for index, row in enumerate(resolved[1:], 1):
        fetch("wheel", index, row["url"], ROOT / "wheelhouse_v1" / row["filename"],
              {"bytes": row["bytes"], "sha256": row["sha256"]}, transfer_seconds(row["bytes"]))
    for index, (name, row) in enumerate(sorted(model["files"].items()), 20):
        fetch("model", index, row["url"], ROOT / "model_v1" / name,
              {"bytes": row["bytes"], "sha256": row["sha256"]}, transfer_seconds(row["bytes"]))
    io.write_new(ROOT / "model_v1/source.json", io.raw_file(SOURCE / "MODEL_SOURCE.json", DEADLINE))
    expected = expected_artifacts(resolved, model, model_pin)
    observed = artifact_snapshot(expected, DEADLINE)
    need(observed["wheelhouse_v1/" + resolved[0]["filename"]] ==
         {k: STATE["copied_ORT"][k] for k in ("pin", "metadata")}, "copied_ORT_after_unchanged")
    for row in STATE["acquisitions"]:
        relative = Path(row["path"]).relative_to(ROOT).as_posix()
        need(observed[relative] == {"pin": row["actual"], "metadata": row["metadata"]},
             "all_new_downloads_after_exact")
    STATE["artifacts_after"] = observed
    io.write_json(OUTPUT / "ACQUIRED_INPUTS.json", {
        "schema": "hepta.minilm.staged-acquired-inputs.v3", "root": str(ROOT),
        "complete": True, "files": observed, "network_indices": list(range(1, 26)),
        "resolved_inputs_pin": STATE["resolved_inputs_pin"], "ort_binding": STATE["ort_binding"]})
    network = [row["network"] for row in STATE["acquisitions"]]
    totals = {"primary_requests": sum(row["request_attempts"] for row in network),
              "http_open_attempts": sum(row["http_open_attempts"] for row in network),
              "redirect_followups": sum(row["redirects_followed"] for row in network),
              "body_bytes": sum(row["received_bytes"] for row in network),
              "read_calls": sum(row["network_read_calls"] for row in network)}
    STATE["network_request_totals"] = totals
    need(totals["primary_requests"] == 126 and totals["body_bytes"] == 56116969
         and totals["http_open_attempts"] == 126 + totals["redirect_followups"] <= 630
         and 0 < totals["read_calls"] <= 12800, "fixed_completed_acquisition_totals")
    STATE["phases"]["acquisition"] = "complete"

def phases():
    global SELECTIONS
    STATE["owner_runtime_before"] = owner_runtime(DEADLINE)
    ABI = support.bound_abi(AUTH, DEADLINE)
    STATE["ABI_before"] = ABI
    STATE["bootstrap_before"] = support.bootstrap_inventory(ABI, AUTH["bootstrap_roots"], DEADLINE)
    selection_doc, _, _ = support.read_json(SOURCE / "WHEEL_INPUTS.json", DEADLINE)
    SELECTIONS = selection_doc["files"]
    need(len(SELECTIONS) == 20, "fixed_twenty_selection")
    graph, _, _ = support.read_json(SOURCE / "DEPENDENCY_GRAPH.json", DEADLINE)
    model, model_pin, _ = support.read_json(SOURCE / "MODEL_SOURCE.json", DEADLINE)
    need(model["repo"] == "sentence-transformers/all-MiniLM-L6-v2"
         and model["revision"] == "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
         and len(model["files"]) == 6 and sum(x["bytes"] for x in model["files"].values())
         == 23514300, "original_english_model_inputs")
    resolved, resolution_manifest = consume_resolution()
    need(STATE["bootstrap_before"] == STATE["bootstrap_resolution"],
         "same_actual_bootstrap_selection")
    ort_raw = consume_ort(resolved)
    disk.admit(DEADLINE)
    STATE["phases"]["admission"] = "complete"
    if STAGE == "acquire":
        acquire_only(resolved, model, model_pin, ort_raw)
    else:
        expected = expected_artifacts(resolved, model, model_pin)
        consume_acquired(resolved, expected)
        wheels.verify_all(resolved, ROOT / "wheelhouse_v1", graph, DEADLINE, STATE["wheel_checks"])
        pip = STATE["bootstrap_before"]["selected_pip"]
        pip_record = wheels.inspect_archive(Path(pip["path"]), pip["pin"], DEADLINE,
                                           STATE["wheel_checks"], bootstrap=True)
        wheels.verify_bootstrap(pip_record, pip["version"], STATE["wheel_checks"])
        io.write_json(OUTPUT / "WHEEL_CHECKS.json", STATE["wheel_checks"])
        STATE["phases"]["wheel_metadata"] = "complete"
        need(support.bootstrap_inventory(ABI, AUTH["bootstrap_roots"], DEADLINE)
             == STATE["bootstrap_before"], "bootstrap_immediately_before_use")
        venv = ROOT / "venv_v1"
        need(not venv.exists() and not venv.is_symlink(), "new_private_venv_only")
        invoke("bootstrap_private_venv", [sys.executable, "-I", "-S", "-B", "-m", "venv",
               "--copies", "--without-scm-ignore-files", str(venv)],
               120, stdout_cap=1 << 20, stderr_cap=4 << 20)
        python = venv / "bin" / "python"
        need(io.file_identity(python, DEADLINE, 32 << 20) == AUTH["python_pin"],
             "exact_private_interpreter_copy")
        invoke("offline_install_fixed_wheels", [str(python), "-I", "-B", "-m", "pip",
               "--isolated", "--disable-pip-version-check", "install", "--no-index",
               "--no-cache-dir", "--find-links", str(ROOT / "wheelhouse_v1"), "--no-deps",
               "--only-binary=:all:", "--require-hashes", "--no-compile", "-r",
               str(SOURCE / "requirements-cp314.lock")],
               120, stdout_cap=4 << 20, stderr_cap=4 << 20)
        invoke("offline_pip_check", [str(python), "-I", "-B", "-m", "pip", "--isolated",
               "--disable-pip-version-check", "check"], 20)
        versions = {x["name"]: x["version"] for x in resolved}
        versions["pip"] = pip["version"]
        inspected = invoke("installed_distribution_inventory", [str(python), "-I", "-B",
                           str(SOURCE / "inspect_minilm_install.py")], 30,
                           stdin=(json.dumps({"versions": versions}, sort_keys=True) + "\n").encode())
        STATE["installed"] = json.loads(inspected["stdout"])
        need(STATE["installed"]["complete"] is True
             and STATE["installed"]["numeric_forward_calls"] == 0, "complete_no_forward_install")
        STATE["phases"]["offline_install"] = "complete"
        installed_tree = support.inventory(venv, DEADLINE)
        io.write_json(OUTPUT / "INSTALLED_TREE.json", installed_tree)
        STATE["artifacts_after"] = artifact_snapshot(expected, DEADLINE, STATE["artifacts_before"])
    STATE["resolve_inputs_after"] = inspect_resolution_after(resolution_manifest)
    STATE["prior_inputs_after"] = after_prior_inputs()
    STATE["owner_runtime_after"] = owner_runtime(FINAL_DEADLINE)
    need(STATE["owner_runtime_after"] == STATE["owner_runtime_before"], "same_Owner_runtime_after")
    STATE["bootstrap_after"] = support.bootstrap_inventory(ABI, AUTH["bootstrap_roots"], FINAL_DEADLINE)
    need(STATE["bootstrap_after"] == STATE["bootstrap_before"], "stable_bootstrap_after")
    STATE["ABI_after"] = support.bound_abi(AUTH, FINAL_DEADLINE)
    need(STATE["ABI_after"] == STATE["ABI_before"], "stable_interpreter_and_ABI_after")
    STATE["source_after"] = source_after()
    disk.sample(ROOT, FINAL_DEADLINE, strict=True)
    need(not io.CLEANUP, "all_python_handles_closed")
    need([x["name"] for x in STATE["commands"]] == EXPECTED_NAMES
         and all(owner_closed(x["receipt"]) for x in STATE["commands"]),
         "all_expected_original_owners_closed")
    STATE["phases"]["after"] = "complete"
    STATE["passed"] = True

support.fresh(OUTPUT)
for name in ("commands", "jobs", "home", "tmp"):
    support.fresh(OUTPUT / name)
try:
    phases()
except BaseException as exc:
    STATE["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    STATE["passed"] = False
finally:
    for field, function, before in (
            ("ABI_after", lambda: support.bound_abi(AUTH, FINAL_DEADLINE), "ABI_before"),
            ("bootstrap_after", lambda: support.bootstrap_inventory(
                STATE["ABI_before"], AUTH["bootstrap_roots"], FINAL_DEADLINE), "bootstrap_before")):
        if STATE[before] is not None and STATE[field] is None:
            try:
                STATE[field] = function()
                need(STATE[field] == STATE[before], "failure_after_identity:" + field)
            except BaseException as exc:
                STATE["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    if RESOLUTION_MANIFEST is not None and STATE["resolve_inputs_after"] is None:
        try:
            STATE["resolve_inputs_after"] = inspect_resolution_after(RESOLUTION_MANIFEST)
        except BaseException as exc:
            STATE["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    for field, action, before in (
            ("prior_inputs_after", after_prior_inputs, "prior_inputs_before"),
            ("owner_runtime_after", lambda: owner_runtime(FINAL_DEADLINE), "owner_runtime_before")):
        if STATE[before] is not None and STATE[field] is None:
            try:
                STATE[field] = action()
                need(STATE[field] == STATE[before], "failure_after_identity:" + field)
            except BaseException as exc:
                STATE["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    if STATE["source_after"] is None:
        try:
            STATE["source_after"] = source_after()
        except BaseException as exc:
            STATE["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    STATE["python_cleanup"] = list(io.CLEANUP)
    STATE["IO"] = dict(io.IO)
    STATE["disk"] = disk.report()
    STATE["elapsed_ns_before_result"] = int((time.monotonic() - STARTED) * 1e9)
    STATE["passed"] = STATE["passed"] and not STATE["cleanup_errors"] and not io.CLEANUP
    late = None
    try:
        io.write_json(OUTPUT / "RESULT.json", STATE)
        outputs = support.inventory(OUTPUT, FINAL_DEADLINE, 128 << 20, 256)
        manifest = {"schema": "hepta.minilm.staged-output-manifest.v3",
                    "stage": STAGE, "files": {
                        k: v["pin"] for k, v in outputs["files"].items() if v["kind"] == "file"}}
        io.write_json(OUTPUT / "OUTPUT_MANIFEST.json", manifest)
        need(not io.CLEANUP, "late_output_close_error")
    except BaseException as exc:
        late = {"type": type(exc).__name__, "message": str(exc)}
    summary = {"stage": STAGE, "passed": bool(STATE["passed"] and late is None and not io.CLEANUP),
               "first_error": STATE["first_error"], "late_output_error": late,
               "python_cleanup": list(io.CLEANUP), "commands": len(STATE["commands"]),
               "numeric_forward_calls": 0}
    sys.stdout.write(json.dumps(summary, sort_keys=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()
raise SystemExit(0 if summary["passed"] else 1)
