"""One fixed 624-NFE new8 acquisition; trained old8 coefficients frozen first."""
import hashlib
import json
import math
import struct
import os
from pathlib import Path
import resource
import sys

sys.dont_write_bytecode = True
SOURCE_COMMIT = "7581f7a786372f26543de45f2ebab39d6fad2f9b"
POLICY_COMMIT = "95a5dde9715957e275ef58dea984a33b2132ec99"
POLICY_FILE_SHA = "fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"
COEFFICIENT_SHA = "a0516ad2de34fcabdab133597c8c6a733cdf32db017075b8feeb4c44ceb6bc16"
ENCODER_ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-encode-7581f7a7-81f0-v2/results")
ENCODER_MANIFEST_SHA = "052af1f12872732622ba2c975949cb15029303b728988c1dad3c6c811cfe94c2"
ASSET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
PREFIX = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2")
FINISH = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-finish-5a5f5233-81f0-v1")
IMAGES = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-public8-cba1d351-20261218-v1")
DEST = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-generate-7581f7a7-81f0-v1")
EXPECTED = {
    "common.py": "01a5cc23d85d4bd3f830e569fce9a74222892ffe",
    "encode_new.py": "4f09922041aa560f4dc28d0c28801a06b65c8431",
    "prefix_plan.py": "db439384e2c8171ceb9297200834cb4fb9c67eb9",
    "run_new.py": "3ae4fd68aa30ce156674df4c4d94953213711553",
    "integrators.py": "07203e54daa46834d3760b614f00d8f5a9e10a7b",
    "PROTOCOL.json": "92e07663fdbf2ab99e9e7b1396c373f7f85593ee",
    "DESIGN_ZH.md": "74f33ef6e9a734dc02157f1f401b55f8cc6b71eb",
}


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def save(path, data):
    with path.open("xb") as handle:
        handle.write(data)


