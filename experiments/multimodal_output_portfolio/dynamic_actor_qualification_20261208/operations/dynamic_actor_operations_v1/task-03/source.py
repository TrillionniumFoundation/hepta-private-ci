"""One new original dynamic actor qualification task; awaiting sealed CONFIG.

This file is a preparation template, not a provider submission. All input and
raw scientific bytes stay in a new owned /tmp tree. Only complete transport
outputs are written in the provider working directory. Failed or unknown
original tasks never authorize a replacement scientific execution.
"""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import shutil
import signal
import ssl
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request


CONFIG = {'status': 'sealed_before_scientific_execution', 'provider': 'kaggle', 'account': 'qiqian', 'profile': 'kaggle-qiqian', 'mode': 'ancestor', 'ancestor': 'ordinary-29-32', 'logical_label': 'task-03', 'logical_task_id': '33864c7f5118ee15e6c907731beedc5c88a11bff2431d7d6239747e0b58e1c09', 'execution_key': 'ndu-dynamic-actor-88bf-90822b27cab9-03', 'protocol_path': 'DYNAMIC_ACTOR_PROTOCOL_V1.json', 'protocol_sha256': '90822b27cab956c28667e7e6f376f182769ab272e11543286b7a7f7802cfce07', 'source_manifest_path': 'source/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json', 'source_manifest_sha256': '90319d0a0ab6e9fe45d895832a2ec359cc4a6cd252bb234e7483d24338e92381', 'runner_path': 'source/run_dynamic_actor_qualification_v1.py', 'runner_sha256': 'ff124091126d7d2445f9867e4de0c225552246715f26eb521ebbb0b299ce53b7', 'contract_sha256': 'e159ef00600d24bec76ce3690c12b8e3805b6aefef8b5f3327547aea22ec75cc', 'operational_template_sha256': 'b8af6b86671fd689c4da545ebc73d145145aafada72b43d963a99259e6d26d58', 'archive_part_count': 16, 'execution_plan_path': 'EXECUTION_PLAN.json', 'execution_plan_sha256': '8f66b4e56c60f5958665e708494a06572fff2c4f25a21bdd4fd016abb6365c2a', 'study_archive_url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/16ea9188de32a8635ebddc55a20b84e549ca9b16/experiments/multimodal_output_portfolio/dynamic_actor_qualification_20261208/dynamic_actor_qualification_v1.tar.gz', 'study_archive_sha256': 'd2fa85d009b6eb57c7997c35e28c5fdde5e9618f85f62968d4b92c662c3dcdb3', 'study_archive_bytes': 50995, 'study_archive_members': 20, 'study_archive_root': 'dynamic-actor-qualification-v1', 'base_archive_url': 'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/74f68a1dcb60fead29fe9354e439cfbc4bb63375/experiments/multimodal_output_portfolio/temporal_logmass_20261208/bundles/temporal_logmass_v2_candidate.tar.gz', 'ancestor_manifest_path': 'inputs/CHECKPOINTS.json', 'runtime_probe_path': 'inputs/KAGGLE_ENVIRONMENT_PROBE.json', 'public_sources_path': 'inputs/PUBLIC_SOURCES.json', 'public_sources_sha256': '216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147', 'minimum_free_disk_bytes': 8589934592, 'task_storage_budget_bytes': 2147483648}
PART_COUNT = 16
MAX_PART_BYTES = 8 * 1024**2
MAX_ARCHIVE_BYTES = 127 * 1024**2
MAX_EXPORT_BYTES = 128 * 1024**2
MAX_EXPORT_FILES = 32
METADATA_RESERVE_BYTES = MAX_EXPORT_BYTES - MAX_ARCHIVE_BYTES
BASE_SHA = "794903b909a9e09e8f0893d42759dae2e10b1e2e09acf56111299cc0b1267f3d"
BASE_SOURCE_SHA = "88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433"
ANCESTOR_MANIFEST_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"
PROBE_SHA = "60fc3b68cb6d6e700d1952e09f675624f25d810ef23f87cd58baef125ab2ff13"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def mkdir_new(path):
    path.mkdir(parents=False, exist_ok=False)
    fsync_directory(path.parent)
    fsync_directory(path)


