"""Finite, serial, same-owned-runtime temporal v2 transport; no scientific retry.

This file is compressed into each normal Colab source submission. Its decoded
SHA is checked before execution. The scientific source remains byte-for-byte
sealed. Shared-directory claims prevent a new transport job repeating a task.
"""
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import traceback

SOURCE = "7a3f80f80309f01cf0475188c4c54be52034e179777f904a14a8b16c84830f9d"
PAYLOAD = "10ce55d090621614fde90c5691f90301fe92a188a4682b1292cb0486868bb073"
PROTOCOL = "e2cd992b34940585de1a57319e596e3f93d85db561bb0ff6cc14b42fa85a40bd"
PROTOCOL_FILE = "1694ef974c76733a3f4211767cd46bae72eaa3f48040a4c7007313d0b40ca2ca"
KERNEL_PROTOCOL = "a451bf5bb9d6342dca6858f26f12160e9a588dd0fbeb254c0f04fdb1dc70e2c6"
SCHEMA = "hepta.temporal-proper-kernel-study.v2"
PACKAGE = "experiments.multimodal_output_portfolio.joint_hepta_20261029"
SHARED = "/content/hepta-temporal-v2-456586-7a3f80f80309"
PART_BYTES, PART_COUNT = 8 * 1024 * 1024, 30
ARTIFACTS = ["NDU_RESULT.json", "SCIENCE_RECEIPT_INDEX.json"] + [f"ndu.part{i:02d}" for i in range(PART_COUNT)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, value):
    path = Path(path)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)


def pinned(path, pin):
    require(sha(path) == pin, "Pinned bytes changed: " + str(path))
    return json.loads(Path(path).read_bytes())


def relative(name):
    require(type(name) is str and name != "", "Invalid relative path")
    p = PurePosixPath(name)
    require(not p.is_absolute() and ".." not in p.parts and str(p) == name, "Unsafe relative path")
    return p


def regular(root, name):
    path = Path(root) / relative(name)
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(Path(root).resolve()), "Missing or unsafe regular file")
    return path


def steps(protocol):
    result = [{"index": 0, "role": "kernel", "receipt": "RESULTS.json", "seconds": 240},
              {"index": 1, "role": "tests", "receipt": "TESTS.json", "seconds": 500}]
    names = [row["label"] for row in protocol["ancestors"]]
    for i, name in enumerate(names):
        result.append({"index": i + 2, "role": "ancestor", "ancestor_index": i,
                       "ancestor": name, "receipt": "ANCESTOR.json", "seconds": 520})
    result.append({"index": 6, "role": "qualification-collect", "receipt": "QUALIFIED.json", "seconds": 120})
    for run_index, run in enumerate(protocol["runs"]):
        previous = None
        for start in range(0, run["updates"], 24):
            index = len(result)
            result.append({"index": index, "role": "train", "run_index": run_index,
                           "run": run, "start": start, "stop": start + 24,
                           "predecessor_index": previous, "ancestor_index": names.index(run["ancestor"]),
                           "receipt": "CHUNK.json", "seconds": 520})
            previous = index
    require(len(result) == 47 and len(protocol["runs"]) == 24, "Full fixed training population changed")
    require(sum(r["stop"] - r["start"] for r in result if r["role"] == "train") == 960, "Whole-update population changed")
    result.append({"index": 47, "role": "registry", "receipt": "MODEL_REGISTRY.json", "seconds": 520})
    require(len(protocol["models"]) == 28, "Full model population changed")
    for model_index, model in enumerate(protocol["models"]):
        for horizon in (1, 3):
            for block in range(4):
                result.append({"index": len(result), "role": "evaluate", "model_index": model_index,
                               "model_id": model["model_id"], "horizon": horizon, "source_block": block,
                               "receipt": "COHORT.json", "seconds": 520})
    result.append({"index": 272, "role": "collect", "receipt": "RESULTS.json", "seconds": 520})
    require(len(result) == 273, "Full pipeline population changed")
    return result


