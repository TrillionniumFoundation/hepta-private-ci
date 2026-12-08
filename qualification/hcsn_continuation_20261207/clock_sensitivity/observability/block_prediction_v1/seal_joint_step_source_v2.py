"""Create the complete source packet using bytes only, without importing its code."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import time

HERE = Path(__file__).parent
FILES = ("block_math.py", "k20_inputs.py", "gn_trial.py", "step_journal.py",
    "joint_step_inputs.py", "joint_step_trial.py", "joint_step_evidence.py", "evaluate_joint_steps.py",
    "prepare_joint_step_inputs.py", "seal_joint_step_source_v2.py", "JOINT_STEP_INPUTS.json",
    "JOINT_STEP_INPUTS_PREPARATION.json", "JOINT_STEP_READER_PREFLIGHT.json", "JOINT_STEP_DRIVER_PREFLIGHT.json", "JOINT_STEP_TIMING_PREFLIGHT_V2.json",
    "JOINT_FINITE_STEP_PROOF.zh-CN.md", "JOINT_FINITE_STEP_PROTOCOL.zh-CN.md",
    "UPSTREAM_COST_LEDGER.json", "K20_COLLECTION.json", "GN_BCD_COLLECTION.json",
    "GN_PROTECTION_COLLECTION.json", "QR_BOUND_COLLECTION.json", "CURVATURE_COLLECTION.json")


def main():
    began, cpu = time.perf_counter(), time.process_time()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    if commit != "a447d16a797664da7d44794ac6a33d90b0a4e3a0":
        raise ValueError("exact reviewed numerical source commit required")
    originals = {name: (HERE / name).read_bytes() for name in FILES}
    pins = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in originals.items()}
    manifest = {"schema": "hepta.original-GN-joint-step-complete-source.v1", "numerical_source_commit": commit,
        "files": pins, "source_only_packet": True, "new_numerical_execution": 0,
        "execution_requires_root_exact_source_review": True}
    raw = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode()
    with (HERE / "JOINT_STEP_SOURCE_PINS_V2.json").open("xb") as stream:
        stream.write(raw)
    originals["JOINT_STEP_SOURCE_PINS.json"] = raw
    directory = Path("/tmp/hepta-dynamics-20261208-transport/joint-step-source-v2")
    directory.mkdir()
    packet = directory / "joint_step_source_v2.tar.gz"
    with packet.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for name, value in sorted(originals.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(value), 0o644, 0
                archive.addfile(info, io.BytesIO(value))
    payload = packet.read_bytes()
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        if set(archive.getnames()) != set(originals) or len(archive.getmembers()) != len(originals):
            raise ValueError("complete source packet member identity")
        for name, value in originals.items():
            if archive.extractfile(name).read() != value:
                raise ValueError("complete source packet byte readback")
    receipt = {"schema": "hepta.joint-step-source-packet.v1", "numerical_source_commit": commit,
        "source_manifest_bytes": len(raw), "source_manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "packet": str(packet), "packet_bytes": len(payload), "packet_sha256": hashlib.sha256(payload).hexdigest(),
        "members": len(originals), "source_bytes": sum(len(v) for v in originals.values()),
        "all_member_bytes_readback": "PASS", "numerical_arrays_opened": 0, "new_fits": 0,
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with (HERE / "JOINT_STEP_SOURCE_PACKET_V2.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(receipt, allow_nan=False))


if __name__ == "__main__":
    main()