def write_bytes(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(Path(path).parent)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_json(path, value):
    write_bytes(path, encoded(value))
    return sha(path)


def safe_relative(name):
    path = PurePosixPath(name)
    require(type(name) is str and name and not path.is_absolute()
            and ".." not in path.parts and str(path) == name and "\\" not in name,
            "Unsafe noncanonical relative transport path")
    return path


def pinned_download(url, destination, expected_sha, maximum_bytes, exact_bytes=None):
    """One ordinary TLS request. An interrupted prefix is itself retained."""
    address = urllib.parse.urlsplit(url)
    require(address.scheme == "https" and address.netloc == "raw.githubusercontent.com"
            and not address.query and not address.fragment and not address.username
            and re.match(r"^/TrillionniumFoundation/hepta-private-ci/[0-9a-f]{40}/", address.path),
            "Only an immutable public repository URL is permitted")
    require(re.fullmatch("[0-9a-f]{64}", expected_sha) is not None, "Invalid input byte identity")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".download-partial")
    request = urllib.request.Request(url, headers={"User-Agent": "HeptaDynamicActor/immutable-input-v1"})
    count = 0
    with partial.open("xb") as target:
        try:
            with urllib.request.urlopen(request, timeout=45, context=ssl.create_default_context()) as response:
                require(response.geturl() == url, "Immutable input redirected to a different address")
                while True:
                    block = response.read(min(65536, maximum_bytes + 1 - count))
                    if not block:
                        break
                    target.write(block)
                    count += len(block)
                    require(count <= maximum_bytes, "Immutable input exceeds its registered byte bound")
        finally:
            target.flush()
            os.fsync(target.fileno())
            fsync_directory(partial.parent)
    fsync_directory(partial.parent)
    require((exact_bytes is None or count == exact_bytes) and sha(partial) == expected_sha,
            "Immutable input length or SHA256 differs")
    require(not destination.exists(), "Immutable destination already exists")
    partial.rename(destination)
    fsync_directory(destination.parent)
    return {"url": url, "bytes": count, "sha256": expected_sha, "TLS_verified": True,
            "single_original_request": True, "path": str(destination)}


def extract_regular(archive_path, destination, expected_root, expected_members):
    """Extract every original regular member without links or implicit filtering."""
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        require(len(members) == expected_members, "Immutable archive member count differs")
        seen = set()
        for member in members:
            name = safe_relative(member.name)
            require(member.isfile() and member.name not in seen and name.parts[0] == expected_root,
                    "Nonregular, duplicate or unexpected immutable archive member")
            seen.add(member.name)
        for member in members:
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            require(source is not None, "Immutable member cannot be read")
            with source, target.open("xb") as output:
                shutil.copyfileobj(source, output, 1048576)
                output.flush()
                os.fsync(output.fileno())
            require(target.stat().st_size == member.size, "Immutable member was truncated")
            fsync_directory(target.parent)
    return destination / expected_root


def inventory(root):
    rows = []
    def fail(error):
        raise error
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        for name in sorted(dirs + files):
            path = Path(directory) / name
            require(not path.is_symlink(), "Links cannot establish complete raw retention")
            if path.is_file():
                require(path.stat().st_nlink == 1, "A raw file has an unexpected hard link")
                rows.append({"path": path.relative_to(root).as_posix(),
                             "bytes": path.stat().st_size, "sha256": sha(path)})
            else:
                require(path.is_dir(), "Unexpected nonregular raw artifact")
    return sorted(rows, key=lambda row: row["path"])