def verify_bundle(frozen, payload, unpack=False):
    require(len(payload) == 196000 and hashlib.sha256(payload).hexdigest() == PAYLOAD, "Full sealed bundle changed")
    names = []
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:xz") as archive:
        members = archive.getmembers()
        require(len(members) == 88, "Bundle population changed")
        for member in members:
            relative(member.name)
            require(member.isfile() and member.name not in names and 0 <= member.size <= 4 * 1024 * 1024,
                    "Unsafe or duplicate bundle member")
            names.append(member.name)
            data = archive.extractfile(member).read()
            target = frozen / member.name
            if unpack:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
            else:
                require(regular(frozen, member.name).read_bytes() == data, "Sealed bundle member changed")
    manifest = json.loads((frozen / "BUNDLE_MANIFEST.json").read_bytes())
    require(manifest["source_manifest_sha256"] == SOURCE and manifest["protocol_sha256"] == PROTOCOL
            and manifest["protocol_file_sha256"] == PROTOCOL_FILE, "Bundle binding changed")
    require(set(manifest["files"]) | {"BUNDLE_MANIFEST.json"} == set(names), "Bundle member declaration changed")
    for name, item in manifest["files"].items():
        p = regular(frozen, name)
        require(p.stat().st_size == item["bytes"] and sha(p) == item["sha256"], "Bundle declared bytes changed")
    source = frozen / "source"
    value = pinned(source / "TEMPORAL_V2_SOURCE_MANIFEST.json", SOURCE)
    require(len(value["files"]) == 80, "Source file population changed")
    actual = set()
    for p in source.rglob("*"):
        require(not p.is_symlink(), "Source symlink")
        if p.is_file():
            actual.add(p.relative_to(source).as_posix())
    require(actual == set(value["files"]) | {"TEMPORAL_V2_SOURCE_MANIFEST.json"}, "Missing/extra source")
    for name, pin in value["files"].items():
        require(sha(regular(source, name)) == pin, "Source bytes changed")
    protocol = pinned(frozen / "TEMPORAL_V2_PROTOCOL.json", PROTOCOL_FILE)
    require(identity(protocol) == PROTOCOL, "Protocol canonical pin changed")
    return protocol


def inventory(root, receipt, result):
    value = pinned(regular(root, "ALL_FILES.json"), result["all_files_sha256"])
    require(value["excluded_terminal_receipt"] == receipt and value["all_complete_before_receipt"] is True, "Scientific inventory unsealed")
    actual = set()
    for p in root.rglob("*"):
        require(not p.is_symlink(), "Scientific symlink")
        if p.is_file():
            actual.add(p.relative_to(root).as_posix())
    require(actual == set(value["files"]) | {"ALL_FILES.json", receipt}, "Scientific inventory incomplete")
    for name, item in value["files"].items():
        p = regular(root, name)
        require(p.stat().st_size == item["bytes"] and sha(p) == item["sha256"], "Scientific bytes changed")
    return len(value["files"]) + 2


