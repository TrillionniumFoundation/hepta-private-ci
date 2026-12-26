"""Offline-only successor to the retained compressed-WHEEL-tag install failure."""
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
SOURCE = ROOT / "source_v4"
ACQUISITION_SOURCE = ROOT / "source_v3"
FAILED_RESULT_PIN = {"bytes": 380539, "sha256": "61e12817ea9ffe55d2cfdb259a15da72413c2dd0b977b40b84053fff8e4a8bef"}
FAILED_MANIFEST_PIN = {"bytes": 15893, "sha256": "5e116e067341d570fbc8fbe9669ca7ace0746abd8f3d04ecbd6a6503ce1065d6"}
FAILED_STDOUT_PIN = {"bytes": 3226, "sha256": "f4b974f7c94688eb60818bf6b3729ce700c6221546f2d77c34443b37124596ff"}
FAILED_AUTH_PIN = {"bytes": 7219, "sha256": "c8ceeb904fe373116df830ad7fd5c32e30ab5b00371471f764b66e16ce3d3913"}
FAILED_PUBLICATION = "5d5b9f710dfe17ce27ea3bdb44dd91080b530950"
FAILED_H = {"job_id": "1a2b2eb629b-d253-30850", "request_digest": "82374d3ac38bc0140ec1a5478b0156c2411592cd359c80899f850ca83124ce4e", "exit_code": 1, "complete": True, "durable": True, "terminal": True, "stdout_eof": True, "stderr_eof": True}
FAILED_ROOT_REVIEW = {"name": "ROOT_REVIEW.json", "blob": "0316cca17a2c515aaa32ccf9d128d045df3605ae", "bytes": 43631, "sha256": "a2a7f95c4729ea76334ab90459a13cafb686f9c998373343882d0b8f2ed92b0c", "path": "research/ndu_completion_20261219/minilm_english_runtime_deployment_20261222/staged_acquire_install_ranges_v1/actual_acquire_v1/ROOT_REVIEW.json", "ref": "5d5b9f710dfe17ce27ea3bdb44dd91080b530950"}
REDIRECT_OBSERVER_PIN = {"bytes": 11853, "sha256": "5f557f0b90823550536d0dfa924bc806e42f2793114bb708e831e3c1ee986f15"}
CONFIRMED_MODEL_REDIRECT_HOST = "us.aws.cdn.hf.co"
REDIRECT_H = {"job_id": "1a2b3207848-d253-3115d", "request_digest": "541d33a0d62a38a129042800d659910e4ff6c2dee5fe4a545c7c83ef4170d9bd", "exit_code": 0, "complete": True, "durable": True, "terminal": True, "stdout_eof": True, "stderr_eof": True}
REDIRECT_PUBLICATION = "abc6801e88af4717a32e305a45afd9e8b93d56ea"
REDIRECT_STDOUT_PIN = {"bytes": 3821, "sha256": "7fe119b89b063a6e27feef721034b2fe06e0988c660fc196ac194f7d409e42aa"}
REDIRECT_ROOT_REVIEW = {"name": "ROOT_REVIEW.json", "blob": "7688d38d9455496a449a04e8e36b1f3c35e76b90", "bytes": 959, "sha256": "a5597dd2cf2e6801cbd3787675072f86bcf7095d8d320a2fa38680ad11fa7400", "path": "research/ndu_completion_20261219/minilm_english_runtime_deployment_20261222/redirect_observation_v1/actual_v1/ROOT_REVIEW.json", "ref": "abc6801e88af4717a32e305a45afd9e8b93d56ea"}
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
     and sys.argv[2] == "install" and sys.argv[3] == "--auth-sha256",
     "fixed_stage_arguments")
STAGE = sys.argv[2]
AUTH_PATH = ROOT / "transport_v4" / "AUTH.install.json"
auth_raw, auth_pin = boot_read(AUTH_PATH, 1 << 20)
need(auth_pin["sha256"] == sys.argv[4], "approved_auth_complete_sha")
AUTH = json.loads(auth_raw)
need(AUTH["schema"] == "hepta.minilm.continued-deployment-authorization.v1"
     and AUTH["approved"] is True and AUTH["stage"] == STAGE
     and AUTH["source"] == str(SOURCE), "actual_stage_authorization")