def verify_registration(study):
    source = study / "source"
    contract_path = source / "dynamic_actor_qualification_contract_v1.py"
    require(sha(contract_path) == CONFIG["contract_sha256"]
            and sha(study / CONFIG["runner_path"]) == CONFIG["runner_sha256"], "Reviewed source bytes differ")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("sealed_dynamic_actor_file_admission", contract_path)
    contract = importlib.util.module_from_spec(spec); spec.loader.exec_module(contract)
    protocol = contract.read_protocol(study / CONFIG["protocol_path"], CONFIG["protocol_sha256"])
    contract.verify_source(study / CONFIG["source_manifest_path"], protocol)
    contract.verify_inputs(study / "inputs", protocol)
    require(protocol["resources"] == contract.RESOURCES
            and contract.RESOURCES["provider_job_seconds"] == 600
            and contract.RESOURCES["science_seconds"] == 480
            and contract.RESOURCES["retention_reserve_seconds"] == 120
            and contract.RESOURCES["complete_export_max_bytes"] == MAX_EXPORT_BYTES
            and contract.RESOURCES["complete_export_max_files"] == MAX_EXPORT_FILES
            and contract.RESOURCES["archive_part_max_bytes"] == MAX_PART_BYTES
            and contract.RESOURCES["local_raw_archives_copies_max_bytes"] == CONFIG["task_storage_budget_bytes"] == 2 * 1024**3
            and contract.RESOURCES["dispatch_free_disk_min_bytes"] == CONFIG["minimum_free_disk_bytes"] == 8 * 1024**3,
            "Operations differ from sealed resource gates")
    plan = contract.read_pinned(study / CONFIG["execution_plan_path"], CONFIG["execution_plan_sha256"])
    require(plan == {"schema": contract.PROFILE + ".execution-plan", "protocol_sha256": CONFIG["protocol_sha256"],
        "source_manifest_sha256": CONFIG["source_manifest_sha256"], "tasks": contract.task_rows(CONFIG["protocol_sha256"])},
        "Original four-task execution plan differs")
    matches = [row for row in plan["tasks"] if row["execution_key"] == CONFIG["execution_key"]]
    require(len(matches) == 1 and matches[0]["mode"] == CONFIG["mode"] == "ancestor"
            and matches[0]["ancestor"] == CONFIG["ancestor"]
            and matches[0]["logical_task_id"] == CONFIG["logical_task_id"]
            and matches[0]["runtime_profile"] == CONFIG["profile"], "Different original scientific task")
    require("torch" not in sys.modules, "Input admission must not import Torch")
    return {"protocol_sha256": CONFIG["protocol_sha256"], "source_manifest_sha256": CONFIG["source_manifest_sha256"],
        "execution_plan_sha256": CONFIG["execution_plan_sha256"], "logical_task_id": CONFIG["logical_task_id"],
        "execution_key": CONFIG["execution_key"], "all_nine_sources_and_all_original_inputs_verified": True,
        "private_predecessor_mount_used": False, "new_neural_or_optimizer_calls": 0}


def stop_owned_child(child):
    if child is None or child.poll() is not None:
        return
    os.killpg(child.pid, signal.SIGTERM)
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()


