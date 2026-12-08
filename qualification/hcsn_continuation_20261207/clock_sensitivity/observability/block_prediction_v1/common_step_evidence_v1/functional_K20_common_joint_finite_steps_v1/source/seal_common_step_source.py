"""Create and roundtrip a complete source-only packet; no numerical import."""
import ast
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
COMMIT = "cefc098330bd2ba0c09fda65053cf9eebaeffe23"
NUMERICAL = ("block_math.py", "k20_inputs.py", "gn_trial.py", "step_journal.py",
    "joint_step_inputs.py", "joint_step_trial.py", "joint_step_evidence.py", "evaluate_joint_steps.py",
    "common_step_inputs.py", "common_step_trial.py", "common_step_evidence.py", "evaluate_common_steps.py")
FILES = NUMERICAL + ("prepare_common_step_inputs.py", "seal_common_step_source.py",
    "COMMON_STEP_INPUTS.json", "COMMON_STEP_INPUTS_PREPARATION.json", "COMMON_STEP_READER_PREFLIGHT.json",
    "COMMON_STEP_DRIVER_PREFLIGHT.json", "COMMON_STEP_OPERATION_BUDGET.json", "COMMON_STEP_PROTOCOL.zh-CN.md",
    "JOINT_STEP_INPUTS.json", "JOINT_STEP_COLLECTION.json", "COMMON_PROTECTION_COMPLETE_COST.json",
    "COMMON_PROTECTION_METADATA_AUDIT.json", "COMMON_PROTECTION_SOURCE_PINS.json", "UPSTREAM_COST_LEDGER.json",
    "GN_TRAIN_LABEL_ACCOUNTING.json", "K20_COLLECTION.json", "GN_BCD_COLLECTION.json", "GN_PROTECTION_COLLECTION.json",
    "QR_BOUND_COLLECTION.json", "CURVATURE_COLLECTION.json")


def main():
    began, cpu = time.perf_counter(), time.process_time()
    git_root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip())
    relative = HERE.relative_to(git_root.resolve())
    originals = {name: (HERE / name).read_bytes() for name in FILES}
    preflight = []
    for name in NUMERICAL:
        expected = subprocess.check_output(["git", "show", COMMIT + ":" + str(relative / name)], cwd=HERE)
        if expected != originals[name]:
            raise ValueError("exact committed numerical source bytes: " + name)
        ast.parse(originals[name], filename=name)
        preflight.append({"name": name, "bytes": len(expected), "sha256": hashlib.sha256(expected).hexdigest()})
    static = {"schema": "hepta.common-step-complete-AST-preflight.v1", "numerical_source_commit": COMMIT,
        "files": preflight, "imports_executed": 0, "numeric_arrays_opened": 0, "new_model_calls": 0,
        "wall_seconds_before_packet": time.perf_counter() - began, "CPU_seconds_before_packet": time.process_time() - cpu}
    static_raw = (json.dumps(static, indent=2) + "\n").encode()
    with (HERE / "COMMON_STEP_COMPLETE_PREFLIGHT.json").open("xb") as stream:
        stream.write(static_raw)
    originals["COMMON_STEP_COMPLETE_PREFLIGHT.json"] = static_raw
    pins = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in originals.items()}
    manifest = {"schema": "hepta.sealed-common-direction-finite-step-source.v1", "numerical_source_commit": COMMIT,
        "files": pins, "complete_numerical_module_closure": list(NUMERICAL),
        "source_only_packet": True, "new_numerical_execution": 0, "requires_exact_source_review_before_execution": True}
    raw = (json.dumps(manifest, indent=2) + "\n").encode()
    with (HERE / "COMMON_STEP_SOURCE_PINS.json").open("xb") as stream:
        stream.write(raw)
    originals["COMMON_STEP_SOURCE_PINS.json"] = raw
    directory = Path("/tmp/hepta-dynamics-20261208-transport/common-step-source-v1")
    directory.mkdir(exist_ok=False)
    packet = directory / "common_step_source_v1.tar.gz"
    with packet.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for name, value in sorted(originals.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(value), 0o644, 0
                archive.addfile(info, io.BytesIO(value))
    payload = packet.read_bytes()
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        if len(archive.getmembers()) != len(originals) or set(archive.getnames()) != set(originals):
            raise ValueError("complete flat source packet roster")
        for name, value in originals.items():
            if archive.extractfile(name).read() != value:
                raise ValueError("full source byte readback: " + name)
    receipt = {"schema": "hepta.common-step-source-only-packet.v1", "numerical_source_commit": COMMIT,
        "manifest_bytes": len(raw), "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "packet_path": str(packet), "packet_bytes": len(payload), "packet_sha256": hashlib.sha256(payload).hexdigest(),
        "members": len(originals), "complete_uncompressed_member_bytes": sum(map(len, originals.values())),
        "all_members_exact_readback": True, "numerical_modules_imported": 0, "new_NPZ_fit_direction_future": 0,
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with (HERE / "COMMON_STEP_SOURCE_PACKET.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
