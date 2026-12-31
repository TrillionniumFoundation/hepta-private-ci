"""One bounded diagnostic; no fit or altered original scientific acceptance."""
from pathlib import Path
import os
import resource
import sys
import time

from rog_runtime_common import read_regular, require, unique_json

OBJECT = "b949-quadratic-cache-backend-diagnostic-20261230-r1"
ROOT = Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-cache-backend-diagnostic-20261230-r1")
STAGING = ROOT / "staging"
FROZEN = ROOT / "frozen"
ORIGINAL_WORK = Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-independent-rog-20261230-r3/output/quadratic_work")
ENV_ROOT = Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-isolated-cpu-env-20261230-r2")
VENV = ENV_ROOT / "venv"
PYTHON = VENV / "bin/python"
INTERPRETER = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
ENV_MANIFEST = ENV_ROOT / "receipts/ENVIRONMENT_FILES.json"
ENV_PIN = {"bytes": 3324810, "sha256": "c1c71247ebfc5bd8741efc2d846af4be21bf61f3387d491d984628bd1c3b4fd1"}
PROTOCOL_REL = "research/decentralized_cell_continual_20261229_b949/diagnostics/quadratic_lift_protocol"
R3_CACHE = "5d97e29d1a974e0e9ac5284cd5b91c46070e25a6832f03e49dc897e52347faa3"
OLD_CACHE = "a2fdae3e1a334b5af99f29ce9da6c70e953a50f12adde34dcf5b423f5795b5cd"
SEED = 2941
BATCHES, ROWS, WIDTH = 100, 512, 32
HIDDEN_BYTES, LABEL_BYTES = ROWS * WIDTH * 4, ROWS * 8
SOURCE_NAMES = frozenset({
    "cache_contract.py", "cache_capture.py", "cache_compare.py", "cache_coordinator.py",
    "cache_trace.py", "cache_stage.py", "test_cache_controls.py",
    "rog_process_guard.py", "rog_runtime_common.py", "SOURCE_INPUTS.json"})
LIMITS = {
    "provider_wall_seconds": 120, "guard_wall_seconds": 110, "work_wall_seconds": 100,
    "cpu_quota_percent": 200, "memory_max_bytes": 16 << 30, "affinity": [0, 1], "nice": 15,
    "per_process_cpu_soft_seconds": 100, "per_process_cpu_hard_seconds": 105,
    "per_process_as_bytes": 16 << 30, "per_process_fsize_bytes": 4 << 20,
    "polled_process_rss_bytes": 1 << 30, "accounted_numeric_bytes": 128 << 20,
    "artifact_files": 64, "artifact_total_bytes": 32 << 20,
    "collection_zip_maximum_bytes": 34 << 20, "working_tree_bytes": 64 << 20,
    "maximum_forward_attempts": 200, "per_arm_forward_attempts": 100,
    "fit_calls": 0, "backward_calls": 0, "validation_forward_calls": 0}
QUALIFY_LIMITS = {"provider_wall_seconds": 45, "guard_wall_seconds": 40,
                  "memory_max_bytes": 1 << 30, "maximum_forward_attempts": 0}


def environment(arm):
    require(arm in ("A", "B"), "unknown arm")
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
           "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
                 "RAYON_NUM_THREADS"):
        env[name] = "2"
    if arm == "B":
        env["ATEN_CPU_CAPABILITY"] = "default"
    return env


def check_clock(started_ns, seconds=100):
    require(type(started_ns) is int and 0 <= time.monotonic_ns() - started_ns
            < seconds * 1_000_000_000, "same absolute diagnostic clock expired")