def export_archive(archive_path, working, manifest):
    """Never replace a whole archive with a selected subset to meet a budget."""
    size = archive_path.stat().st_size
    manifest.update(archive_bytes=size, archive_sha256=sha(archive_path), parts=[],
                    declared_archive_bound_bytes=MAX_ARCHIVE_BYTES,
                    metadata_reserve_bytes=METADATA_RESERVE_BYTES,
                    reserve_is_not_actual_export_measurement=True)
    if size <= MAX_ARCHIVE_BYTES:
        require(size >= PART_COUNT, "Unexpectedly empty complete raw archive")
        with archive_path.open("rb") as source:
            offset = 0
            for index in range(PART_COUNT):
                stop = size * (index + 1) // PART_COUNT
                data = source.read(stop - offset)
                require(0 < len(data) <= MAX_PART_BYTES and len(data) == stop - offset,
                        "Original archive part size or coverage differs")
                name = "PAIRED.part%02d" % index
                write_bytes(working / name, data)
                manifest["parts"].append({"name": name, "offset": offset, "bytes": len(data),
                                          "sha256": hashlib.sha256(data).hexdigest()})
                offset = stop
            require(offset == size and source.read(1) == b"", "Complete archive coverage differs")
        manifest["local_archive_within_reserved_envelope"] = True
    else:
        # Preserve the entire original result as a resource failure. This does
        # not enlarge the accepted budget, promise successful provider retention,
        # or permit another scientific execution.
        target = working / "OVER_BUDGET_COMPLETE.tar.gz"
        with archive_path.open("rb") as source, target.open("xb") as output:
            shutil.copyfileobj(source, output, 1048576)
            output.flush(); os.fsync(output.fileno())
        fsync_directory(working)
        require(target.stat().st_size == size and sha(target) == manifest["archive_sha256"],
                "The unadmitted over-budget full archive copy differs")
        manifest.update(local_archive_within_reserved_envelope=False,
                        resource_blocker="EXPORT_BUDGET_EXCEEDED",
                        full_over_budget_archive=target.name,
                        accepted_export_budget_unchanged=True)


