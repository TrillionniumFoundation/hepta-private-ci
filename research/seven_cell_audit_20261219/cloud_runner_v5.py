"""Common fit-only v5 runner; a thin public wrapper sets JOB_SHARD=0 or 1.

The wrappers use identical source image, protocol and runner body. No private
inputs, saved models or confirmation panels enter the source image.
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
RUNNER_TEMPLATE_SHA256 = "__RUNNER_TEMPLATE_SHA256__"
NUMPY_VERSION = "2.3.5"
EXECUTION_BUDGET_SECONDS = 520
EVIDENCE_RESERVE_SECONDS = 80
TERMINATION_GRACE_SECONDS = 6
EXECUTION_DEADLINE = None


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(name, command, timeout, work, env, records):
    requested = timeout
    timeout = min(timeout, max(0.0, EXECUTION_DEADLINE - time.perf_counter()))
    if timeout <= 0:
        raise TimeoutError("fit budget exhausted; retaining partial evidence")
    started = time.perf_counter()
    stdout, stderr = (
        work / "evidence" / (name + suffix) for suffix in (".stdout.log", ".stderr.log")
    )
    timed_out = False
    with stdout.open("xb") as out, stderr.open("xb") as err:
        process = subprocess.Popen(
            command, cwd=work, env=env, stdout=out, stderr=err, start_new_session=True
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
        stage=name,
        command=command,
        pid=process.pid,
        exit_code=code,
        timed_out=timed_out,
        timeout_seconds=timeout,
        requested_timeout_seconds=requested,
        wall_seconds=time.perf_counter() - started,
        stdout=str(stdout.relative_to(work)),
        stderr=str(stderr.relative_to(work)),
    )
    records.append(record)
    print(json.dumps(record), flush=True)
    if code != 0 or timed_out:
        raise RuntimeError("stage did not complete: " + name)


def unpack_sources(work):
    raw = base64.b64decode(SOURCE_B64, validate=True)
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("source image SHA differs")
    source = work / "source"
    source.mkdir()
    with zipfile.ZipFile(io.BytesIO(lzma.decompress(raw))) as archive:
        names = [item.filename for item in archive.infolist()]
        if len(names) != len(set(names)):
            raise ValueError("duplicate source image path")
        for member in archive.infolist():
            relative = Path(member.filename)
            if relative.is_absolute() or ".." in relative.parts or member.is_dir():
                raise ValueError("invalid source image member")
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
    manifest = json.loads((source / "SOURCE_MANIFEST.json").read_text())
    if set(names) != set(manifest["files"]) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("source image membership differs")
    for name, checksum in manifest["files"].items():
        if sha(source / name) != checksum:
            raise ValueError("source file differs: " + name)
    return source, manifest


def execute(work, records):
    source, manifest = unpack_sources(work)
    env = dict(os.environ)
    env.update(
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=str(source / "scripts"),
    )
    probe = subprocess.run(
        [sys.executable, "-c", "import numpy; print(numpy.__version__)"],
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
    )
    write_json(
        work / "evidence/dependency_probe.json",
        dict(returncode=probe.returncode, stdout=probe.stdout, stderr=probe.stderr),
    )
    if probe.returncode != 0 or probe.stdout.strip() != NUMPY_VERSION:
        dependency = work / "numpy_dependency"
        stage(
            "install_numpy",
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-deps",
                "--only-binary=:all:",
                "--target",
                str(dependency),
                "numpy==" + NUMPY_VERSION,
            ],
            75,
            work,
            env,
            records,
        )
        env["PYTHONPATH"] = str(dependency) + os.pathsep + env["PYTHONPATH"]
    stage(
        "environment",
        [
            sys.executable,
            "-c",
            (
                "import json,os,platform,sys,numpy as np; assert np.__version__ == '2.3.5'; "
                "print(json.dumps(dict(python=platform.python_version(),executable=sys.executable,"
                "numpy=np.__version__,numpy_file=np.__file__,platform=platform.platform(),pid=os.getpid(),cpus=os.cpu_count(),"
                "thread_settings={k:os.environ.get(k) for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']}))); np.show_config()"
            ),
        ],
        15,
        work,
        env,
        records,
    )
    # These mechanism tests never request the confirmation-role panel generator.
    stage(
        "mechanism_tests",
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "-v",
            "hepta_cells.test_joint_continual_selection_v2",
            "hepta_cells.test_joint_continual_evidence_v2",
            "hepta_cells.test_joint_continual_sealed_v2",
        ],
        45,
        work,
        env,
        records,
    )
    fit_root = work / "evidence" / f"fit-shard-{JOB_SHARD}"
    stage(
        "fit_only",
        [
            sys.executable,
            "-B",
            str(source / "scripts/hepta_cells/joint_continual_sealed_v2.py"),
            "fit",
            "--source",
            str(source),
            "--output",
            str(fit_root),
            "--shard",
            str(JOB_SHARD),
            "--workers",
            "2",
        ],
        480,
        work,
        env,
        records,
    )
    protocol = json.loads((fit_root / "PROTOCOL.json").read_text())
    result = json.loads((fit_root / "FIT_SHARD.json").read_text())
    p = protocol["protocol"]
    expected = {
        (seed, rho)
        for seed in p["confirmation_seeds"][4 * JOB_SHARD : 4 * JOB_SHARD + 4]
        for rho in (0, 1, 2)
    }
    actual_source = {
        name.removeprefix("scripts/"): checksum
        for name, checksum in manifest["files"].items()
        if name.startswith(("scripts/hepta_cells/", "scripts/hepta_pred1/"))
        and name.endswith(".py")
    }
    if (
        result["status"] != "FITTED_WITHOUT_CONFIRMATION"
        or result["shard_index"] != JOB_SHARD
        or result["confirmation_generated"] is not False
        or protocol["source_sha256"] != actual_source
        or len(result["cases"]) != 12
        or len(result["fit_artifacts"]) != 12
        or {(c["seed"], c["rho"]) for c in result["cases"]} != expected
        or {(c["seed"], c["rho"]) for c in result["fit_artifacts"]} != expected
    ):
        raise ValueError(
            "fit-only output is incomplete or differs from the source image"
        )
    if (
        list(fit_root.rglob("CONFIRMATION.json"))
        or list(fit_root.rglob("confirmation-*.npz"))
        or list(fit_root.rglob("postseal-panels"))
    ):
        raise ValueError("fit-only job contains confirmation outputs")
    for name, checksum in manifest["files"].items():
        if sha(source / name) != checksum:
            raise ValueError("source changed during the fit-only job")
    return manifest


def main():
    global EXECUTION_DEADLINE
    if type(JOB_SHARD) is not int or JOB_SHARD not in (0, 1):
        raise ValueError("public wrapper must set fixed JOB_SHARD=0 or 1")
    work = Path.cwd().resolve()
    (work / "evidence").mkdir()
    started = time.perf_counter()
    EXECUTION_DEADLINE = started + EXECUTION_BUDGET_SECONDS - TERMINATION_GRACE_SECONDS
    records, manifest, status, error = [], None, "COMPLETED", None
    try:
        manifest = execute(work, records)
    except Exception:
        status, error = "FAILED", traceback.format_exc()
    if manifest is None and (work / "source/SOURCE_MANIFEST.json").is_file():
        try:
            manifest = json.loads((work / "source/SOURCE_MANIFEST.json").read_text())
        except Exception:
            error = (
                (error or "")
                + "\nSource manifest read failed:\n"
                + traceback.format_exc()
            )
    report = dict(
        schema="hepta.seven-cell-audit-run.v5",
        status=status,
        stage="FIT_ONLY",
        job_shard=JOB_SHARD,
        execution_budget_seconds=EXECUTION_BUDGET_SECONDS,
        evidence_reserve_seconds=EVIDENCE_RESERVE_SECONDS,
        termination_grace_within_execution_budget_seconds=TERMINATION_GRACE_SECONDS,
        source_payload_sha256=SOURCE_SHA256,
        runner_template_sha256=RUNNER_TEMPLATE_SHA256,
        source_manifest=manifest,
        stages=records,
        error=error,
        execution_wall_seconds=time.perf_counter() - started,
        python=platform.python_version(),
        confirmation_role_labels_generated=False if status == "COMPLETED" else None,
        confirmation_outputs_observed=bool(
            list((work / "evidence").rglob("confirmation-*.npz"))
        ),
        scope="one fixed 12-case fit shard; no confirmation evaluation, native serving or RSI claim; failed/partial evidence retained",
    )
    write_json(work / "evidence/run.json", report)
    write_json(
        work / "evidence/MANIFEST.json",
        {
            str(p.relative_to(work)): sha(p)
            for p in sorted((work / "evidence").rglob("*"))
            if p.is_file()
        },
    )
    packing_started = time.perf_counter()
    artifact = work / "evidence.tar.gz"
    with tarfile.open(artifact, "x:gz", compresslevel=6) as archive:
        for name in ("source", "evidence"):
            if (work / name).exists():
                archive.add(work / name, arcname=name)
    artifact_record = dict(
        name=artifact.name, bytes=artifact.stat().st_size, sha256=sha(artifact)
    )
    report.update(
        artifact_pack_wall_seconds=time.perf_counter() - packing_started,
        total_wall_seconds=time.perf_counter() - started,
        evidence_artifact=artifact_record,
    )
    write_json(work / "result.json", report)
    print(
        json.dumps(
            dict(
                status=status,
                job_shard=JOB_SHARD,
                total_wall_seconds=report["total_wall_seconds"],
                artifact=report["evidence_artifact"],
            )
        ),
        flush=True,
    )
    return 0 if status == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