freeze_raw, freeze_pin = boot_read(SOURCE / "SOURCE_FREEZE.json", 1 << 20)
need(freeze_pin == AUTH["source_freeze"], "approved_source_freeze")
FREEZE = json.loads(freeze_raw)
need(FREEZE["schema"] == "hepta.minilm.continued-deployment-source-freeze.v1"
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
OUTPUT = ROOT / "install_v4"
EXPECTED_NAMES = (["fetch_%02d" % i for i in range(22, 26)] if STAGE == "acquire" else
    ["bootstrap_private_venv", "offline_install_fixed_wheels",
     "offline_pip_check", "installed_distribution_inventory"])
LIMITS = {"host_seconds": 5400 if STAGE == "acquire" else 900,
          "work_seconds": 5160 if STAGE == "acquire" else 780,
          "final_seconds": 5320 if STAGE == "acquire" else 860,
          "memory_max_bytes": 1 << 30, "cpu_quota_percent": 100,
          "parent_read_bytes": 8 << 30, "parent_read_calls": 200000,
          "parent_write_bytes": 1 << 30, "root_disk_bytes": 2 << 30,
          "free_reserve_bytes": 2 << 30, "disk_sample_records": 640,
          "owner_attempts": len(EXPECTED_NAMES), "network_files": 4 if STAGE == "acquire" else 0,
          "network_payload_bytes": 23513498 if STAGE == "acquire" else 0,
          "network_sentinel_bytes": 47 if STAGE == "acquire" else 0,
           "network_primary_requests": 47 if STAGE == "acquire" else 0,
           "network_http_attempts": 235 if STAGE == "acquire" else 0,
           "network_read_calls": 2048 if STAGE == "acquire" else 0,
          "network_retries": 0, "numeric_forwards": 0}
need(AUTH["output"] == str(OUTPUT) and AUTH["limits"] == LIMITS, "exact_stage_contract")
STATE = {"schema": "hepta.minilm.continued-deployment-result.v1", "stage": STAGE,
         "execution_revision": 4, "previous_install_failure": None,
         "acquisition_source_binding": None,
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
          "network_request_totals": None, "previous_acquisition_failure": None,
          "copied_objects": [], "redirect_observation_binding": None}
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
    need(STAGE == "acquire" and kind == "model" and 22 <= index < 26,
         "only_four_uncompleted_original_model_objects")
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
    raw = prior_file(target, expected, DEADLINE, expected["bytes"], False)
    current = PRIOR_INPUTS[str(target)]
    need(result["wheel_observation"] == {"path": str(target), **current},
         "fresh_ORT_full_file_matches_closed_output")
    STATE["ort_binding"] = {"root": str(root), "H": binding["H"], "publication": binding["publication"],
                            "result_pin": result_pin, "manifest_pin": binding["manifest_pin"],
                            "wheel": {"path": str(target), **current}, "Owner_closed": True}
    return raw


def closed_failed_owner(receipt):
    # Only the one retained failed acquisition has this status. It is not a success.
    return (type(receipt) is dict and receipt.get("started") is True
            and receipt.get("passed") is False and receipt.get("returncode") == 1
            and receipt.get("first_error") == {"type": "RuntimeError", "message": "child_exit_nonzero"}
            and receipt.get("wait_returned") is True and receipt.get("waitpid_ECHILD") is True
            and receipt.get("process_group_absent") is True and receipt.get("cleanup_error") is None
            and receipt.get("eof") == {"stdout": True, "stderr": True}
            and receipt.get("linux_subreaper", {}).get("restored") is True)


def require_original_network_complete(kind, index, target, expected, value):
    cap = expected["bytes"]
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
    need(value["sha256"] == expected["sha256"], "original_response_whole_sha")


def consume_failed_acquisition(resolved, model):
    binding = AUTH["previous_failed_acquisition"]
    H = binding["H"]
    need(binding["accepted_by_Root"] is True and H == FAILED_H
         and binding["publication"] == FAILED_PUBLICATION,
         "exact_normal_published_failed_H_not_success")
    review = binding["Root_review"]
    need(review == FAILED_ROOT_REVIEW, "fixed_normal_failed_Root_review_identity")
    need(binding["result_pin"] == FAILED_RESULT_PIN
         and binding["manifest_pin"] == FAILED_MANIFEST_PIN,
         "one_fixed_original_failed_stage")
    old_output = ROOT / "acquire_v2"
    manifest = json.loads(prior_file(old_output / "OUTPUT_MANIFEST.json",
                                    binding["manifest_pin"], DEADLINE, 65536, True))
    expected_names = {"RESULT.json", "RESOLVED_INPUTS.json"}
    for index in range(1, 23):
        expected_names.add("jobs/%02d.json" % index)
        for suffix in ("argv.json", "stdin.bin", "stdout.bin", "stderr.bin", "receipt.json"):
            expected_names.add("commands/fetch_%02d.%s" % (index, suffix))
    need(manifest["schema"] == "hepta.minilm.staged-output-manifest.v3"
         and manifest["stage"] == "acquire" and set(manifest["files"]) == expected_names,
         "full_fixed_failed_output_member_set")
    for name, pin in sorted(manifest["files"].items()):
        prior_file(old_output / io.safe_relative(name), pin, DEADLINE)
    need(manifest["files"]["RESULT.json"] == binding["result_pin"],
         "failed_manifest_result_join")
    result = json.loads(prior_file(old_output / "RESULT.json", binding["result_pin"],
                                   DEADLINE, 32 << 20, True))
    legacy_freeze, legacy_pin, _ = support.read_json(
        SOURCE / "FAILED_STAGE_SOURCE_FREEZE.json", DEADLINE, 65536)
    need(result["schema"] == "hepta.minilm.staged-deployment-result.v3"
         and result["stage"] == "acquire" and result["passed"] is False
         and result["first_error"] == {
             "type": "RuntimeError", "message": "owned_command_failed:fetch_22"}
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["source_freeze"] == legacy_pin
         and result["source_before"] == result["source_after"] == legacy_freeze["files"]
         and result["ABI_before"] == result["ABI_after"] == STATE["ABI_before"]
         and result["bootstrap_before"] == result["bootstrap_after"] == STATE["bootstrap_before"]
         and result["resolve_inputs_before"] == result["resolve_inputs_after"] ==
             STATE["resolve_inputs_before"]
         and result["prior_inputs_before"] == result["prior_inputs_after"]
         and result["owner_runtime_before"] == result["owner_runtime_after"] ==
             STATE["owner_runtime_before"]
         and result["ort_binding"] == STATE["ort_binding"]
         and result["numeric_forward_calls"] == result["inference_library_imports"] ==
             result["training_calls"] == result["retries"] == 0
         and result["new_numeric_epoch_admitted"] is False
         and result["phases"] == {"admission": "complete"}
         and result["auth_pin"] == FAILED_AUTH_PIN,
         "fixed_failed_stage_input_and_error_closure")
    for name, pin in sorted(legacy_freeze["files"].items()):
        prior_file(ROOT / "source_v2" / io.safe_relative(name), pin, DEADLINE)
    prior_file(ROOT / "source_v2" / "SOURCE_FREEZE.json", legacy_pin, DEADLINE)
    prior_file(ROOT / "transport_v2/AUTH.acquire.json", FAILED_AUTH_PIN, DEADLINE, 1 << 20)
    need([row["name"] for row in result["commands"]] ==
         ["fetch_%02d" % index for index in range(1, 23)]
         and [row["index"] for row in result["acquisitions"]] == list(range(1, 23)),
         "twenty_two_actual_old_attempts_no_invented_tail")
    for index, command in enumerate(result["commands"], 1):
        name = "commands/fetch_%02d.receipt.json" % index
        receipt = json.loads(prior_file(old_output / name, manifest["files"][name],
                                       DEADLINE, 2 << 20, True))
        need(command["receipt_pin"] == manifest["files"][name] and command["receipt"] == receipt,
             "whole_original_receipt_join")
        need(owner_closed(receipt) if index < 22 else closed_failed_owner(receipt),
             "successful_prefix_and_failed_final_closure")
        argv_name = "commands/fetch_%02d.argv.json" % index
        argv = json.loads(prior_file(old_output / argv_name, manifest["files"][argv_name],
                                    DEADLINE, 65536, True))
        original_argv = ["/usr/bin/python3.14", "-I", "-S", "-B",
                         str(ROOT / "source_v2/deploy_network.py"),
                         str(old_output / ("jobs/%02d.json" % index)),
                         manifest["files"]["jobs/%02d.json" % index]["sha256"]]
        need(argv["argv"] == command["argv"] == receipt["argv"] == original_argv
             and argv["cwd"] == str(ROOT / "source_v2"),
             "original_argv_receipt_command_job_join")
        empty = {"bytes": 0, "sha256": sha256(b"").hexdigest()}
        need(manifest["files"]["commands/fetch_%02d.stdin.bin" % index] == empty
             and argv["stdin_bytes"] == 0 and argv["stdin_sha256"] == empty["sha256"],
             "original_fetch_has_no_input_body")
        for stream in ("stdout", "stderr"):
            observed = manifest["files"]["commands/fetch_%02d.%s.bin" % (index, stream)]
            need(receipt["observed_bytes"][stream] == receipt["retained_log_bytes"][stream] ==
                 observed["bytes"] and receipt["observed_sha256"][stream] == observed["sha256"],
                 "original_full_stream_receipt_manifest_join")
    chosen = {}
    copied = result["copied_ORT"]
    ort_path = ROOT / "wheelhouse_v1" / resolved[0]["filename"]
    need(copied["path"] == str(ort_path) and copied["pin"] == ORT_PIN,
         "old_complete_ORT_copy_binding")
    prior_file(ort_path, ORT_PIN, DEADLINE, 32 << 20)
    need(PRIOR_INPUTS[str(ort_path)] == {key: copied[key] for key in ("pin", "metadata")},
         "old_ORT_copy_live_identity")
    chosen["wheelhouse_v2/" + resolved[0]["filename"]] = {
        "old_path": str(ort_path), **PRIOR_INPUTS[str(ort_path)], "origin": "copied_ORT"}
    models = sorted(model["files"].items())
    for index, row in enumerate(result["acquisitions"][:21], 1):
        kind = "wheel" if index < 20 else "model"
        selected = resolved[index] if index < 20 else models[index - 20][1]
        relative = ("wheelhouse_v1/" + selected["filename"] if index < 20 else
                    "model_v1/" + models[index - 20][0])
        destination = relative.replace("wheelhouse_v1/", "wheelhouse_v2/", 1).replace(
            "model_v1/", "model_v2/", 1)
        pin = {key: selected[key] for key in ("bytes", "sha256")}
        path = ROOT / relative
        need(row["kind"] == kind and row["index"] == index and row["path"] == str(path)
             and row["expected"] == row["actual"] == pin and row["complete"] is True
             and row["prefix"] is None, "complete_old_fixed_object")
        stdout_name = "commands/fetch_%02d.stdout.bin" % index
        network = json.loads(prior_file(old_output / stdout_name,
                                       manifest["files"][stdout_name], DEADLINE, 65536, True))
        need(network == row["network"], "original_child_response_join")
        require_original_network_complete(kind, index, path, pin, network)
        job_name = "jobs/%02d.json" % index
        job = json.loads(prior_file(old_output / job_name, manifest["files"][job_name],
                                   DEADLINE, 65536, True))
        need(row["job_pin"] == manifest["files"][job_name]
             and job["kind"] == kind and job["index"] == index
             and job["url"] == selected["url"] and job["output"] == str(path)
             and job["bytes"] == job["byte_cap"] == pin["bytes"]
             and job["sha256"] == pin["sha256"], "original_fixed_job_join")
        prior_file(path, pin, DEADLINE, 32 << 20)
        need(PRIOR_INPUTS[str(path)] == {"pin": pin, "metadata": row["metadata"]},
             "old_complete_object_fresh_identity")
        chosen[destination] = {"old_path": str(path), **PRIOR_INPUTS[str(path)],
                               "origin": "old_successful_fetch", "index": index}
    need(len(chosen) == 22 and sum(row["pin"]["bytes"] for row in chosen.values()) == 49701002,
         "fixed_reusable_full_object_set")
    failed_stdout_name = "commands/fetch_22.stdout.bin"
    need(manifest["files"][failed_stdout_name] == FAILED_STDOUT_PIN,
         "exact_original_protocol_failure_stdout")
    child = json.loads(prior_file(old_output / failed_stdout_name, FAILED_STDOUT_PIN,
                                 DEADLINE, 65536, True))
    failed = result["acquisitions"][-1]
    original_path = ROOT / "model_v1/onnx/model_quint8_avx2.onnx"
    expected = {key: model["files"]["onnx/model_quint8_avx2.onnx"][key]
                for key in ("bytes", "sha256")}
    empty = {"bytes": 0, "sha256": sha256(b"").hexdigest()}
    need(failed["kind"] == "model" and failed["index"] == 22
         and failed["path"] == str(original_path) and failed["expected"] == expected
         and failed["complete"] is False and failed["network"] is None
         and failed["prefix"]["not_accepted"] is True and failed["prefix"]["pin"] == empty,
         "preserved_zero_byte_failed_prefix_is_not_reusable")
    prior_file(original_path, empty, DEADLINE, 0)
    need(PRIOR_INPUTS[str(original_path)] ==
         {key: failed["prefix"][key] for key in ("pin", "metadata")},
         "failed_empty_prefix_fresh_identity")
    need(child["schema"] == "hepta.minilm.remaining-acquisition-result.v2"
         and child["complete"] is False and child["error"] == {
             "type": "RuntimeError", "rule": "fixed_https_origin"}
         and child["kind"] == "model" and child["index"] == 22
         and child["output"] == str(original_path) and not child["cleanup_errors"]
         and child["http_open_attempts"] == child["request_attempts"] == 1
         and child["network_read_calls"] == child["bytes"] == child["received_bytes"] ==
             child["completed_segments"] == child["redirects_followed"] == child["retries"] == 0
         and child["sha256"] == empty["sha256"]
         and len(child["segments"]) == 1
         and child["segments"][0]["redirects"] == [[302, None, None, None, True]],
         "actual_first302_rejected_before_any_body")
    failed_job = json.loads(prior_file(old_output / "jobs/22.json",
        manifest["files"]["jobs/22.json"], DEADLINE, 65536, True))
    need(failed["job_pin"] == manifest["files"]["jobs/22.json"]
         and failed_job["kind"] == "model" and failed_job["index"] == 22
         and failed_job["url"] == model["files"]["onnx/model_quint8_avx2.onnx"]["url"]
         and failed_job["output"] == str(original_path)
         and failed_job["bytes"] == failed_job["byte_cap"] == expected["bytes"]
         and failed_job["sha256"] == expected["sha256"], "fixed_failed_model_job")
    network = [row["network"] for row in result["acquisitions"][:21]]
    old_work = {"primary_requests": sum(x["request_attempts"] for x in network),
                "http_open_attempts": sum(x["http_open_attempts"] for x in network),
                "redirect_followups": sum(x["redirects_followed"] for x in network),
                "body_bytes": sum(x["received_bytes"] for x in network),
                "read_calls": sum(x["network_read_calls"] for x in network)}
    need(old_work == {"primary_requests": 79, "http_open_attempts": 81,
                     "redirect_followups": 2, "body_bytes": 32603471, "read_calls": 589},
         "actual_success_prefix_work_not_new_work")
    STATE["previous_acquisition_failure"] = {
        "H": H, "publication": binding["publication"], "Root_review": review,
        "result_pin": binding["result_pin"], "manifest_pin": binding["manifest_pin"],
        "old_attempts": 22, "old_complete_indices": list(range(1, 22)),
        "failed_index": 22, "failed_child_stdout_pin": FAILED_STDOUT_PIN,
        "first_error": result["first_error"], "passed": False,
        "reusable_objects": chosen, "preserved_empty_prefix": {
            "path": str(original_path), **PRIOR_INPUTS[str(original_path)]},
        "completed_prefix_work": old_work, "failed_attempt_body_bytes": 0,
        "failed_attempt_http_opens": 1, "complete_failure_record": True}
    return chosen


def consume_redirect_observation(model):
    binding = AUTH["redirect_observation"]
    prior_H(binding, "fixed_original_URL_redirect_observation")
    need(binding["H"]["stdout_eof"] is True and binding["H"]["stderr_eof"] is True,
         "actual_redirect_H_dual_EOF")
    need(binding["H"] == REDIRECT_H and binding["publication"] == REDIRECT_PUBLICATION
         and binding["stdout_pin"] == REDIRECT_STDOUT_PIN
         and binding["Root_review"] == REDIRECT_ROOT_REVIEW,
         "one_actual_published_redirect_observation")
    path = ACQUISITION_SOURCE / "REDIRECT_OBSERVATION.json"
    need(binding["path"] == str(path), "one_fixed_redacted_observation_input")
    observed = json.loads(prior_file(path, binding["stdout_pin"], DEADLINE, 16384, True))
    original = model["files"]["onnx/model_quint8_avx2.onnx"]["url"]
    need(observed["schema"] == "hepta.minilm.fixed-redirect-observation.v1"
         and observed["complete"] is True and observed["first_error"] is None
         and not observed["cleanup_errors"] and observed["fixed_url"] == original
         and observed["request_method"] == "GET" and observed["range"] == "bytes=0-524287"
         and observed["request_attempts"] == observed["status_line_attempts"] ==
             observed["location_count"] == 1 and observed["response_status"] == 302
         and observed["response_closed"] is True and observed["connection_closed"] is True
         and observed["parser_limits_restored"] is True and observed["default_https_verified"] is True
         and observed["redirect_followups"] == observed["body_read_calls"] ==
             observed["application_body_bytes"] == observed["file_writes"] ==
             observed["installations"] == observed["numeric_forwards"] == observed["retries"] == 0
         and observed["download_authorized"] is False
         and observed["inputs_before"] == observed["inputs_after"]
         and len(observed["inputs_before"]) == 5,
         "completed_metadata_observation_only")
    observer_source = ("/home/qian-qi/.cache/ndu-minilm-redirect-observation-282018167c22-v1/"
                       "source_v1/observe_redirect.py")
    need(observed["inputs_before"][observer_source]["pin"] == REDIRECT_OBSERVER_PIN
         and observed["inputs_before"]["/usr/bin/python3.14"]["pin"] == AUTH["python_pin"],
         "actual_observation_source_interpreter")
    origin = observed["location"]
    need(binding["source_pin"] == REDIRECT_OBSERVER_PIN
         and binding["selected_exact_host"] == CONFIRMED_MODEL_REDIRECT_HOST
         and type(CONFIRMED_MODEL_REDIRECT_HOST) is str and CONFIRMED_MODEL_REDIRECT_HOST
         and origin["scheme"] == "https" and origin["hostname"] == CONFIRMED_MODEL_REDIRECT_HOST
         and origin["port"] in (None, 443) and origin["effective_port"] == 443
         and origin["userinfo_present"] is False and origin["username_present"] is False
         and origin["password_present"] is False and origin["fragment_present"] is False
         and origin["fragment_delimiter_present"] is False and origin["relative_location"] is False
         and origin["download_authorized"] is False,
         "new_frozen_exact_origin_requires_real_observation")
    STATE["redirect_observation_binding"] = {
        "H": binding["H"], "publication": binding["publication"],
        "Root_review": binding["Root_review"],
        "stdout_pin": binding["stdout_pin"], "path": str(path),
        "source_pin": REDIRECT_OBSERVER_PIN, "observed_origin": origin,
        "frozen_host": CONFIRMED_MODEL_REDIRECT_HOST, "prior_failed_target_known": False}


def expected_artifacts(resolved, model, model_pin):
    files = {"wheelhouse_v2/" + row["filename"]: {"bytes": row["bytes"], "sha256": row["sha256"]}
             for row in resolved}
    files.update({"model_v2/" + name: {"bytes": row["bytes"], "sha256": row["sha256"]}
                  for name, row in model["files"].items()})
    files["model_v2/source.json"] = model_pin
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


def consume_acquisition_source():
    frozen, pin, _ = support.read_json(SOURCE / "ACQUISITION_SOURCE_FREEZE.json",
                                       DEADLINE, 65536)
    need(pin == {"bytes": 2594, "sha256":
         "0490be6e672eb3286bf37e704c52ab329d500c78ff614d1d8822319f6288b6ae"}
         and frozen["schema"] == "hepta.minilm.continued-deployment-source-freeze.v1"
         and frozen["source"] == str(ACQUISITION_SOURCE)
         and len(frozen["files"]) == 17, "exact_original_acquisition_source_freeze")
    prior_file(ACQUISITION_SOURCE / "SOURCE_FREEZE.json", pin, DEADLINE, 65536)
    for name, expected in sorted(frozen["files"].items()):
        need(name and "/" not in name and "\\" not in name and name not in (".", ".."),
             "original_acquisition_source_basename")
        prior_file(ACQUISITION_SOURCE / name, expected, DEADLINE, 1 << 20)
    binding = {"source": str(ACQUISITION_SOURCE), "freeze_pin": pin,
               "files": frozen["files"], "complete": True}
    STATE["acquisition_source_binding"] = binding
    return binding


def consume_failed_install(expected):
    frozen, _, _ = support.read_json(SOURCE / "FAILED_INSTALL_BINDING.json",
                                     DEADLINE, 16384)
    binding = AUTH["previous_install_failure"]
    need(binding == frozen and binding["schema"] == "hepta.minilm.retained-install-failure.v1"
         and binding["accepted_by_Root"] is True
         and binding["H"]["job_id"] == "1a2b36e2c91-d253-320bf"
         and binding["H"]["request_digest"] ==
             "2dcb9e8b9a33da150a98abed26f12357f0febc65306a150bb177e9ef84885d96"
         and binding["H"]["exit_code"] == 1
         and all(binding["H"][k] is True for k in
                 ("complete", "durable", "terminal", "stdout_eof", "stderr_eof"))
         and binding["H"]["cancelled"] is False and binding["H"]["timed_out"] is False
         and binding["publication"] == "18012fbb5b1c56f82fcef99283df4b85ab7e8217",
         "retained_closed_H1_is_not_install_success")
    root = ROOT / "install_v3"
    old_auth_path = ROOT / "transport_v3/AUTH.install.json"
    need(binding["output"] == str(root) and binding["authorization"] == str(old_auth_path),
         "fixed_failed_install_paths")
    manifest = json.loads(prior_file(root / "OUTPUT_MANIFEST.json",
        binding["manifest_pin"], DEADLINE, 65536, True))
    need(manifest == {"schema": "hepta.minilm.continued-output-manifest.v1",
                      "stage": "install", "files": {
                          "RESULT.json": binding["result_pin"],
                          "RESOLVED_INPUTS.json": binding["resolved_inputs_pin"]}},
         "exact_two_member_failed_install_manifest")
    prior_file(root / "RESOLVED_INPUTS.json", binding["resolved_inputs_pin"], DEADLINE, 65536)
    previous = json.loads(prior_file(root / "RESULT.json", binding["result_pin"],
                                    DEADLINE, 2 << 20, True))
    old_auth = json.loads(prior_file(old_auth_path, binding["auth_pin"], DEADLINE, 65536, True))
    inherited = ("python_pin", "abi", "bootstrap_roots", "original_Owner", "limits",
                 "resolution", "ort_acquisition", "bootstrap_actual_reference",
                 "previous_failed_acquisition", "redirect_observation", "continuation_acquisition")
    need(old_auth["schema"] == AUTH["schema"] and old_auth["approved"] is True
         and old_auth["stage"] == "install" and old_auth["source"] == str(ACQUISITION_SOURCE)
         and old_auth["output"] == str(root)
         and old_auth["source_freeze"] == binding["acquisition_source_freeze"]
         and all(old_auth[k] == AUTH[k] for k in inherited),
         "same_original_acquisition_ABI_bootstrap_authority_and_limits")
    original = STATE["acquisition_source_binding"]
    need(previous["schema"] == STATE["schema"] and previous["stage"] == "install"
         and previous["passed"] is False and previous["first_error"] == binding["first_error"]
         and previous["auth_pin"] == binding["auth_pin"]
         and previous["commands"] == [] and previous["installed"] is None
         and previous["phases"] == {"acquisition_inputs": "complete", "admission": "complete"}
         and not previous["cleanup_errors"] and not previous["python_cleanup"]
         and previous["source_freeze"] == original["freeze_pin"] ==
             binding["acquisition_source_freeze"]
         and previous["source_before"] == previous["source_after"] == original["files"]
         and previous["numeric_forward_calls"] == previous["inference_library_imports"] ==
             previous["training_calls"] == previous["retries"] == 0
         and previous["new_numeric_epoch_admitted"] is False
         and previous["artifacts_after"] is None,
         "exact_zero_Owner_tag_failure_not_a_partial_install")
    for field in ("ABI", "bootstrap", "resolve_inputs", "owner_runtime"):
        need(previous[field + "_before"] == previous[field + "_after"] ==
             STATE[field + "_before"], "failed_install_original_context:" + field)
    for field in ("resolved_inputs", "resolved_inputs_pin", "ort_binding",
                  "previous_acquisition_failure", "redirect_observation_binding",
                  "acquisition_binding"):
        need(previous[field] == STATE[field], "failed_install_original_binding:" + field)
    need(previous["prior_inputs_before"] == previous["prior_inputs_after"]
         and all(PRIOR_INPUTS.get(path) == item
                 for path, item in previous["prior_inputs_before"].items()),
         "failed_install_complete_prior_set_reverified")
    need(previous["artifacts_before"] == STATE["artifacts_before"]
         and set(previous["artifacts_before"]) == set(expected),
         "same_twenty_seven_objects_freshly_rehashed")
    checked = previous["wheel_checks"]
    need(checked["actual_metadata"] is None and len(checked["archives"]) == 20
         and checked["entries"] == 3559
         and checked["uncompressed_bytes"] == checked["expanded_read_bytes"] == 164001087,
         "old_twenty_archive_integrity_complete_metadata_gate_incomplete")
    for row, selected in zip(checked["archives"], STATE["resolved_inputs"]["wheels"]):
        relative = "wheelhouse_v2/" + selected["filename"]
        need(row["path"] == str(ROOT / relative) and row["bootstrap"] is False
             and row["complete"] is True and row["expected"] == row["actual"] == expected[relative]
             and row["stamp"] == STATE["artifacts_before"][relative]["metadata"],
             "old_wheel_archive_identity")
    need(not os.path.lexists(ROOT / "venv_v1"), "failed_install_venv_still_absent_live")
    STATE["previous_install_failure"] = {
        "H": binding["H"], "publication": binding["publication"],
        "Root_review": binding["Root_review"], "result_pin": binding["result_pin"],
        "manifest_pin": binding["manifest_pin"], "auth_pin": binding["auth_pin"],
        "first_error": previous["first_error"], "passed": False, "commands": 0,
        "old_artifacts_after": None, "fresh_artifacts_reverified": 27,
        "old_venv_absence_not_inferred": True, "current_venv_absent": True,
        "complete_evidence_binding": True}
    STATE["phases"]["retained_install_failure"] = "complete"


def consume_acquired(resolved, expected):
    acquisition_source = consume_acquisition_source()
    binding = AUTH["continuation_acquisition"]
    need(binding["H"]["stdout_eof"] is True and binding["H"]["stderr_eof"] is True,
         "actual_continuation_H_dual_EOF")
    root = ROOT / "acquire_v3"
    manifest = complete_prior_outputs(binding, root, root / "OUTPUT_MANIFEST.json",
                                     "hepta.minilm.continued-output-manifest.v1", DEADLINE)
    need(manifest["stage"] == "acquire", "continuation_acquisition_stage")
    result_pin, inputs_pin = manifest["files"]["RESULT.json"], manifest["files"]["ACQUIRED_INPUTS.json"]
    need(result_pin == binding["result_pin"] and inputs_pin == binding["acquired_inputs_pin"],
         "explicit_continuation_result_and_inventory")
    result = json.loads(prior_file(root / "RESULT.json", result_pin, DEADLINE, 32 << 20, True))
    inputs = json.loads(prior_file(root / "ACQUIRED_INPUTS.json", inputs_pin, DEADLINE, 2 << 20, True))
    need(result["schema"] == STATE["schema"] and result["stage"] == "acquire"
         and result["passed"] is True and result["first_error"] is None
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["source_freeze"] == acquisition_source["freeze_pin"]
         and result["source_before"] == result["source_after"] == acquisition_source["files"]
         and result["ABI_before"] == result["ABI_after"] == STATE["ABI_before"]
         and result["bootstrap_before"] == result["bootstrap_after"] == STATE["bootstrap_before"]
         and result["resolve_inputs_before"] == result["resolve_inputs_after"] ==
             STATE["resolve_inputs_before"]
         and result["prior_inputs_before"] == result["prior_inputs_after"]
         and result["owner_runtime_before"] == result["owner_runtime_after"] ==
             STATE["owner_runtime_before"]
         and result["ort_binding"] == STATE["ort_binding"]
         and result["previous_acquisition_failure"] == STATE["previous_acquisition_failure"]
         and result["redirect_observation_binding"] == STATE["redirect_observation_binding"]
         and all(result["phases"].get(k) == "complete" for k in ("admission", "acquisition", "after"))
         and result["numeric_forward_calls"] == result["inference_library_imports"] ==
             result["training_calls"] == result["retries"] == 0
         and result["new_numeric_epoch_admitted"] is False, "closed_four_fetch_continuation")
    need([x["name"] for x in result["commands"]] == ["fetch_%02d" % i for i in range(22, 26)]
         and all(owner_closed(x["receipt"]) for x in result["commands"])
         and [x["index"] for x in result["acquisitions"]] == list(range(22, 26))
         and all(x["complete"] is True for x in result["acquisitions"]),
         "only_four_current_closed_acquisition_Owners")
    for index, command in zip(range(22, 26), result["commands"]):
        name = "commands/fetch_%02d.receipt.json" % index
        receipt = json.loads(prior_file(root / name, manifest["files"][name],
                                       DEADLINE, 2 << 20, True))
        need(command["receipt"] == receipt and command["receipt_pin"] == manifest["files"][name]
             and owner_closed(receipt), "actual_continuation_receipt_join")
    totals = result["network_request_totals"]
    need(totals["primary_requests"] == 47 and totals["body_bytes"] == 23513498
         and totals["http_open_attempts"] == 47 + totals["redirect_followups"] <= 235
         and 0 < totals["read_calls"] <= 2048, "finite_four_completed_acquisition_requests")
    reuse = STATE["previous_acquisition_failure"]["reusable_objects"]
    copied = result["copied_objects"]
    need(len(copied) == 22 and {row["relative"] for row in copied} == set(reuse),
         "twenty_two_current_copies_are_separate_from_new_Owners")
    for row in copied:
        saved = reuse[row["relative"]]
        need(row["complete"] is True and row["source"] == saved
             and row["path"] == str(ROOT / row["relative"])
             and row["actual"]["pin"] == saved["pin"]
             and row["actual"] == result["artifacts_after"][row["relative"]],
             "copied_object_original_and_current_identity")
    need(inputs["schema"] == "hepta.minilm.continued-acquired-inputs.v1"
         and inputs["root"] == str(ROOT) and inputs["complete"] is True
         and inputs["files"] == result["artifacts_after"]
         and set(inputs["files"]) == set(expected)
         and {k: v["pin"] for k, v in inputs["files"].items()} == expected
         and inputs["resolved_inputs_pin"] == STATE["resolved_inputs_pin"]
         and inputs["ort_binding"] == STATE["ort_binding"]
         and inputs["previous_acquisition_failure"] == STATE["previous_acquisition_failure"]
         and inputs["redirect_observation_binding"] == STATE["redirect_observation_binding"]
         and inputs["reused_objects"] == copied
         and inputs["network_indices"] == list(range(22, 26)),
         "all_twenty_seven_original_artifact_pins_and_history")
    current = artifact_snapshot(expected, DEADLINE, inputs["files"])
    STATE["artifacts_before"] = current
    STATE["acquisition_binding"] = {
        "H": binding["H"], "publication": binding["publication"],
        "result_pin": result_pin, "manifest_pin": binding["manifest_pin"],
        "acquired_inputs_pin": inputs_pin, "closed_Owners": 4,
        "network_indices": list(range(22, 26)), "reused_objects": 22,
        "previous_failed_H": STATE["previous_acquisition_failure"]["H"], "complete": True}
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


def copy_reused_objects(chosen):
    # Every selected old object has already passed full set/hash/metadata admission.
    for relative, before in sorted(chosen.items()):
        destination = ROOT / io.safe_relative(relative)
        row = {"relative": relative, "path": str(destination), "source": before,
               "attempted": True, "complete": False, "actual": None, "prefix": None}
        STATE["copied_objects"].append(row)
        primary = None
        try:
            raw = prior_file(Path(before["old_path"]), before["pin"], DEADLINE, 32 << 20, True)
            need(PRIOR_INPUTS[before["old_path"]] ==
                 {key: before[key] for key in ("pin", "metadata")}, "reused_input_before_copy")
            io.write_new(destination, raw)
            pin, _, metadata = io.read_file(destination, DEADLINE, 32 << 20)
            need(pin == before["pin"], "create_only_reused_object_full_readback")
            row["actual"] = {"pin": pin, "metadata": metadata}
            row["complete"] = True
            if before["origin"] == "copied_ORT":
                STATE["copied_ORT"] = {"path": str(destination), **row["actual"]}
        except BaseException as error:
            primary = error
            raise
        finally:
            if not row["complete"] and destination.exists():
                if io.CLEANUP:
                    row["prefix"] = {"not_accepted": True, "not_hashed_close_error": True}
                else:
                    try:
                        pin, _, metadata = io.read_file(destination, FINAL_DEADLINE, 32 << 20)
                        row["prefix"] = {"pin": pin, "metadata": metadata, "not_accepted": True}
                    except BaseException as error:
                        STATE["cleanup_errors"].append({"role": "reused_copy_prefix",
                            "path": str(destination), "type": type(error).__name__, "message": str(error)})
                        if primary is None:
                            raise


def acquire_only(resolved, model, model_pin, chosen):
    for directory in ("wheelhouse_v2", "model_v2", "model_v2/1_Pooling", "model_v2/onnx"):
        support.fresh(ROOT / directory)
    copy_reused_objects(chosen)
    for index, (name, row) in enumerate(sorted(model["files"].items()), 20):
        if index >= 22:
            fetch("model", index, row["url"], ROOT / "model_v2" / name,
                  {"bytes": row["bytes"], "sha256": row["sha256"]}, transfer_seconds(row["bytes"]))
    io.write_new(ROOT / "model_v2/source.json", io.raw_file(SOURCE / "MODEL_SOURCE.json", DEADLINE))
    expected = expected_artifacts(resolved, model, model_pin)
    observed = artifact_snapshot(expected, DEADLINE)
    need(len(STATE["copied_objects"]) == 22, "twenty_two_preserved_object_copies")
    for row in STATE["copied_objects"]:
        need(row["complete"] is True and observed[row["relative"]] == row["actual"],
             "all_copied_artifacts_after_exact")
    for row in STATE["acquisitions"]:
        relative = Path(row["path"]).relative_to(ROOT).as_posix()
        need(observed[relative] == {"pin": row["actual"], "metadata": row["metadata"]},
             "all_four_new_downloads_after_exact")
    STATE["artifacts_after"] = observed
    network = [row["network"] for row in STATE["acquisitions"]]
    totals = {"primary_requests": sum(row["request_attempts"] for row in network),
              "http_open_attempts": sum(row["http_open_attempts"] for row in network),
              "redirect_followups": sum(row["redirects_followed"] for row in network),
              "body_bytes": sum(row["received_bytes"] for row in network),
              "read_calls": sum(row["network_read_calls"] for row in network)}
    STATE["network_request_totals"] = totals
    need(totals["primary_requests"] == 47 and totals["body_bytes"] == 23513498
         and totals["http_open_attempts"] == 47 + totals["redirect_followups"] <= 235
         and 0 < totals["read_calls"] <= 2048, "fixed_four_completed_acquisition_totals")
    io.write_json(OUTPUT / "ACQUIRED_INPUTS.json", {
        "schema": "hepta.minilm.continued-acquired-inputs.v1", "root": str(ROOT),
        "complete": True, "files": observed, "network_indices": list(range(22, 26)),
        "resolved_inputs_pin": STATE["resolved_inputs_pin"], "ort_binding": STATE["ort_binding"],
        "previous_acquisition_failure": STATE["previous_acquisition_failure"],
        "redirect_observation_binding": STATE["redirect_observation_binding"],
        "reused_objects": STATE["copied_objects"]})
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
    consume_ort(resolved)
    chosen = consume_failed_acquisition(resolved, model)
    consume_redirect_observation(model)
    disk.admit(DEADLINE)
    STATE["phases"]["admission"] = "complete"
    if STAGE == "acquire":
        acquire_only(resolved, model, model_pin, chosen)
    else:
        expected = expected_artifacts(resolved, model, model_pin)
        consume_acquired(resolved, expected)
        consume_failed_install(expected)
        wheels.verify_all(resolved, ROOT / "wheelhouse_v2", graph, DEADLINE, STATE["wheel_checks"])
        pip = STATE["bootstrap_before"]["selected_pip"]
        pip_record = wheels.inspect_archive(Path(pip["path"]), pip["pin"], DEADLINE,
                                           STATE["wheel_checks"], bootstrap=True)
        wheels.verify_bootstrap(pip_record, pip["version"], STATE["wheel_checks"])
        io.write_json(OUTPUT / "WHEEL_CHECKS.json", STATE["wheel_checks"])
        STATE["phases"]["wheel_metadata"] = "complete"
        need(support.bootstrap_inventory(ABI, AUTH["bootstrap_roots"], DEADLINE)
             == STATE["bootstrap_before"], "bootstrap_immediately_before_use")
        venv = ROOT / "venv_v1"
        need(not os.path.lexists(venv), "new_private_venv_only")
        invoke("bootstrap_private_venv", [sys.executable, "-I", "-S", "-B", "-m", "venv",
               "--copies", "--without-scm-ignore-files", str(venv)],
               120, stdout_cap=1 << 20, stderr_cap=4 << 20)
        python = venv / "bin" / "python"
        need(io.file_identity(python, DEADLINE, 32 << 20) == AUTH["python_pin"],
             "exact_private_interpreter_copy")
        invoke("offline_install_fixed_wheels", [str(python), "-I", "-B", "-m", "pip",
               "--isolated", "--disable-pip-version-check", "install", "--no-index",
               "--no-cache-dir", "--find-links", str(ROOT / "wheelhouse_v2"), "--no-deps",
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
    if STATE["artifacts_before"] is not None and STATE["artifacts_after"] is None:
        try:
            fixed = {name: item["pin"] for name, item in STATE["artifacts_before"].items()}
            STATE["artifacts_after"] = artifact_snapshot(fixed, FINAL_DEADLINE,
                                                        STATE["artifacts_before"])
        except BaseException as exc:
            STATE["cleanup_errors"].append({"role": "artifact_failure_after",
                "type": type(exc).__name__, "message": str(exc)})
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
        manifest = {"schema": "hepta.minilm.continued-output-manifest.v1",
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