def verify_result(step, root, result, environment, qualification=None):
    role = step["role"]
    binding = result["bindings"] if role in {"train", "evaluate"} else result
    require(binding["source_manifest_sha256"] == SOURCE, "Science source differs")
    if role != "collect":
        require(binding["environment"] == environment, "Science runtime differs")
    require(len(environment) == 18, "Incomplete runtime profile")
    if role == "kernel":
        require(result["status"] == "qualified_numerical_profile" and result["qualified"] is True
                and result["protocol_sha256"] == KERNEL_PROTOCOL and result["actual_population_complete"] is True
                and result["global_rng_unchanged"] is True, "Kernel qualification failed")
        counts = {"kernel_api_attempts": 89, "successful_forward_returns": 57, "expected_rejections": 32,
                  "autograd_calls": 114, "returned_gradient_tensor_arrays": 684, "optimizer_steps": 0,
                  "neural_model_instantiations": 0, "random_draws": 0, "initial_weight_files": 0, "media_files": 0}
        require(all(result.get(k) == v for k, v in counts.items()), "Kernel counts incomplete")
        require(len(result["calls"]) == 89 and all(r["index"] == i and r["passed"] is True for i, r in enumerate(result["calls"])), "Kernel calls incomplete")
        require(len(result["ordinary_parity"]) == 16 and all(r["all_tensor_and_gradient_bytes_equal"] is True for r in result["ordinary_parity"]), "Ordinary byte parity failed")
    else:
        require(binding["protocol_sha256"] == PROTOCOL and binding["protocol_file_sha256"] == PROTOCOL_FILE, "Scientific protocol changed")
        require(result["status"] == ("qualified" if role == "qualification-collect" else "complete"), "Science incomplete")
        if role == "tests":
            unit = result["tests"]
            require(unit["success"] is True and unit["ran"] == unit["loaded"] == 52
                    and unit["errors"] == unit["failures"] == unit["skipped"] == 0
                    and result["component_operation_counts"]["actual_media_files"] == 88, "Component population failed")
        elif role == "ancestor":
            require(result["ancestor_index"] == step["ancestor_index"] and result["ancestor"] == step["ancestor"], "Ancestor identity changed")
            require([r["condition"] for r in result["cohorts"]] == ["H1-U24", "H3-U24"], "Ancestor cohorts incomplete")
            for row in result["cohorts"]:
                require(row["actual_training_tasks"] == row["actual_evaluation_tasks"] == 15
                        and row["actual_training_particle_paths"] == row["actual_evaluation_particle_paths"] == 60
                        and row["actual_evaluation_media_files"] == 240
                        and row["actual_None_preserved"] is True and row["frozen_heads_unchanged"] is True
                        and len(row["roundtrips"]) == len(row["checkpoints"]) == 2, "Ancestor qualification incomplete")
        elif role == "qualification-collect":
            require(result["qualification_shards_complete"] == 6 and result["all_science_checks_passed"] is True
                    and result["total_actual_media_files"] == 2008 and len(result["actual_ancestors"]) == 4
                    and result["runtime_payload_sha256"] == identity(environment), "Six-block qualification incomplete")
        elif role == "train":
            require(result["schema"] == SCHEMA + ".training-chunk" and result["run_index"] == step["run_index"]
                    and result["run_id"] == step["run"]["run_id"] and result["start_update"] == step["start"]
                    and result["stop_update"] == step["stop"] and result["qualification_sha256"] == qualification
                    and result["actual_optimizer_updates"] == 24 and result["data_task_evaluations"] == 360
                    and result["actual_latent_particle_paths"] == 1440
                    and result["actual_core_transitions"] == 1440 * step["run"]["horizon"]
                    and [r["update"] for r in result["updates"]] == list(range(step["start"], step["stop"]))
                    and result["history"]["completed_updates"] == step["stop"]
                    and result["failed_or_partial_prefix_admitted"] is False
                    and result["new_TEST_consumed"] is False, "Full training chunk incomplete")
        elif role == "registry":
            require(result["schema"] == SCHEMA + ".registry" and result["all_training_complete"] is True
                    and result["qualification_sha256"] == qualification and result["model_count"] == 28
                    and result["training_run_count"] == 24 and result["complete_chunks"] == 40
                    and result["actual_training_population"]["optimizer_updates"] == 960
                    and result["actual_training_population"]["conditional_tasks"] == 14400
                    and result["failed_or_partial_training_prefixes_admitted"] is False
                    and result["all_inventory_members_and_checkpoint_scientific_components_verified"] is True,
                    "Full actual model registry incomplete")
            require({p.name for p in root.iterdir()} == {"MODEL_REGISTRY.json"}, "Unexpected registry output")
            return 1
        elif role == "evaluate":
            require(result["model_id"] == step["model_id"] and result["horizon"] == step["horizon"]
                    and result["source_block"] == step["source_block"] and result["qualification"] is False
                    and result["complete_cases"] == 60 and result["actual_latent_paths"] == 240
                    and result["actual_core_transitions"] == 240 * step["horizon"]
                    and result["actual_bundles"] == 240 and result["actual_media_files"] == 960
                    and result["underlying_sources"] == 4 and result["optimizer_updates"] == 0
                    and binding["qualification_sha256"] == qualification, "Full frozen TEST cohort incomplete")
        elif role == "collect":
            require(result["schema"] == SCHEMA + ".complete-TEST-collection" and result["qualification_sha256"] == qualification
                    and result["logical_cohorts"] == 224 and result["complete_cases"] == 13440
                    and result["actual_latent_particle_paths"] == 53760 and result["actual_core_transitions"] == 107520
                    and result["actual_generation_media_files"] == 215040
                    and result["new_neural_requests_or_optimizer_updates"] == 0, "Full TEST analysis incomplete")
        else:
            raise ValueError("Undeclared science role")
    return inventory(root, step["receipt"], result)