def save_json(path, value):
    save(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576:
    raise ValueError("Input bundle exceeds the explicit one MiB cap")
payload = json.loads(raw)
if (set(payload) != {"source_commit", "files", "launcher_source", "policy_freeze_commit", "policy_original"}
        or payload["source_commit"] != SOURCE_COMMIT or set(payload["files"]) != set(EXPECTED)):
    raise ValueError("Exact reviewed seven-source bundle required")
launcher = payload["launcher_source"].encode()
if len(sys.argv) != 2 or git_blob(launcher) != sys.argv[1]:
    raise ValueError("Reviewed launcher Git blob required")
for name, data in payload["files"].items():
    if not isinstance(data, str) or git_blob(data.encode()) != EXPECTED[name]:
        raise ValueError("Frozen source bytes differ: " + name)
if payload["policy_freeze_commit"] != POLICY_COMMIT:
    raise ValueError("The actual published old8 fit freeze is required")
policy_raw = payload["policy_original"].encode()
if len(policy_raw) > 262144 or hashlib.sha256(policy_raw).hexdigest() != POLICY_FILE_SHA:
    raise ValueError("The exact actual old8 POLICY.json bytes are required")
policy = json.loads(policy_raw)
if (policy.get("schema") != "hepta.three-node-frozen-policy.v1"
        or policy.get("core_source_commit") != "c55224abd408692ab7335276710738d0c22290a4"
        or policy.get("coefficient_sha256") != COEFFICIENT_SHA):
    raise ValueError("A rule manifest cannot replace the fitted two-head policy")
coefficients = []
for name, width in (("head0", 3), ("head1", 2)):
    rows = policy[name]
    if not isinstance(rows, list) or len(rows) != 12:
        raise ValueError("Frozen head row count")
    for row in rows:
        if not isinstance(row, list) or len(row) != width:
            raise ValueError("Frozen head column count")
        for value in row:
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Finite actual float64 head coefficients required")
            coefficients.append(float(value))
coefficient_bytes = struct.pack("<" + "d" * len(coefficients), *coefficients)
if len(coefficients) != 60 or hashlib.sha256(coefficient_bytes).hexdigest() != COEFFICIENT_SHA:
    raise ValueError("Actual C-order head0+head1 float64 bytes differ")
if hashlib.sha256((ENCODER_ROOT / "artifact-manifest.json").read_bytes()).hexdigest() != ENCODER_MANIFEST_SHA:
    raise ValueError("The complete actual one-time new8 encoder manifest is required")
if (sys.platform != "linux" or sys.flags.isolated != 1 or not sys.dont_write_bytecode
        or Path(sys.prefix).resolve() != (ASSET / "venv").resolve()):
    raise ValueError("Exact existing isolated Linux venv required")
cg_rows = Path("/proc/self/cgroup").read_text().splitlines()
cg = [row.split(":", 2)[2] for row in cg_rows if row.startswith("0::")]
if len(cg) != 1:
    raise ValueError("One actual unified cgroup required")
cgroot = Path("/sys/fs/cgroup") / cg[0].lstrip("/")
memory_max = (cgroot / "memory.max").read_text().strip()
cpu_max = (cgroot / "cpu.max").read_text().split()
nice = os.getpriority(os.PRIO_PROCESS, 0)
if (memory_max != "4294967296" or len(cpu_max) != 2
        or cpu_max[0] == "max" or int(cpu_max[0]) != int(cpu_max[1]) or nice != 15):
    raise ValueError("Actual 4GiB / CPU100% / nice15 limits differ from the frozen request")
DEST.mkdir(mode=0o700, exist_ok=False)
sources = DEST / "sources"
sources.mkdir(mode=0o700)
for name, data in payload["files"].items():
    save(sources / name, data.encode())
save(DEST / "LAUNCH.executed.py", launcher)
save(DEST / "POLICY_FROZEN.original.json", policy_raw)
limits = {"memory_max_bytes": int(memory_max), "cpu_max": cpu_max, "nice": nice,
          "sys_prefix": sys.prefix, "isolated": sys.flags.isolated,
          "bytecode_writes_disabled": sys.dont_write_bytecode,
          "rlimit_cpu_observed": list(resource.getrlimit(resource.RLIMIT_CPU)),
          "outer_supervisor_seconds_requested": 660, "source_generation_seconds": 600,
          "source_generator_execution_requested": True}
save_json(DEST / "RUNTIME_LIMITS.json", limits)
save_json(DEST / "SOURCE_BINDING.json", {
    "source_commit": SOURCE_COMMIT, "launcher_git_blob": sys.argv[1],
    "stdin_sha256": hashlib.sha256(raw).hexdigest(), "source_git_blobs": EXPECTED,
    "source_sha256": {name: hashlib.sha256(data.encode()).hexdigest() for name, data in payload["files"].items()},
    "entrypoint": "run_new.py", "generation_dispatch_requested": True, "scoring_dispatch_requested": False,
    "policy_freeze_commit": POLICY_COMMIT, "policy_file_sha256": POLICY_FILE_SHA,
    "actual_head0_head1_float64_sha256": hashlib.sha256(coefficient_bytes).hexdigest(),
    "actual_encoder_manifest_sha256": ENCODER_MANIFEST_SHA,
    "declared_new_decoder_batch_nfe": 624, "declared_new_decoder_sample_nfe": 4992,
    "original_launch_job_id": "1a2892a84c2-774e-54e1",
    "original_future_fence_receipt_git_blob": "8f5bfdb633ec8e8a2abb8ba079c1311df021065f",
    "original_fence_sha256": "dbde16cfee648f2f2d8724e2471276bfa7f4078b8b3d162b6fe8e89e08eb7599",
    "original_historical_execution_outcome": "unknown",
    "original_historical_neural_work_included_in_this_phase_cost": False,
    "original_cost_state": "unquantified_unknown_not_refunded_or_set_to_zero",
    "original_current_process_quiescence_verified": False,
    "old_asset_root_read_only": True, "destination": str(DEST), "runtime": limits,
})
entry_args = [str(sources / "run_new.py"), "--asset-root", str(ASSET), "--prefix-root", str(PREFIX),
              "--finish-root", str(FINISH), "--images-root", str(IMAGES), "--output", str(DEST / "results"),
              "--encoder-root", str(ENCODER_ROOT), "--encoder-manifest-sha256", ENCODER_MANIFEST_SHA,
              "--policy-freeze", str(DEST / "POLICY_FROZEN.original.json"), "--policy-freeze-sha256", POLICY_FILE_SHA]
entry = ("import runpy,sys; sys.dont_write_bytecode=True; "
         "sys.path.insert(0," + repr(str(sources)) + "); "
         "sys.argv=" + repr(entry_args) + "; runpy.run_path(sys.argv[0],run_name='__main__')")
print(json.dumps({"phase": "verified_source_dispatch", "entrypoint": "run_new.py",
                  "source_commit": SOURCE_COMMIT, "destination": str(DEST), "runtime": limits}), flush=True)
os.execv(str(ASSET / "venv/bin/python"), [str(ASSET / "venv/bin/python"), "-I", "-c", entry])
