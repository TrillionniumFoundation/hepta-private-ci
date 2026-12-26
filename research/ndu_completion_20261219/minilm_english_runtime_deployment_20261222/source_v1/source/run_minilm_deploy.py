"""Resolve and deploy only the fixed English MiniLM inputs; no numerical forward."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1")
SOURCE = ROOT / "source_v1"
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
     and sys.argv[2] in ("resolve", "deploy") and sys.argv[3] == "--auth-sha256",
     "fixed_stage_arguments")
STAGE = sys.argv[2]
AUTH_PATH = ROOT / "transport_v1" / ("AUTH." + STAGE + ".json")
auth_raw, auth_pin = boot_read(AUTH_PATH, 1 << 20)
need(auth_pin["sha256"] == sys.argv[4], "approved_auth_complete_sha")
AUTH = json.loads(auth_raw)
need(AUTH["schema"] == "hepta.minilm.deployment-authorization.v1"
     and AUTH["approved"] is True and AUTH["stage"] == STAGE
     and AUTH["source"] == str(SOURCE), "actual_stage_authorization")
freeze_raw, freeze_pin = boot_read(SOURCE / "SOURCE_FREEZE.json", 1 << 20)
need(freeze_pin == AUTH["source_freeze"], "approved_source_freeze")
FREEZE = json.loads(freeze_raw)
need(FREEZE["schema"] == "hepta.minilm.deployment-source-freeze.v1"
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
DEADLINE = STARTED + (240 if STAGE == "resolve" else 780)
FINAL_DEADLINE = STARTED + (280 if STAGE == "resolve" else 860)
OUTPUT = ROOT / (STAGE + "_v1")
STATE = {"schema": "hepta.minilm.bounded-deployment-result.v1", "stage": STAGE,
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
         "global_writer_absence_proven": False, "new_numeric_epoch_admitted": False}
RESOLUTION_MANIFEST = None
disk = support.Disk()
ENV = {"PATH": "/usr/bin:/bin", "HOME": str(OUTPUT / "home"),
       "TMPDIR": str(OUTPUT / "tmp"), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
       "TZ": "UTC", "PYTHONDONTWRITEBYTECODE": "1", "PIP_CONFIG_FILE": "/dev/null",
       "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_CACHE_DIR": "1",
       "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
       "TOKENIZERS_PARALLELISM": "false", "OMP_NUM_THREADS": "1",
       "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OMP_THREAD_LIMIT": "1"}

def invoke(name, argv, seconds, *, stdin=b"", stdout_cap=65536, stderr_cap=1 << 20):
    need(len(STATE["commands"]) < (20 if STAGE == "resolve" else 30), "fixed_owner_count_cap")
    record = {"name": name, "argv": argv, "started": True, "receipt": None, "receipt_pin": None}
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

def fetch(kind, index, url, target, expected, seconds, *, metadata_remaining=None):
    cap = min(2 << 20, metadata_remaining) if kind == "metadata" else expected["bytes"]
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
                        seconds)
        value = json.loads(result["stdout"])
        need(value["complete"] is True and value["kind"] == kind and value["index"] == index
             and value["output"] == str(target) and value["https_chain_and_hostname_verified"] is True,
             "closed_fixed_acquisition")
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
    root = ROOT / "resolve_v1"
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
    need(result_pin == binding["result_pin"] == manifest["files"]["RESULT.json"]
         and result["schema"] == STATE["schema"] and result["stage"] == "resolve"
         and result["passed"] is True and result["first_error"] is None
         and not result["cleanup_errors"] and not result["python_cleanup"]
         and result["source_freeze"] == freeze_pin
         and result["source_before"] == result["source_after"] == boot_sources
         and [x["name"] for x in result["commands"]] == ["fetch_%02d" % i for i in range(20)]
         and all(x["receipt"]["passed"] is True for x in result["commands"]),
         "complete_closed_twenty_metadata_owners")
    resolved, resolved_pin, _ = support.read_json(root / "RESOLVED_INPUTS.json", DEADLINE)
    need(resolved_pin == binding["resolved_inputs_pin"]
         == manifest["files"]["RESOLVED_INPUTS.json"], "exact_resolved_inputs")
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
        actual = io.file_identity(ROOT / "resolve_v1" / name, FINAL_DEADLINE)
        need(actual == pin, "resolution_after:" + name)
        result[name] = actual
    need(io.file_identity(ROOT / "resolve_v1" / "OUTPUT_MANIFEST.json", FINAL_DEADLINE)
         == STATE["resolve_manifest_pin"], "resolution_manifest_after")
    return result

def phases():
    global SELECTIONS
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
    disk.admit(DEADLINE)
    STATE["phases"]["admission"] = "complete"
    if STAGE == "resolve":
        resolved, total = [], 0
        for index, selection in enumerate(SELECTIONS):
            target = OUTPUT / "metadata" / ("%02d.json" % index)
            fetch("metadata", index, "https://pypi.org/pypi/" + selection["name"] + "/" +
                  selection["version"] + "/json", target, None, 15,
                  metadata_remaining=(16 << 20) - total)
            raw, pin, _ = support.read_json(target, DEADLINE, 2 << 20)
            total += pin["bytes"]
            need(total <= 16 << 20, "all_metadata_bytes_cap")
            resolved.append(resolve_metadata(raw, selection))
        need(sum(x["bytes"] for x in resolved) <= 96 << 20, "all_exact_wheel_bytes_cap")
        STATE["resolved_inputs"] = {"schema": "hepta.minilm.resolved-wheel-inputs.v1",
                                    "wheels": resolved, "raw_metadata_bytes": total,
                                    "exact_wheel_bytes": sum(x["bytes"] for x in resolved),
                                    "downloaded_wheels": False}
        io.write_json(OUTPUT / "RESOLVED_INPUTS.json", STATE["resolved_inputs"])
        STATE["phases"]["resolution"] = "complete"
    else:
        resolved, resolution_manifest = consume_resolution()
        need(STATE["bootstrap_before"] == STATE["bootstrap_resolution"],
             "same_actual_bootstrap_selection")
        for directory in ("wheelhouse_v1", "model_v1", "model_v1/1_Pooling", "model_v1/onnx"):
            support.fresh(ROOT / directory)
        for index, row in enumerate(resolved):
            fetch("wheel", index, row["url"], ROOT / "wheelhouse_v1" / row["filename"],
                  {"bytes": row["bytes"], "sha256": row["sha256"]}, 60)
        for index, (name, row) in enumerate(sorted(model["files"].items()), 20):
            fetch("model", index, row["url"], ROOT / "model_v1" / name,
                  {"bytes": row["bytes"], "sha256": row["sha256"]}, 60)
        source_raw = io.raw_file(SOURCE / "MODEL_SOURCE.json", DEADLINE)
        io.write_new(ROOT / "model_v1" / "source.json", source_raw)
        STATE["phases"]["acquisition"] = "complete"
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
        for row in STATE["acquisitions"]:
            actual, _, stamp = io.read_file(row["path"], DEADLINE, 32 << 20)
            need(actual == row["expected"] == row["actual"] and stamp == row["metadata"],
                 "all_downloads_after_install")
            STATE["artifacts"].append({"path": row["path"], "pin": actual, "metadata": stamp})
        need(io.file_identity(ROOT / "model_v1" / "source.json", DEADLINE) == model_pin,
             "original_model_source_bytes")
        STATE["resolve_inputs_after"] = inspect_resolution_after(resolution_manifest)
    STATE["bootstrap_after"] = support.bootstrap_inventory(ABI, AUTH["bootstrap_roots"], FINAL_DEADLINE)
    need(STATE["bootstrap_after"] == STATE["bootstrap_before"], "stable_bootstrap_after")
    STATE["ABI_after"] = support.bound_abi(AUTH, FINAL_DEADLINE)
    need(STATE["ABI_after"] == STATE["ABI_before"], "stable_interpreter_and_ABI_after")
    STATE["source_after"] = source_after()
    disk.sample(ROOT, FINAL_DEADLINE, strict=True)
    need(not io.CLEANUP, "all_python_handles_closed")
    need(len(STATE["commands"]) == (20 if STAGE == "resolve" else 30)
         and all(x["receipt"] and x["receipt"]["passed"] is True for x in STATE["commands"]),
         "all_expected_original_owners_closed")
    STATE["phases"]["after"] = "complete"
    STATE["passed"] = True

support.fresh(OUTPUT)
for name in ("commands", "jobs", "home", "tmp"):
    support.fresh(OUTPUT / name)
if STAGE == "resolve":
    support.fresh(OUTPUT / "metadata")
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
        manifest = {"schema": "hepta.minilm.deployment-output-manifest.v1",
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