def task_path(shared, index):
    return shared / "tasks" / f"step-{index:03d}"


def completed(shared, index, pin):
    envelope = pinned(shared / "receipts" / f"step-{index:03d}.json", pin)
    require(envelope["scientific_success"] is True and envelope["fully_retained_success"] is True
            and envelope["archive"]["status"] == "complete" and envelope["source_sha256"] == SOURCE,
            "Previous cloud task is not complete and retained")
    return envelope


def command_for(config, shared, step, task, environment):
    frozen = shared / "frozen"
    source = frozen / "source"
    science_output = task / "scientific_result"
    if step["role"] == "registry":
        science_output.mkdir()
        science_output = science_output / "MODEL_REGISTRY.json"
    args = [sys.executable, "-B", "-m", PACKAGE + (".qualify_logmass_kernel_temporal_v2" if step["role"] == "kernel" else ".temporal_fitting_run_v2"),
            "--source-manifest", str(source / "TEMPORAL_V2_SOURCE_MANIFEST.json"), "--source-sha256", SOURCE,
            "--inputs", str(frozen / "inputs"), "--output", str(science_output)]
    if step["role"] == "kernel":
        return args + ["--protocol", str(frozen / "inputs/KERNEL_PROTOCOL.json")]
    args += ["--protocol", str(frozen / "TEMPORAL_V2_PROTOCOL.json")]
    if step["role"] == "tests":
        return args + ["--mode", "qualification-tests"]
    if step["role"] == "ancestor":
        return args + ["--mode", "qualification-ancestor", "--ancestor-index", str(step["ancestor_index"])]
    if step["role"] == "qualification-collect":
        refs = []
        for i in range(6):
            old = completed(shared, i, config["qualification_blocks"][i]["envelope_sha256"])
            require(old["actual_environment"] == environment, "Qualification runtime changed")
            refs.append({"directory": old["scientific_directory"], "result_sha256": old["scientific_result_sha256"]})
        collection = {"schema": SCHEMA + ".qualification-collection", "source_manifest_sha256": SOURCE,
                      "protocol_sha256": PROTOCOL, "kernel": refs[0], "tests": refs[1], "ancestors": []}
        names = [r["label"] for r in json.loads((frozen / "TEMPORAL_V2_PROTOCOL.json").read_bytes())["ancestors"]]
        for name, ref in zip(names, refs[2:], strict=True):
            collection["ancestors"].append({"ancestor": name, **ref})
        path = task / "QUALIFICATION_COLLECTION.json"
        write(path, collection)
        return args + ["--mode", "qualification-collect", "--collection", str(path), "--collection-sha256", sha(path)]
    qualified = completed(shared, 6, config["qualified"]["envelope_sha256"])
    qpath = Path(qualified["scientific_directory"]) / "QUALIFIED.json"
    require(sha(qpath) == config["qualified"]["result_sha256"] and qualified["actual_environment"] == environment, "New qualification changed")
    args += ["--mode", step["role"], "--qualification", str(qpath), "--qualification-sha256", sha(qpath)]
    if step["role"] == "registry":
        protocol = json.loads((frozen / "TEMPORAL_V2_PROTOCOL.json").read_bytes())
        rows = [{"run_id": run["run_id"], "chunks": []} for run in protocol["runs"]]
        require(len(config["training_blocks"]) == 40, "Registry requires all complete training blocks")
        for index, ref in enumerate(config["training_blocks"], 7):
            previous = completed(shared, index, ref["envelope_sha256"])
            row = steps(protocol)[index]
            rows[row["run_index"]]["chunks"].append({"directory": previous["scientific_directory"],
                                                       "chunk_sha256": previous["scientific_result_sha256"]})
        collection = {"schema": SCHEMA + ".training-collection", "source_manifest_sha256": SOURCE,
                      "protocol_sha256": PROTOCOL, "protocol_file_sha256": PROTOCOL_FILE,
                      "qualification_sha256": sha(qpath), "runs": rows}
        path = task / "TRAINING_COLLECTION.json"
        write(path, collection)
        return args + ["--collection", str(path), "--collection-sha256", sha(path)]
    if step["role"] in {"evaluate", "collect"}:
        registered = completed(shared, 47, config["registry"]["envelope_sha256"])
        registry = Path(registered["scientific_directory"]) / "MODEL_REGISTRY.json"
        value = pinned(registry, config["registry"]["result_sha256"])
        require(value["all_training_complete"] is True and value["model_count"] == 28
                and value["qualification_sha256"] == sha(qpath), "Actual full registry changed")
        args += ["--registry", str(registry), "--registry-sha256", sha(registry)]
        if step["role"] == "evaluate":
            require(value["models"][step["model_index"]]["model_id"] == step["model_id"], "Frozen TEST model identity changed")
            return args + ["--model-index", str(step["model_index"]), "--horizon", str(step["horizon"]),
                           "--source-block", str(step["source_block"])]
        require(len(config["evaluation_blocks"]) == 224, "Full evaluation collection required")
        cohorts = []
        protocol = json.loads((frozen / "TEMPORAL_V2_PROTOCOL.json").read_bytes())
        planned = steps(protocol)
        for index, ref in enumerate(config["evaluation_blocks"], 48):
            old = completed(shared, index, ref["envelope_sha256"])
            row = planned[index]
            cohorts.append({"model_id": row["model_id"], "horizon": row["horizon"], "source_block": row["source_block"],
                            "directory": old["scientific_directory"], "result_sha256": old["scientific_result_sha256"]})
        collection = {"schema": SCHEMA + ".evaluation-collection", "source_manifest_sha256": SOURCE,
                      "protocol_sha256": PROTOCOL, "protocol_file_sha256": PROTOCOL_FILE,
                      "qualification_sha256": sha(qpath), "registry_sha256": sha(registry), "cohorts": cohorts}
        path = task / "EVALUATION_COLLECTION.json"
        write(path, collection)
        return args + ["--collection", str(path), "--collection-sha256", sha(path)]
    require(step["role"] == "train", "Unknown role")
    require(config["capacity_admission"]["passed"] is True
            and config["capacity_admission"]["max_chunk_updates"] == 24
            and config["capacity_admission"]["predicted_science_upper_seconds"] <= 480,
            "Measured qualification timing has not admitted 24-update chunks")
    args += ["--run-index", str(step["run_index"]), "--start-update", str(step["start"]), "--stop-update", str(step["stop"])]
    if step["start"] == 0:
        ancestor = completed(shared, 2 + step["ancestor_index"], config["ancestor"]["envelope_sha256"])
        args += ["--ancestor-root", str(Path(ancestor["scientific_directory"]) / "ancestors")]
    else:
        previous = completed(shared, step["predecessor_index"], config["predecessor"]["envelope_sha256"])
        receipt = Path(previous["scientific_directory"]) / "CHUNK.json"
        value = pinned(receipt, config["predecessor"]["result_sha256"])
        checkpoint = regular(receipt.parent, value["final_checkpoint"]["path"])
        require(value["run_index"] == step["run_index"] and value["stop_update"] == step["start"]
                and sha(checkpoint) == value["final_checkpoint"]["receipt"]["file_sha256"], "Predecessor checkpoint changed")
        args += ["--predecessor", str(receipt), "--predecessor-sha256", sha(receipt), "--resume-checkpoint", str(checkpoint)]
    return args


