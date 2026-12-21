"""Replay the unchanged study from the published ZIP into a new Linux directory."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import subprocess
import sys
import time
import zipfile

ARCHIVE = "b7c853f4a8113b3ce75627a86d099dd62701bac786165ced8aa1db8bb4bdb774"
SOURCE = "5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331"
PROTOCOL = "fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34"
PUBLICATION = "11ff7131961e1ced5de05c59c79c6e90e90f82e1"
PREFIX = "regularization_v2_reproduction/"
ENTRY = "research/seven_cell_audit_20261220_continuation/learning_regularization/run.py"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not sys.dont_write_bytecode or sys.platform != "linux" or sys.version_info < (3, 12):
        parser.error("use python -B on Linux with Python >= 3.12")
    if importlib.metadata.version("numpy") != "2.3.5":
        parser.error("this profile fixes NumPy 2.3.5")
    archive, output = args.archive.resolve(strict=True), args.output.resolve()
    if sha(archive) != ARCHIVE:
        parser.error("archive bytes differ")
    output.mkdir(parents=True, exist_ok=False)
    source_input, study, logs = output / "source_input", output / "study", output / "logs"
    logs.mkdir()
    start, cpu = time.monotonic_ns(), resource.getrusage(resource.RUSAGE_CHILDREN)
    metadata = {
        "schema": "hepta.formal-v2.portable-replay.v1",
        "purpose": "portable_launcher_functional_verification",
        "new_independent_confirmation": False, "automatic_retry": False,
        "parameter_tuning": False, "archive_sha256": ARCHIVE,
        "source_pin": SOURCE, "protocol_pin": PROTOCOL,
        "launcher_sha256": sha(__file__), "python": sys.version,
        "numpy": "2.3.5", "platform": platform.platform(),
        "fit_processes": 1, "blas_threads_per_process": 1,
        "cost_scope": "source extraction and all phases; excludes initial archive hash and later packaging",
    }
    save(output / "REPLAY_PROTOCOL.json", metadata)
    env = dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[name] = "1"
    receipts = []

    def phase(name, *extra):
        entry = source_input / ENTRY if name == "initialize" else study / "source" / ENTRY
        command = [sys.executable, "-B", str(entry), "--phase", name, "--root", str(study)]
        if name == "initialize":
            command += ["--repo", str(source_input), "--publication", PUBLICATION]
        else:
            command += ["--source-pin", SOURCE]
        command += list(extra)
        stamp = time.monotonic_ns()
        with (logs / (name + ".stdout")).open("xb") as out, (logs / (name + ".stderr")).open("xb") as err:
            proc = subprocess.run(command, cwd=output, env=env, stdout=out, stderr=err, check=False)
        receipt = {
            "phase": name, "argv": command, "exit_code": proc.returncode,
            "wall_ns": time.monotonic_ns() - stamp,
            "stdout_sha256": sha(logs / (name + ".stdout")),
            "stderr_sha256": sha(logs / (name + ".stderr")),
        }
        save(logs / (name + ".json"), receipt)
        receipts.append(receipt)
        if proc.returncode:
            raise RuntimeError("retained failed phase: " + name)

    try:
        with zipfile.ZipFile(archive) as z:
            raw = z.read(PREFIX + "SOURCE_MANIFEST.json")
            if hashlib.sha256(raw).hexdigest() != SOURCE:
                raise ValueError("source manifest differs")
            manifest = json.loads(raw)
            if len(manifest["files"]) != 141:
                raise ValueError("source count differs")
            for name, row in manifest["files"].items():
                relative = PurePosixPath(name)
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("source-relative file required")
                data = z.read(PREFIX + "source/" + name)
                if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
                    raise ValueError("source bytes differ: " + name)
                target = source_input / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
        phase("initialize")
        if sha(study / "SOURCE_MANIFEST.json") != SOURCE or sha(study / "PROTOCOL.json") != PROTOCOL:
            raise ValueError("initialized source/protocol differs")
        phase("fixture")
        phase("fit", "--indices", ",".join(map(str, range(24))))
        phase("seal-fit")
        fit = sha(study / "FIT_SEAL.json")
        phase("calibrate", "--fit-pin", fit)
        calibration = sha(study / "CALIBRATION_SEAL.json")
        phase("confirm", "--fit-pin", fit, "--calibration-pin", calibration)
        current = resource.getrusage(resource.RUSAGE_CHILDREN)
        result = {
            **metadata, "status": "completed", "source_files": 141,
            "fit_pin": fit, "calibration_pin": calibration,
            "result_pin": sha(study / "RESULT.json"),
            "wall_ns": time.monotonic_ns() - start,
            "child_user_cpu_seconds": current.ru_utime - cpu.ru_utime,
            "child_system_cpu_seconds": current.ru_stime - cpu.ru_stime,
            "phases": receipts,
        }
        save(output / "REPLAY_RESULT.json", result)
        print(json.dumps(result))
    except BaseException as error:
        save(output / "REPLAY_FAILURE.json", {
            **metadata, "error": repr(error), "phases": receipts,
            "wall_ns": time.monotonic_ns() - start,
        })
        raise


if __name__ == "__main__":
    main()