def main():
    began = time.monotonic()
    require(CONFIG["status"] == "sealed_before_scientific_execution", "Unsealed operations cannot execute")
    require(CONFIG["profile"] == "kaggle-qiqian" and CONFIG["provider"] == "kaggle"
            and CONFIG["account"] == "qiqian" and CONFIG["mode"] == "ancestor"
            and CONFIG["archive_part_count"] == PART_COUNT,
            "Different independently frozen resource route")
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,100}", CONFIG["execution_key"]) is not None,
            "Explicit stable original execution key required")
    working = Path.cwd().resolve()
    require(working == Path("/kaggle/working"), "Expected official Kaggle working directory")
    workspace = Path("/tmp") / CONFIG["execution_key"]
    mkdir_new(workspace)
    root = workspace / "raw"
    mkdir_new(root)
    intent = {"schema": "hepta.dynamic-actor.kaggle-original-intent.v1", **CONFIG,
              "new_study_not_old_unknown_replay": True, "private_predecessor_mount_used": False,
              "maximum_accepted_export_bytes": MAX_EXPORT_BYTES,
              "maximum_accepted_export_files_including_logs": MAX_EXPORT_FILES,
              "raw_tree": str(root), "scientific_process_started": False,
              "scientific_qualification_claimed": False}
    write_json(root / "TRANSPORT_CLAIM.json", intent)
    write_json(working / "PROVIDER_INTENT.json", intent)
    envelope = {"schema": "hepta.dynamic-actor.kaggle-original-envelope.v1",
                "execution_key": CONFIG["execution_key"], "logical_label": CONFIG["logical_label"],
                "profile": CONFIG["profile"], "protocol_sha256": CONFIG["protocol_sha256"],
                "source_manifest_sha256": CONFIG["source_manifest_sha256"],
                "study_archive_sha256": CONFIG["study_archive_sha256"],
                "environment_sha256": ENVIRONMENT_SHA, "provider_wall_limit_seconds": 600,
                "scientific_process_limit_seconds": 480, "scientific_process_started": False,
                "scientific_returncode": None, "scientific_timeout": False,
                "optimizer_updates_planned": 0, "full_original_prefix_retention_required": True,
                "official_ledger_admission_performed_here": False,
                "scientific_qualification_claimed": False, "ancestor": CONFIG["ancestor"],
                "mode": "ancestor", "all_same_account_collect_operations_must_be_serial": True}
    child = None
    previous_alarm_handler = signal.getsignal(signal.SIGALRM)
    def input_deadline(_signum, _frame):
        raise TimeoutError("Absolute 480-second input preparation deadline exhausted")
    try:
        signal.signal(signal.SIGALRM, input_deadline)
        input_seconds = 480.0 - (time.monotonic() - began)
        require(input_seconds > 0, "Input preparation deadline already exhausted")
        signal.setitimer(signal.ITIMER_REAL, input_seconds)
        free = {"raw_filesystem": shutil.disk_usage(root).free,
                "working_filesystem": shutil.disk_usage(working).free}
        write_json(root / "RESOURCE_ADMISSION.json", {"free_disk_bytes": free,
                   "minimum_free_disk_bytes": CONFIG["minimum_free_disk_bytes"],
                   "task_storage_budget_bytes": CONFIG["task_storage_budget_bytes"],
                   "actual_storage_measured_after_execution": True,
                   "working_initial_files": inventory(working)})
        require(min(free.values()) >= CONFIG["minimum_free_disk_bytes"], "Insufficient preregistered free disk")
        inputs = root / "inputs"
        mkdir_new(inputs)
        study_archive = inputs / "SEALED_STUDY.tar.gz"
        downloads = [pinned_download(CONFIG["study_archive_url"], study_archive,
                     CONFIG["study_archive_sha256"], CONFIG["study_archive_bytes"], CONFIG["study_archive_bytes"])]
        study = extract_regular(study_archive, inputs, CONFIG["study_archive_root"], CONFIG["study_archive_members"])
        require(sha(study / CONFIG["protocol_path"]) == CONFIG["protocol_sha256"]
                and sha(study / CONFIG["source_manifest_path"]) == CONFIG["source_manifest_sha256"]
                and sha(study / CONFIG["runtime_probe_path"]) == PROBE_SHA
                and sha(study / CONFIG["ancestor_manifest_path"]) == ANCESTOR_MANIFEST_SHA,
                "Sealed candidate identities differ")
        write_json(root / "SEAL_ADMISSION.json", verify_registration(study))
        base_archive = inputs / "SEALED_BASE.tar.gz"
        downloads.append(pinned_download(CONFIG["base_archive_url"], base_archive, BASE_SHA, 279759, 279759))
        base = extract_regular(base_archive, inputs, "temporal-logmass-v2", 79)
        base_manifest = base / "source/TEMPORAL_SOURCE_MANIFEST_V2.json"
        require(sha(base_manifest) == BASE_SOURCE_SHA, "Original generator source manifest differs")
        ancestor_root = inputs / "original_ancestors"
        if CONFIG["mode"] == "ancestor":
            sources_path = study / CONFIG["public_sources_path"]
            require(sha(sources_path) == CONFIG["public_sources_sha256"], "Original ancestor transport metadata differs")
            sources = json.loads(sources_path.read_bytes())
            matches = [row for row in sources["checkpoints"] if row["label"] == CONFIG["ancestor"]]
            require(len(matches) == 1, "Ancestor source selection is not unique")
            entry = matches[0]
            original = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + entry["original_commit"] + "/" + entry["original_path"]
            require(entry["original_commit"] == "7db3b8347080326ded0cba037fc770df76c94a6a"
                    and entry["url"] == original and entry["compressed_sidecar_url"] == original + ".manifest.json.gz",
                    "Different original ancestor revision or transport URL")
            target = ancestor_root / safe_relative(entry["path"])
            downloads.append(pinned_download(entry["url"], target, entry["file_sha256"],
                             sources["bounds"]["per_model_bytes"], entry["bytes"]))
            downloads.append(pinned_download(entry["compressed_sidecar_url"], Path(str(target) + ".manifest.json.gz"),
                             entry["compressed_sidecar_sha256"], sources["bounds"]["compressed_sidecar_bytes"]))
            with gzip.open(Path(str(target) + ".manifest.json.gz"), "rb") as source:
                sidecar_bytes = source.read(sources["bounds"]["decompressed_sidecar_bytes"] + 1)
            require(len(sidecar_bytes) <= sources["bounds"]["decompressed_sidecar_bytes"],
                    "Original sidecar exceeds its registered decompressed size")
            sidecar = json.loads(sidecar_bytes)
            require(sidecar["file_sha256"] == entry["file_sha256"]
                    and sidecar["model_sha256"] == entry["model_sha256"],
                    "Original sidecar model/file byte binding differs")
            write_json(root / "ANCESTOR_SIDECAR_ADMISSION.json", {
                "ancestor": CONFIG["ancestor"], "file_sha256": entry["file_sha256"],
                "model_sha256": entry["model_sha256"],
                "compressed_sidecar_sha256": entry["compressed_sidecar_sha256"],
                "actual_compressed_bytes": downloads[-1]["bytes"],
                "actual_decompressed_bytes": len(sidecar_bytes),
                "decompressed_sha256": hashlib.sha256(sidecar_bytes).hexdigest(),
                "scientific_tensor_import_digest_still_required": True})
        write_json(root / "INPUT_TRANSPORT.json", {"files": downloads,
                   "exact_all_input_bytes_verified_before_process_start": True,
                   "scientific_tensor_import_identity_still_required": True})
        argv = [sys.executable, "-B", str(study / CONFIG["runner_path"]),
                                "--protocol", str(study / CONFIG["protocol_path"]), "--protocol-sha256", CONFIG["protocol_sha256"],
                "--source-manifest", str(study / CONFIG["source_manifest_path"]),
                "--base-archive", str(base_archive), "--base-source-manifest", str(base_manifest),
                "--execution-plan", str(study / CONFIG["execution_plan_path"]),
                "--execution-plan-sha256", CONFIG["execution_plan_sha256"],
                "--execution-key", CONFIG["execution_key"], "--output", str(root / "scientific_result")]
        if CONFIG["mode"] == "ancestor":
            argv += ["--ancestor", CONFIG["ancestor"], "--ancestor-root", str(ancestor_root)]
        write_json(root / "ARGV.json", argv)
        remaining = 480.0 - (time.monotonic() - began)
        require(remaining > 0, "Input preparation exhausted the bounded provider admission window")
        environment = dict(os.environ)
        environment.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        write_json(root / "PROCESS_START_INTENT.json", {"argv": argv,
                   "timeout_seconds": remaining, "old_execution_replayed": False,
                   "environment_identity_checked_in_fresh_scientific_child": True})
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        science_began = time.monotonic()
        with (root / "SCIENCE_STDOUT.log").open("xb") as stdout, (root / "SCIENCE_STDERR.log").open("xb") as stderr:
            try:
                remaining = 480.0 - (time.monotonic() - began)
                require(remaining > 0, "Input preparation exhausted the original absolute deadline")
                signal.setitimer(signal.ITIMER_REAL, 0)
                child = subprocess.Popen(argv, cwd=root, env=environment, stdout=stdout, stderr=stderr, start_new_session=True)
                envelope["scientific_process_started"] = True
                write_json(root / "PROCESS_LAUNCHED.json", {"pid": child.pid, "argv_sha256": sha(root / "ARGV.json"),
                           "process_start_is_not_scientific_completion": True})
                try:
                    envelope["scientific_returncode"] = child.wait(timeout=max(0.0, 480.0 - (time.monotonic() - began)))
                except subprocess.TimeoutExpired:
                    envelope["scientific_timeout"] = True
                    stop_owned_child(child)
                    envelope["scientific_returncode"] = child.returncode
            finally:
                stop_owned_child(child)
                stdout.flush(); os.fsync(stdout.fileno())
                stderr.flush(); os.fsync(stderr.fileno())
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        envelope.update(scientific_wall_seconds=time.monotonic() - science_began,
                        scientific_cpu_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                        scientific_peak_rss_kib=after.ru_maxrss)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        stop_owned_child(child)
        envelope.update(envelope_exception_type=type(error).__name__, envelope_exception=str(error))
        write_bytes(root / "ENVELOPE_FAILURE.txt", traceback.format_exc().encode())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_alarm_handler)
    envelope["scientific_exit_succeeded"] = (envelope["scientific_process_started"]
        and envelope["scientific_returncode"] == 0 and not envelope["scientific_timeout"]
        and "envelope_exception" not in envelope)
    task = root / "scientific_result/TASK.json"
    envelope["original_task_sha256"] = sha(task) if task.is_file() else None
    envelope["wall_seconds_before_retention"] = time.monotonic() - began
    write_json(root / "ENVELOPE.json", envelope)
    rows = inventory(root)
    index_sha = write_json(root / "COMPLETE_TREE.json", {"schema": "hepta.complete-tree-index.v1",
                           "index_excludes_only_itself": True, "files": rows,
                           "failure_prefix_files_filtered": False})
    archive_path = workspace / "COMPLETE_ORIGINAL.tar.gz"
    with tarfile.open(archive_path, "x:gz", compresslevel=1) as archive:
        for row in rows + [{"path": "COMPLETE_TREE.json"}]:
            path = root / row["path"]
            archive.add(path, arcname=row["path"], recursive=False)
    with archive_path.open("rb") as stream:
        os.fsync(stream.fileno())
    fsync_directory(workspace)
    manifest = {"schema": "hepta.dynamic-actor.complete-archive-parts.v1",
                "execution_key": CONFIG["execution_key"], "logical_label": CONFIG["logical_label"],
                "protocol_sha256": CONFIG["protocol_sha256"], "source_manifest_sha256": CONFIG["source_manifest_sha256"],
                "complete_tree_sha256": index_sha, "raw_regular_files": len(rows) + 1,
                "raw_bytes_excluding_index": sum(row["bytes"] for row in rows),
                "all_original_success_or_failure_prefix_bytes_archived": True,
                "archive_contains_inputs_stdout_stderr_and_all_scientific_files": True,
                "scientific_exit_succeeded": envelope["scientific_exit_succeeded"],
                "original_task_sha256": envelope["original_task_sha256"],
                "collected_or_qualified": False}
    export_archive(archive_path, working, manifest)
    manifest_sha = write_json(working / "ARCHIVE_MANIFEST.json", manifest)
    stored = sum(row["bytes"] for row in inventory(workspace)) + sum(row["bytes"] for row in inventory(working))
    result = {**envelope, "archive_manifest_sha256": manifest_sha,
              "archive_sha256": manifest["archive_sha256"], "archive_bytes": manifest["archive_bytes"],
              "local_archive_within_reserved_envelope": manifest["local_archive_within_reserved_envelope"],
              "raw_plus_archive_plus_export_storage_bytes_before_result": stored,
              "task_storage_budget_bytes": CONFIG["task_storage_budget_bytes"],
              "storage_within_budget_before_final_metadata": stored <= CONFIG["task_storage_budget_bytes"],
              "provider_generated_manifest_and_logs_require_actual_collection_measurement": True,
              "whole_provider_export_accepted_here": False, "scientific_qualification_claimed": False,
              "outer_wall_seconds_before_result": time.monotonic() - began}
    write_json(working / "PAIRED_RESULT.json", result)
    print(json.dumps({"execution_key": CONFIG["execution_key"], "scientific_exit_succeeded": result["scientific_exit_succeeded"],
                      "original_task_sha256": result["original_task_sha256"], "archive_sha256": result["archive_sha256"],
                      "archive_bytes": result["archive_bytes"], "result_sha256": sha(working / "PAIRED_RESULT.json"),
                      "qualification_still_requires_full_retention_and_official_ledger": True}, sort_keys=True), flush=True)
    # Exit normally after a retained scientific failure so the official provider
    # can export its original evidence. The sealed verifier, not this exit code,
    # determines scientific admission. Hard provider death remains UNKNOWN.


if __name__ == "__main__":
    main()
