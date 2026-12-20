"""One explicit cold seal/confirm/verify attempt after both official collections.

Prepared for review only. Nothing starts until this CLI is explicitly invoked
with the formally collected fit1 receipt and its pinned SHA256. No fit command
is present; existing outputs are never removed, overwritten or auto-retried.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


HELPER_SHA = "af0b930ed5447395e4d2aa4a8300bd4c5e70c0975c0757c44f1ee7996af03dbe"
FIT0_COLLECTED_SHA = "fd0c2a8df18be58b5a9d54a26bd060cd2e483eaa45764c3082bcc57a16813f0d"
FIT0_PREPARE_SHA = "f5549e1759d3dac889290a0a405c652e36e935abfbcba04f8cf9b60dbe27b420"
COLLECTED_BINDINGS = {
    0: (
        "hepta-cell-37580-v5-fit0-20261219",
        "e94e12f9287678225353781a208ed835d9b1ef19cd4a80f83b038d4ddd20ad4a",
    ),
    1: (
        "hepta-cell-37580-v5-fit1-20261219",
        "faf3eb5ddec7fc95e57e4334cd8078e24a874de577a0f7594ee756b9390874d4",
    ),
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit1-collected", type=Path, required=True)
    parser.add_argument("--fit1-collected-sha256", required=True)
    args = parser.parse_args()
    args.fit1_collected = args.fit1_collected.resolve(strict=True)
    root = Path(__file__).resolve().parent
    helper_path = root / "prepare_fit_archive.py"
    if sha(helper_path) != HELPER_SHA:
        raise ValueError("reviewed preparation helper changed")
    spec = importlib.util.spec_from_file_location("v5_cold_prepare", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    expected_path = root / "EXPECTED_SOURCE_MANIFEST.json"
    helper.require(
        sha(expected_path) == helper.SOURCE_MANIFEST_SHA, "expected source changed"
    )
    expected = helper.read(expected_path)
    fit0_receipt = root / "fit0/PREPARE_RECEIPT.json"
    helper.require(
        sha(fit0_receipt) == FIT0_PREPARE_SHA, "fit0 cold preparation identity differs"
    )
    prior = helper.read(fit0_receipt)
    helper.require(
        prior["status"] == "VERIFIED_FIT_ONLY_NO_CONFIRMATION"
        and prior["shard"] == 0
        and len(prior["cases"]) == 12
        and prior["confirmation_labels_generated"] is False
        and prior["all_extracted_input_sha256_unchanged"] is True,
        "fit0 preparation was not complete",
    )
    # Preflight only reads already-collected bytes. The fixed directory below
    # fences every subsequent execution stage; an interrupted attempt is kept.
    record0, _, result0 = helper.official_record(
        root / "FIT0_COLLECTED.json", FIT0_COLLECTED_SHA, 0
    )
    record1, _, _ = helper.official_record(
        args.fit1_collected, args.fit1_collected_sha256, 1
    )
    for index, record in enumerate((record0, record1)):
        helper.require(
            (record["request_id"], record["digest"]) == COLLECTED_BINDINGS[index],
            "official collection belongs to another frozen operation",
        )
    helper.validate_manifests(root / "fit0/image", expected, result0)
    work = root / "cold-once"
    work.mkdir(mode=0o700, exist_ok=False)
    report = dict(
        schema="hepta.v5-cold-once.v2",
        status="FAILED",
        pid=os.getpid(),
        python=platform.python_version(),
        executable=sys.executable,
        script_sha256=sha(Path(__file__)),
        preparation_helper_sha256=HELPER_SHA,
        source_base_commit=helper.BASE_COMMIT,
        expected_source_manifest_sha256=helper.SOURCE_MANIFEST_SHA,
        fit0_prepare_sha256=FIT0_PREPARE_SHA,
        fit1_collected_sha256=args.fit1_collected_sha256,
        fit1_provider_job_id=record1["adapter_job_id"],
        collected_bindings=COLLECTED_BINDINGS,
        stages=[],
        training_performed=False,
        inferential_claims=False,
        scope="cold stages only; original fit clocks/costs remain separate; no physical-total-cost claim",
    )
    helper.write(work / "EXECUTION_STARTED.json", report)
    source = root / "fit0/image/source"
    environment = dict(os.environ)
    environment.update(
        PYTHONDONTWRITEBYTECODE="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        PYTHONPATH=str(source / "scripts"),
    )

    def stage(name, command, timeout):
        started = time.perf_counter()
        row = dict(name=name, command=command, timeout_seconds=timeout, timed_out=False)
        out, err = work / (name + ".stdout.log"), work / (name + ".stderr.log")
        try:
            with out.open("xb") as stdout, err.open("xb") as stderr:
                process = subprocess.Popen(
                    command, cwd=root, env=environment, stdout=stdout, stderr=stderr
                )
                row["pid"] = process.pid
                observed = dict(
                    status="STARTED_CHILD_OBSERVED",
                    name=name,
                    pid=process.pid,
                    parent_pid=os.getpid(),
                    command=command,
                    cwd=str(root),
                    observed_unix_time_ns=time.time_ns(),
                    observed_parent_perf_counter_ns=time.perf_counter_ns(),
                    restart_authorized=False,
                )
                with (work / (name + ".STARTED.json")).open("x") as receipt:
                    json.dump(observed, receipt, sort_keys=True, indent=2)
                    receipt.write("\n")
                    receipt.flush()
                    os.fsync(receipt.fileno())
                try:
                    row["exit_code"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    process.terminate()
                    try:
                        row["exit_code"] = process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        row["exit_code"] = process.wait(timeout=5)
        finally:
            row["wall_seconds"] = time.perf_counter() - started
            row["stdout_sha256"] = sha(out) if out.is_file() else None
            row["stderr_sha256"] = sha(err) if err.is_file() else None
            report["stages"].append(row)
            helper.write(work / (name + ".stage.json"), row)
            print(json.dumps(row, allow_nan=False), flush=True)
        helper.require(
            row.get("exit_code") == 0 and not row["timed_out"],
            "cold stage failed: " + name,
        )

    started = time.perf_counter()
    try:
        stage(
            "prepare-fit1",
            [
                sys.executable,
                "-B",
                str(helper_path),
                "--collected",
                str(args.fit1_collected),
                "--collected-sha256",
                args.fit1_collected_sha256,
                "--expected-source-manifest",
                str(expected_path),
                "--shard",
                "1",
                "--output",
                str(root / "fit1"),
            ],
            240,
        )
        fit1_receipt = helper.read(root / "fit1/PREPARE_RECEIPT.json")
        helper.require(
            fit1_receipt["status"] == "VERIFIED_FIT_ONLY_NO_CONFIRMATION"
            and fit1_receipt["source_base_commit"] == helper.BASE_COMMIT
            and fit1_receipt["confirmation_labels_generated"] is False,
            "fit1 preparation failed",
        )
        report["fit1_prepare_sha256"] = sha(root / "fit1/PREPARE_RECEIPT.json")
        shards = [str(root / f"fit{i}/image/evidence/fit-shard-{i}") for i in (0, 1)]
        driver = source / helper.DRIVER
        base_command = [sys.executable, "-B", str(driver)]
        common = ["--source", str(source), "--fit-shards", *shards]
        seal = work / "GLOBAL_FIT_SEAL.json"
        stage(
            "seal-all-24", [*base_command, "seal", *common, "--output", str(seal)], 180
        )
        sealed = helper.read(seal)
        wanted = {
            (seed, rho) for seed in range(2026121941, 2026121949) for rho in (0, 1, 2)
        }
        helper.require(
            len(sealed["cases"]) == len(sealed["fit_artifacts"]) == 24
            and {(c["seed"], c["rho"]) for c in sealed["cases"]}
            == {(c["seed"], c["rho"]) for c in sealed["fit_artifacts"]}
            == wanted
            and sealed["confirmation_generated"] is False,
            "full pre-label global seal required",
        )
        seal_sha = sha(seal)
        report["global_seal_sha256"] = seal_sha
        confirmation = work / "confirmation"
        stage(
            "confirm-cold",
            [
                *base_command,
                "confirm",
                *common,
                "--global-seal",
                str(seal),
                "--seal-sha256",
                seal_sha,
                "--output",
                str(confirmation),
            ],
            600,
        )
        verify = work / "COLD_VERIFY.json"
        stage(
            "verify-fresh-process",
            [
                sys.executable,
                "-B",
                str(source / "scripts/hepta_cells/joint_continual_verify_v2.py"),
                "--run",
                str(confirmation),
                "--source",
                str(source),
                "--output",
                str(verify),
                "--require-confirmation",
            ],
            600,
        )
        verified = helper.read(verify)
        helper.require(
            verified["status"] == "VERIFIED"
            and verified["cases"] == 24
            and verified["seed_groups"] == 8
            and verified["inferential_claims"] is False,
            "complete cold verifier receipt required",
        )
        for i, receipt_path, receipt_sha in (
            (0, root / "FIT0_COLLECTED.json", FIT0_COLLECTED_SHA),
            (1, args.fit1_collected, args.fit1_collected_sha256),
        ):
            original_record, _, original_result = helper.official_record(
                receipt_path, receipt_sha, i
            )
            helper.require(
                (original_record["request_id"], original_record["digest"])
                == COLLECTED_BINDINGS[i],
                "post-run collection operation identity changed",
            )
            helper.validate_manifests(root / f"fit{i}/image", expected, original_result)
        helper.require(sha(seal) == seal_sha, "global seal changed")
        report.update(
            status="COLD_CONFIRMATION_AND_REPLAY_VERIFIED",
            cases=24,
            seed_groups=8,
            primary_mean_delta=verified["primary_mean_delta"],
            result_sha256=sha(confirmation / "RESULT.json"),
            cold_verifier_sha256=sha(verify),
            original_fit_images_unchanged=True,
        )
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report["wall_seconds"] = time.perf_counter() - started
        helper.write(work / "PIPELINE_RECEIPT.json", report)
        print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