def run_child(task, label, command, cwd, env, seconds):
    root = task / label
    root.mkdir()
    p = None
    began = time.perf_counter()
    value = {"command": command, "maximum_seconds": seconds, "status": "attempted", "internal_retry": False}
    try:
        with (root / "STDOUT.log").open("xb") as out, (root / "STDERR.log").open("xb") as err:
            p = subprocess.Popen(command, cwd=cwd, env=env, stdout=out, stderr=err, start_new_session=True)
            value["pid"] = p.pid
            value["returncode"] = p.wait(timeout=seconds)
        require(value["returncode"] == 0, "Child returned nonzero")
        value["status"] = "complete"
    except BaseException as exc:
        if p is not None and p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait(timeout=3)
        value.update(status="failed", exception=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    value["wall_seconds"] = time.perf_counter() - began
    value["process_children_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write(root / "ENVELOPE.json", value)
    return value


class ChunkStream:
    def __init__(self, began):
        self.began, self.index, self.used, self.total = began, 0, 0, 0
        self.digest = hashlib.sha256()
        self.file = Path("ndu.part00").open("xb")

    def write(self, block):
        require(time.perf_counter() - self.began < 585, "Retention deadline reached")
        data, offset = memoryview(block), 0
        while offset < len(data):
            if self.used == PART_BYTES:
                self.file.close()
                self.index += 1
                require(self.index < PART_COUNT, "Complete archive exceeds 240 MiB")
                self.file = Path(f"ndu.part{self.index:02d}").open("xb")
                self.used = 0
            n = min(len(data) - offset, PART_BYTES - self.used)
            self.file.write(data[offset:offset + n])
            self.digest.update(data[offset:offset + n])
            self.total += n
            self.used += n
            offset += n
        return len(block)


def retain(task, began):
    files = {}
    for p in sorted(task.rglob("*")):
        require(not p.is_symlink(), "Retention symlink")
        require(time.perf_counter() - began < 585, "Inventory deadline")
        if p.is_file():
            files[p.relative_to(task).as_posix()] = {"bytes": p.stat().st_size, "sha256": sha(p)}
    write(task / "RETAINED_FILES.json", {"schema": "hepta.temporal-v2.complete-task-files.v1", "files": files})
    stream = ChunkStream(began)
    result = {"status": "incomplete", "root": "temporal-v2-step", "file_count": len(files) + 1,
              "inventory_sha256": sha(task / "RETAINED_FILES.json"), "independent_readback_pending": True}
    try:
        with tarfile.open(fileobj=stream, mode="w|gz", compresslevel=1) as archive:
            archive.add(task, arcname="temporal-v2-step")
        result["status"] = "complete"
    except BaseException as exc:
        result["failure"] = {"exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        stream.file.close()
    result.update(bytes=stream.total, sha256=stream.digest.hexdigest())
    return result


def main(config, payload_b85, transport_bytes):
    require(config["source_sha256"] == SOURCE and config["protocol_sha256"] == PROTOCOL
            and config["payload_sha256"] == PAYLOAD and config["shared_root"] == SHARED
            and type(config["step_index"]) is int and 0 <= config["step_index"] < 273,
            "Unbound or changed transport config")
    require(hashlib.sha256(transport_bytes).hexdigest() == config["transport_sha256"], "Transport source changed")
    shared = Path(SHARED)
    shared.mkdir(exist_ok=True)
    sync_dir(shared.parent)
    require(not shared.is_symlink(), "Shared root symlink")
    for name in ("claims", "tasks", "receipts"):
        (shared / name).mkdir(exist_ok=True)
        sync_dir(shared)
        require(not (shared / name).is_symlink(), "Shared control symlink")
    index = config["step_index"]
    claim = shared / "claims" / f"step-{index:03d}"
    try:
        claim.mkdir()
    except FileExistsError:
        print(json.dumps({"status": "existing_immutable_claim_reconcile_only", "step_index": index, "scientific_launch": False}), flush=True)
        return 75
    sync_dir(claim.parent)
    write(claim / "CLAIM.json", {"schema": "hepta.temporal-v2.at-most-once-claim.v1", "config": config,
          "config_sha256": identity(config), "crash_may_consume_claim_before_launch": True, "claim_never_removed": True})
    require(not any(Path(x).exists() for x in ARTIFACTS), "Provider artifact paths already exist")
    began = time.perf_counter()
    task = task_path(shared, index)
    task.mkdir()
    write(task / "CONFIG.json", config)
    shutil.copyfile(claim / "CLAIM.json", task / "CLAIM.json")
    (task / "TRANSPORT.py").write_bytes(transport_bytes)
    envelope = {"schema": "hepta.temporal-v2.cloud-task.v1", "source_sha256": SOURCE,
                "protocol_sha256": PROTOCOL, "payload_sha256": PAYLOAD, "step_index": index,
                "shared_root": SHARED, "task_directory": str(task), "provider_work_directory": str(Path.cwd()),
                "scientific_directory": str(task / "scientific_result"), "config_sha256": identity(config),
                "scientific_success": False, "fully_retained_success": False, "science_started": False,
                "internal_retries": 0, "phases": {}, "claim_sha256": sha(claim / "CLAIM.json"),
                "affinity_is_not_provider_CPU_quota": True}
    try:
        require(shutil.disk_usage(shared).free >= 2 * 1024**3, "Insufficient raw/archive working space")
        frozen = shared / "frozen"
        if index == 0:
            require(not frozen.exists() and not (shared / "BUNDLE.tar.xz").exists(), "First task may not replace an existing source")
            payload = base64.b85decode(payload_b85)
            frozen.mkdir()
            protocol = verify_bundle(frozen, payload, unpack=True)
            with (shared / "BUNDLE.tar.xz").open("xb") as stream:
                stream.write(payload)
        else:
            require(payload_b85 == "", "Later task must reuse exact source")
            payload = (shared / "BUNDLE.tar.xz").read_bytes()
            protocol = verify_bundle(frozen, payload)
            prior = completed(shared, index - 1, config["previous"]["envelope_sha256"])
            require(prior["scientific_result_sha256"] == config["previous"]["result_sha256"]
                    and prior["archive"]["sha256"] == config["previous"]["archive_sha256"]
                    and len(config["previous"]["independent_readback_sha256"]) == 64,
                    "Previous independently retained task binding changed")
        step = steps(protocol)[index]
        require(step == config["step"], "Frozen task or exact update interval changed")
        envelope["step"] = step
        shutil.copytree(frozen, task / "frozen-audit")
        shutil.copyfile(shared / "BUNDLE.tar.xz", task / "BUNDLE.tar.xz")
        before = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {before[0]})
        envelope["affinity"] = {"before": before, "actual": sorted(os.sched_getaffinity(0))}
        require(len(os.sched_getaffinity(0)) == 1, "Single CPU affinity unavailable")
        env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0", PYTHONUNBUFFERED="1", PYTHONPATH=str(frozen / "source"))
        probe = task / "runtime_probe.py"
        probe.write_text("import json,pathlib,sys,torch\nfrom " + PACKAGE + ".temporal_fitting_contract_v2 import validate_runtime\n"
                         "torch.set_num_threads(1)\ntorch.set_num_interop_threads(1)\ntorch.use_deterministic_algorithms(True)\n"
                         "pathlib.Path(sys.argv[1]).write_text(json.dumps(validate_runtime(),sort_keys=True,indent=2)+'\\n')\n")
        envelope["phases"]["runtime"] = run_child(task, "runtime_probe", [sys.executable, "-B", str(probe), str(task / "ACTUAL_ENVIRONMENT.json")], frozen / "source", env, 30)
        require(envelope["phases"]["runtime"]["status"] == "complete", "Runtime probe failed")
        actual = json.loads((task / "ACTUAL_ENVIRONMENT.json").read_bytes())
        require(len(actual) == 18 and (index == 0 or actual == config["expected_environment"]), "Actual new runtime profile changed")
        envelope["actual_environment"] = actual
        command = command_for(config, shared, step, task, actual)
        envelope["science_started"] = True
        envelope["phases"]["science"] = run_child(task, "science_process", command, frozen / "source", env, step["seconds"])
        receipt = task / "scientific_result" / step["receipt"]
        if receipt.is_file():
            envelope["scientific_result_sha256"] = sha(receipt)
            write("SCIENCE_RECEIPT_INDEX.json", {"schema": "hepta.temporal-v2.scientific-receipt-index.v1",
                  "source_sha256": SOURCE, "step_index": index, "receipt_present": True,
                  "original_receipt_path_in_archive": "scientific_result/" + step["receipt"],
                  "original_receipt_bytes": receipt.stat().st_size,
                  "original_receipt_sha256": envelope["scientific_result_sha256"],
                  "full_receipt_retained_in_complete_archive": True,
                  "index_is_not_a_scientific_acceptance": True})
        require(envelope["phases"]["science"]["status"] == "complete" and receipt.is_file(), "Scientific task failed or receipt missing")
        result = json.loads(receipt.read_bytes())
        envelope["scientific_file_count"] = verify_result(step, receipt.parent, result, actual, config.get("qualified", {}).get("result_sha256"))
        verify_bundle(frozen, payload)
        verify_bundle(task / "frozen-audit", payload)
        envelope["scientific_success"] = True
    except BaseException as exc:
        envelope["failure"] = {"exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    if not Path("SCIENCE_RECEIPT_INDEX.json").exists():
        write("SCIENCE_RECEIPT_INDEX.json", {"schema": "hepta.temporal-v2.scientific-receipt-index.v1",
              "status": "no_complete_scientific_receipt", "source_sha256": SOURCE,
              "step_index": index, "receipt_present": False, "failed_partial_tree_retained": True,
              "index_is_not_a_scientific_acceptance": True})
    envelope["seconds_before_retention"] = time.perf_counter() - began
    write(task / "BEFORE_RETENTION.json", envelope)
    try:
        envelope["archive"] = retain(task, began)
    except BaseException as exc:
        envelope["archive"] = {"status": "incomplete", "failure": {"exception": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}}
    for i in range(PART_COUNT):
        path = Path(f"ndu.part{i:02d}")
        if not path.exists():
            path.write_bytes(b"")
    envelope["parts"] = [{"path": f"ndu.part{i:02d}", "bytes": Path(f"ndu.part{i:02d}").stat().st_size,
                          "sha256": sha(f"ndu.part{i:02d}")} for i in range(PART_COUNT)]
    envelope["fully_retained_success"] = envelope["scientific_success"] and envelope["archive"]["status"] == "complete"
    envelope["wall_seconds"] = time.perf_counter() - began
    envelope["declared_artifacts"] = ARTIFACTS
    write("NDU_RESULT.json", envelope)
    with (shared / "receipts" / f"step-{index:03d}.json").open("xb") as receipt_stream:
        receipt_stream.write(Path("NDU_RESULT.json").read_bytes())
        receipt_stream.flush()
        os.fsync(receipt_stream.fileno())
    sync_dir(shared / "receipts")
    print(json.dumps({"step_index": index, "scientific_success": envelope["scientific_success"],
                      "fully_retained_success": envelope["fully_retained_success"], "receipt_sha256": envelope.get("scientific_result_sha256")}), flush=True)
    return 0 if envelope["fully_retained_success"] else 1