def apply_limits():
    require(sys.platform == "linux" and sys.byteorder == "little", "Linux little-endian required")
    require({0, 1} <= os.sched_getaffinity(0), "original two logical CPUs unavailable")
    os.sched_setaffinity(0, {0, 1})
    bounds = {
        "CPU": (resource.RLIMIT_CPU, (100, 105)),
        "AS": (resource.RLIMIT_AS, (16 << 30, 16 << 30)),
        "FSIZE": (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
        "CORE": (resource.RLIMIT_CORE, (0, 0))}
    for key, (kind, value) in bounds.items():
        resource.setrlimit(kind, value)
        require(resource.getrlimit(kind) == value, "RLIMIT differs: " + key)
    return {key: list(resource.getrlimit(kind)) for key, (kind, _) in bounds.items()}


def read_run(path, digest, *, admitted):
    raw, pin = read_regular(path, 128 << 10)
    require(pin["sha256"] == digest, "exact request SHA differs")
    run = unique_json(raw)
    require(run["schema"] == "hepta.cache-backend-diagnostic.v1" and run["execution_object"] == OBJECT,
            "diagnostic namespace differs")
    require(run["root"] == str(ROOT) and run["resources"] == LIMITS
            and run["qualification_resources"] == QUALIFY_LIMITS, "fixed object/resource fields differ")
    require(run["seed"] == SEED and run["old_cache_sha256"] == OLD_CACHE
            and run["r3_cache_sha256"] == R3_CACHE and run["attempts"] == 1,
            "fixed seed/cache/single-attempt fields differ")
    require(run["interpreter"] == {"path": str(PYTHON), **INTERPRETER}
            and run["environment_manifest"] == {"path": str(ENV_MANIFEST), **ENV_PIN},
            "installed interpreter/environment binding differs")
    require(set(run["sources"]) == SOURCE_NAMES, "complete diagnostic source roster required")
    require(run["forward_order"] == ["A:100", "r3_exact_gate", "B:100"]
            and run["capability_gate_before_any_model_call"] is True
            and run["dependency_installation"] is False, "fixed execution order differs")
    if admitted:
        require(run["run_admitted"] is True
                and run["review_status"] == "ROOT_FINAL_RUN_REVIEW_PASSED",
                "science is not admitted by this source draft")
    return run, raw


def verify_sources(run, check=lambda: None):
    rows = {}
    for name in sorted(SOURCE_NAMES):
        _, rows[name] = read_regular(STAGING / name, 256 << 10,
                                    expected=run["sources"][name], retain=False, check=check)
    return rows


def frozen_manifest(run):
    raw, _ = read_regular(STAGING / "SOURCE_INPUTS.json", 128 << 10,
                          expected=run["sources"]["SOURCE_INPUTS.json"])
    manifest = unique_json(raw)
    rows = manifest["files"]
    require(manifest["schema"] == "hepta.cache-backend-frozen-inputs.v1"
            and manifest["source_root"] == str(ORIGINAL_WORK) and len(rows) == 43,
            "exact original 43-file namespace differs")
    paths = [row["path"] for row in rows]
    require(len(set(paths)) == 43 and paths == sorted(paths), "duplicate or unsorted original path")
    for row in rows:
        path = Path(row["path"])
        require(not path.is_absolute() and ".." not in path.parts and str(path) == row["path"],
                "original relative path differs")
    return manifest


def verify_inputs(run, check=lambda: None):
    manifest = frozen_manifest(run)
    actual = set()
    for directory, dirs, files in os.walk(FROZEN, followlinks=False):
        check()
        for name in dirs:
            require(not (Path(directory) / name).is_symlink(), "redirected frozen directory")
        for name in files:
            actual.add((Path(directory) / name).relative_to(FROZEN).as_posix())
    require(actual == {row["path"] for row in manifest["files"]}, "frozen namespace changed")
    for row in manifest["files"]:
        read_regular(FROZEN / row["path"], 2 << 20, expected=row, retain=False, check=check)
    return {"files": len(manifest["files"]), "bytes": sum(row["bytes"] for row in manifest["files"]),
            "all_exact": True}


def static_torch_configuration(value):
    raw = value["torch_config"]
    require(type(raw) is str, "Torch configuration must be complete text")
    marker = "CPU capability usage: "
    lines = raw.splitlines(keepends=True)
    matches = [index for index, line in enumerate(lines) if marker in line]
    require(len(matches) == 1, "one explicit runtime CPU capability configuration line required")
    index = matches[0]
    before, tail = lines[index].split(marker, 1)
    capability = tail.rstrip("\r\n")
    require(before.strip() == "-" and capability == value["capability"],
            "configuration capability must equal the actual runtime API observation")
    ending = tail[len(capability):]
    lines[index] = before + marker + "<effective-runtime-capability>" + ending
    return "".join(lines)


def check_capabilities(a, b):
    for arm, value in (("A", a), ("B", b)):
        require(value["arm"] == arm and value["model_forward_calls"] == 0
                and value["fit_calls"] == 0, "preflight was not zero-model")
        require(value["torch_threads"] == 2 and value["torch_interop_threads"] == 1
                and value["affinity"] == [0, 1]
                and value["torch_default_dtype"] == "torch.float32"
                and value["deterministic"] is True and value["grad_enabled"] is False,
                "preflight thread/dtype/affinity differs")
        require(value["blas_pools"] and all(p["num_threads"] == 2 for p in value["blas_pools"]),
                "preflight actual BLAS threads differ")
    require(a["override"] is None and b["override"] == "default"
            and b["capability"] == "DEFAULT" and a["capability"] != b["capability"],
            "B must be supported and actually distinct before any model call")
    require(static_torch_configuration(a) == static_torch_configuration(b),
            "non-dispatch Torch configuration differs")
    for key in ("python", "torch", "numpy", "torch_git", "blas_pools",
                "python_executable", "platform", "processor"):
        require(a[key] == b[key], "non-dispatch environment differs: " + key)


def permit_b(a):
    require(a["status"] == "CAPTURE_COMPLETE" and a["arm"] == "A"
            and a["forward_attempts"] == a["forward_completed"] == BATCHES
            and a["cache"]["cache_sha256"] == R3_CACHE
            and a["raw_cache_sha256"] == R3_CACHE
            and a["frozen_state_before"] == a["frozen_state_after"],
            "A did not exactly reproduce r3; B is prohibited")


def peer_identity(a, b):
    for key in ("windows", "frozen_state_before", "frozen_state_after",
                "scalar_hex", "model_parameters", "raw_schema", "input_files"):
        require(a[key] == b[key], "A/B non-dispatch binding differs: " + key)
