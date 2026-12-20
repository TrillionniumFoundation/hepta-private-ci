"""Run a frozen seven-cell audit bundle in an ephemeral CPU workspace.

Use build_cloud_job.py to replace the two payload constants. The generated
single-file job retains sources, raw results and logs; no provider API is used.
"""

import base64
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tarfile
import time
import traceback
import zipfile


SOURCE_B64 = "__FROZEN_SOURCE_BASE64__"
SOURCE_SHA256 = "__FROZEN_SOURCE_SHA256__"
NUMPY_VERSION = "2.3.5"
RUN_SUITE = "__RUN_SUITE__"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def stage(name, command, timeout, work, env, records):
    started = time.perf_counter()
    stdout = work / "evidence" / (name + ".stdout.log")
    stderr = work / "evidence" / (name + ".stderr.log")
    timed_out = False
    with stdout.open("wb") as out, stderr.open("wb") as err:
        process = subprocess.Popen(
            command, cwd=work, env=env, stdout=out, stderr=err,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                code = process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait(timeout=3)
    record = dict(
        stage=name, command=command, exit_code=code,
        timed_out=timed_out, wall_seconds=time.perf_counter() - started,
        stdout=str(stdout.relative_to(work)), stderr=str(stderr.relative_to(work)),
    )
    records.append(record)
    print(json.dumps(record), flush=True)
    if code != 0 or timed_out:
        raise RuntimeError("stage did not complete: " + name)


def unpack_sources(work):
    raw = base64.b64decode(SOURCE_B64, validate=True)
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("source payload digest differs")
    source = work / "source"
    source.mkdir()
    with zipfile.ZipFile(io.BytesIO(lzma.decompress(raw))) as archive:
        for member in archive.infolist():
            path = Path(member.filename)
            if path.is_absolute() or ".." in path.parts or member.is_dir():
                raise ValueError("invalid frozen source entry")
            target = source / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
    manifest = json.loads((source / "SOURCE_MANIFEST.json").read_text())
    for name, expected in manifest["files"].items():
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen source file differs: " + name)
    return source, manifest


def execute(work, records):
    source, manifest = unpack_sources(work)
    env = dict(os.environ)
    env.update(
        OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=str(source / "scripts"),
    )
    probe = subprocess.run(
        [sys.executable, "-c", "import numpy; print(numpy.__version__)"],
        capture_output=True, text=True, timeout=15, env=env,
    )
    write_json(work / "evidence" / "dependency_probe.json", dict(
        returncode=probe.returncode, stdout=probe.stdout, stderr=probe.stderr,
    ))
    if probe.returncode != 0 or probe.stdout.strip() != NUMPY_VERSION:
        dependency_dir = work / "numpy_dependency"
        stage("install_numpy", [
            sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
            "--no-deps", "--only-binary=:all:", "--target", str(dependency_dir),
            "numpy==" + NUMPY_VERSION,
        ], 75, work, env, records)
        env["PYTHONPATH"] = str(dependency_dir) + os.pathsep + env["PYTHONPATH"]
    stage("environment", [sys.executable, "-c", (
        "import json,platform,numpy as np; "
        "assert np.__version__ == '2.3.5'; "
        "print(json.dumps(dict(python=platform.python_version(),"
        "numpy=np.__version__,platform=platform.platform()))); "
        "np.show_config()"
    )], 15, work, env, records)
    test_modules = [
        "hepta_pred1.test_models",
        "hepta_cells.test_dependency_integration",
        "hepta_cells.test_semantic_numerics",
        "hepta_cells.test_temporal_numerics",
        "hepta_cells.test_improvement_confirmation",
    ]
    if (source / "scripts" / "hepta_cells" / "test_group_adoption.py").exists():
        test_modules.append("hepta_cells.test_group_adoption")
    stage("unit_tests", [
        sys.executable, "-B", "-m", "unittest", "-v",
        *test_modules,
    ], 180, work, env, records)
    for name, module, timeout in (
        ("population", "population_closure", 60),
        ("differentiation", "differentiation_reference", 60),
        ("improvement", "improvement_study", 270),
    ):
        if name == "improvement" and RUN_SUITE == "owner":
            continue
        command = [sys.executable, "-B", "-m", "hepta_cells." + module,
                   "--output", str(work / "evidence" / name)]
        if name == "improvement":
            command += ["--plan", str(source / "research" /
                "seven_cell_audit_20261219" / "improvement_plan.json")]
        stage(name, command, timeout, work, env, records)
    required = ["population/report.json", "differentiation/RESULT.json"]
    if RUN_SUITE == "full":
        required += ["improvement/RESULT.json", "improvement/SEALED_PROGRAMS.json",
                     "improvement/SEALED_MODELS.json"]
    for relative in required:
        if not (work / "evidence" / relative).is_file():
            raise RuntimeError("required result absent: " + relative)
    return manifest


def main():
    work = Path.cwd().resolve()
    (work / "evidence").mkdir()
    started = time.perf_counter()
    records, manifest = [], None
    status, error = "COMPLETED", None
    try:
        manifest = execute(work, records)
    except Exception:
        status, error = "FAILED", traceback.format_exc()
    report = dict(
        schema="hepta.seven-cell-audit-run.v1", status=status, suite=RUN_SUITE,
        source_payload_sha256=SOURCE_SHA256, source_manifest=manifest,
        stages=records, error=error, wall_seconds=time.perf_counter() - started,
        python=platform.python_version(),
        scope="frozen Python reference implementation; synthetic tasks; no native adoption or RSI efficacy claim",
    )
    write_json(work / "evidence" / "run.json", report)
    write_json(work / "evidence" / "MANIFEST.json", {
        str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((work / "evidence").rglob("*")) if p.is_file()
    })
    artifact = work / "evidence.tar.gz"
    with tarfile.open(artifact, "w:gz") as archive:
        for name in ("source", "evidence"):
            if (work / name).exists():
                archive.add(work / name, arcname=name)
    report["evidence_artifact"] = dict(
        name=artifact.name, bytes=artifact.stat().st_size,
        sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),
    )
    write_json(work / "result.json", report)
    print(json.dumps(dict(status=status, wall_seconds=report["wall_seconds"],
                         artifact=report["evidence_artifact"])), flush=True)
    return 0 if status == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
