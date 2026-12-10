"""Invoke the real fixed official generator; do not run generated programs."""
from dataclasses import asdict
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

from locked_http import PinnedHttp

ROOT = Path(__file__).resolve().parent
WORK = Path(sys.argv[1]).resolve()
from frozen_inputs import PINS
OUT = WORK / "generation"
OUT.mkdir(exist_ok=False)
official_root = WORK / "official-source"
selection_raw = (WORK / "REGENERATED_FIXED_PANEL.json").read_bytes()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(name, raw):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
    path.chmod(0o600)
    return identity(raw)


def write_json(name, value):
    return write(name, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def official_identity():
    result = {}
    for name, pin in PINS["official"]["files"].items():
        raw = (official_root / name).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(len(raw) == pin["bytes"] and actual == pin["git_blob"], "official source: " + name)
        result[name] = identity(raw)
    return result


status = "FAILED"
outcomes = []
transport = None
started = time.monotonic_ns()
started_cpu = time.process_time_ns()
try:
    require(sys.version_info[:3] == (3, 12, 8) and platform.machine() == "x86_64", "fixed interpreter/machine")
    require(identity(selection_raw) == PINS["fixed_panel"], "actual prepared panel bytes")
    panel = json.loads(selection_raw)
    groups = panel["repositories"]
    require(len(groups) == 11 and all(group["selected"] is not None for group in groups), "frozen eleven rows")
    outcomes = [{"repository": group["repository"], "physical_row": group["selected"]["physical_row"],
                 "original_instance_id": group["selected"]["instance_id"], "status": "NOT_CALLED"}
                for group in groups]
    source_before = official_identity()
    write_json("OFFICIAL_SOURCE_BEFORE.json", source_before)
    actual_versions = {name: importlib.metadata.version(name) for name in PINS["packages"]}
    require(actual_versions == {name: item["version"] for name, item in PINS["packages"].items()}, "installed dependency versions")
    write_json("DEPENDENCY_VERSIONS.json", actual_versions)
    # The verified original package is imported normally, including __init__.
    # A clean preparation directory contains no .env files and no model keys.
    directories = set()
    for start in [official_root / "swebench/harness", official_root / "swebench/collect", Path.cwd()]:
        directories.update([start, *start.parents])
    for directory in directories:
        require(not (directory / ".env").exists(), "implicit dotenv input")
    write_json("DOTENV_SEARCH.json", {"paths": sorted(str(path / ".env") for path in directories), "present": False})
    sys.path.insert(0, str(official_root))
    transport = PinnedHttp(PINS["resources"], OUT / "http")
    import_start = time.monotonic_ns()
    import_cpu = time.process_time_ns()
    module = importlib.import_module("swebench.harness.test_spec")
    require(Path(module.__file__).resolve() == official_root / "swebench/harness/test_spec.py", "actual original module")
    require(Path(module.make_test_spec.__code__.co_filename).resolve() == official_root / "swebench/harness/test_spec.py",
            "actual original function")
    write_json("IMPORT.json", {"wall_ns": time.monotonic_ns() - import_start,
                              "cpu_ns": time.process_time_ns() - import_cpu,
                              "module_file": str(module.__file__), "architecture": platform.machine()})
    for index, group in enumerate(groups):
        selected = group["selected"]
        instance = selected["instance"]
        outcome = outcomes[index]
        row_dir = f"row-{selected['physical_row']:04d}"
        transport.active_instance = selected["instance_id"]
        outcome.update(status="ROW_STARTED", row_started_unix_ns=time.time_ns())
        write_json(row_dir + "/START.json", outcome)
        call_start = time.monotonic_ns()
        call_cpu = time.process_time_ns()
        http_start = len(transport.calls)
        try:
            before_instance = json.dumps(instance, ensure_ascii=False, separators=(",", ":"))
            function_start = time.monotonic_ns()
            function_cpu = time.process_time_ns()
            outcome["invocation_started"] = True
            try:
                spec = module.make_test_spec(instance)
            finally:
                outcome.update(function_wall_ns=time.monotonic_ns() - function_start,
                               function_cpu_ns=time.process_time_ns() - function_cpu)
            outcome["function_returned"] = True
            require(json.dumps(instance, ensure_ascii=False, separators=(",", ":")) == before_instance, "generator mutated input")
            require(spec.instance_id == instance["instance_id"].lower() and spec.repo == instance["repo"].lower(),
                    "official normalized identity")
            require(spec.version == instance["version"] and spec.arch == "x86_64", "version/architecture")
            expected_tests = {name: json.loads(instance[name]) if isinstance(instance[name], str) else instance[name]
                              for name in ["FAIL_TO_PASS", "PASS_TO_PASS"]}
            require(spec.FAIL_TO_PASS == expected_tests["FAIL_TO_PASS"]
                    and spec.PASS_TO_PASS == expected_tests["PASS_TO_PASS"], "exact decoded original test lists")
            write_json(row_dir + "/TEST_LIST_BINDING.json", {
                name: {"raw_type": type(instance[name]).__name__,
                       "raw_json": identity(json.dumps(instance[name], ensure_ascii=False, separators=(",", ":")).encode()),
                       "decoded_json": identity(json.dumps(expected_tests[name], ensure_ascii=False, separators=(",", ":")).encode())}
                for name in expected_tests})
            artifacts = {"test_spec": write_json(row_dir + "/TEST_SPEC.json", asdict(spec))}
            for name, text in [("setup_env.sh", spec.setup_env_script), ("setup_repo.sh", spec.install_repo_script),
                               ("eval.sh", spec.eval_script), ("base.Dockerfile", spec.base_dockerfile),
                               ("env.Dockerfile", spec.env_dockerfile), ("instance.Dockerfile", spec.instance_dockerfile)]:
                artifacts[name] = write(row_dir + "/" + name, text.encode())
            outcome.update(status="GENERATED", artifacts=artifacts, official_instance_id=spec.instance_id,
                           official_repository=spec.repo, original_identity_equal=(spec.instance_id == instance["instance_id"]
                                                                                 and spec.repo == instance["repo"]),
                           official_platform=spec.platform, mutable_image_tags=[spec.base_image_key, spec.env_image_key,
                                                                                spec.instance_image_key],
                           image_digest_verified=False, producer_patch_bound=False, physical_meter_verified=False)
        except Exception as error:
            outcome.update(status="GENERATOR_OR_OUTPUT_REFUSAL", error_type=type(error).__name__, error=str(error))
            write(row_dir + "/FAILURE.txt", traceback.format_exc().encode())
        finally:
            outcome.update(row_wall_ns=time.monotonic_ns() - call_start, row_cpu_ns=time.process_time_ns() - call_cpu,
                           actual_http_calls=len(transport.calls) - http_start)
            transport.active_instance = None
            write_json(row_dir + "/RESULT.json", outcome)
    require(official_identity() == source_before, "official source changed")
    write_json("OFFICIAL_SOURCE_AFTER.json", official_identity())
    loaded = {}
    for name, item in sorted(sys.modules.items()):
        filename = getattr(item, "__file__", None)
        if filename and Path(filename).is_file():
            path = Path(filename).resolve()
            loaded[name] = {"path": str(path), **identity(path.read_bytes())}
    write_json("LOADED_MODULES.json", loaded)
    require(len(outcomes) == 11 and all(item["status"] == "GENERATED" for item in outcomes), "not all frozen functions generated")
    require(len(transport.calls) == 5 and all(call.get("verified") for call in transport.calls), "actual fixed resource calls")
    status = "OFFICIAL_GENERATION_VERIFIED_NO_TASK_EXECUTION"
except Exception:
    write("GLOBAL_FAILURE.txt", traceback.format_exc().encode())
    print(traceback.format_exc())
finally:
    write_json("RESULT.json", {"status": status, "outcomes": outcomes,
                               "wall_ns": time.monotonic_ns() - started, "cpu_ns": time.process_time_ns() - started_cpu,
                               "official_function_calls_started": sum(bool(item.get("invocation_started")) for item in outcomes),
                               "http_calls": [] if transport is None else transport.calls,
                               "task_executions": 0, "model_executions": 0, "docker_executions": 0,
                               "execution_permitted": False, "training_permitted": False, "payment_permitted": False,
                               "adoption_permitted": False, "producer_patch_bound": False, "physical_meter_verified": False,
                               "row_cost_scope": "Whole row handling including output properties, validation, serialization and file writes; function_wall_ns/function_cpu_ns cover only the actual make_test_spec invocation, including a raised invocation",
                               "scope": "Original functions generated strings; no generated program executed"})
sys.exit(0 if status == "OFFICIAL_GENERATION_VERIFIED_NO_TASK_EXECUTION" else 1)
