"""Public Colab qualification only, preserving complete success/failure evidence."""
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
from torch_cloud_io import (CAP, OUTPUTS, download, failure, final_status, identity, identity_snapshot,
    materialize, metadata_readback, package_envelope, prerequisite, run_frozen,
    utc_now, write_json)


def main(config, payload):
    cwd = Path.cwd()
    source_root, inputs = cwd/"torch_sources", cwd/"torch_inputs"
    envelope, report = cwd/"torch_envelope", cwd/"torch_scientific"
    artifact, status_path = cwd/OUTPUTS[0], cwd/OUTPUTS[1]
    stdout_path, stderr_path = cwd/OUTPUTS[2], cwd/OUTPUTS[3]
    started = time.perf_counter()
    status = dict(schema="hepta.ndu.torch-cloud-status.v1", created_utc=utc_now(),
                  phase="starting", completed=False, scientific_passed=False,
                  artifact_kind="initial_status_only", declared_outputs=list(OUTPUTS),
                  source_public_commit=config["scientific_public_commit"],
                  benchmark=False, training=False, automatic_retry=False)
    for directory in (source_root, inputs, envelope):
        directory.mkdir(exist_ok=False)
    for path in (stdout_path, stderr_path):
        with path.open("xb"):
            pass
    write_json(envelope/"CLOUD_CONFIG.json", config)
    write_json(status_path, status)
    shutil.copyfile(status_path, envelope/"WRAPPER_RECEIPT.json")
    package_envelope(envelope, artifact)
    source_before, input_before, archive_verified = None, None, False
    try:
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "1"
        sys.dont_write_bytecode = True
        source_before = materialize(config, payload, source_root)
        torch_root = source_root/"ndu_hcsn_torch_20261223"
        shutil.copytree(source_root, envelope/"execution_sources")
        status["metadata_before_scientific_import"] = metadata_readback(config["environment"])
        if not status["metadata_before_scientific_import"]["passed"]:
            raise ValueError("The observed public Colab environment differs")
        sys.path.insert(0, str(torch_root))
        from torch_cloud_validation import completed_science, checked_zip, unique_json
        downloads = {}
        for name, spec in config["inputs"].items():
            downloads[name] = download(spec, inputs/(name+".zip"))
        status["downloads"] = downloads
        audit_container = inputs/"vjp_audit.container"
        status["prerequisite_download"] = download(config["vjp_audit"], audit_container)
        audit = inputs/"VJP_INDEPENDENT_AUDIT.json"
        status["prerequisite"] = prerequisite(config["vjp_audit"], audit_container, audit)
        input_before = {p.name: identity(p) for p in inputs.iterdir() if p.is_file()}
        write_json(envelope/"SOURCE_INPUT_IDENTITIES_BEFORE.json",
                   dict(sources=source_before, inputs=input_before))
        status.update(phase="running_qualification", hold_runtime=True,
                      identity_failure_originals_need_preservation=True)
        write_json(status_path, status)
        argv = ["--training-archive", str(inputs/"training.zip"),
                "--original-archive", str(inputs/"original.zip"),
                "--source-manifest", str(torch_root/"TORCH_QUALIFICATION_SOURCE_MANIFEST.json"),
                "--source-manifest-sha256", config["source_manifest"]["sha256"],
                "--vjp-audit", str(audit), "--vjp-audit-sha256", config["vjp_audit"]["raw_identity"]["sha256"],
                "--output", str(report), "--max-artifact-bytes", str(CAP)]
        status["runner"] = run_frozen(torch_root/"qualify_torch.py", argv, stdout_path, stderr_path)
        source_after = identity_snapshot(source_root, source_before)
        input_after = identity_snapshot(inputs, input_before)
        extra_inputs = sorted(p.name for p in inputs.iterdir() if p.name not in input_before)
        extra_sources = sorted(p.relative_to(source_root).as_posix() for p in source_root.rglob("*")
                               if p.is_file() and p.relative_to(source_root).as_posix() not in source_before)
        write_json(envelope/"SOURCE_INPUT_IDENTITIES_AFTER.json",
                   dict(sources=source_after, inputs=input_after,
                        extra_inputs=extra_inputs, extra_sources=extra_sources))
        status["source_and_inputs_unchanged"] = (source_before == source_after
            and input_before == input_after and not extra_inputs and not extra_sources)
        if status["source_and_inputs_unchanged"]:
            status.pop("hold_runtime", None)
            status.pop("identity_failure_originals_need_preservation", None)
        scientific = report.with_suffix(".zip")
        scientific_raw = None
        if scientific.is_file():
            scientific_raw = scientific.read_bytes()
            shutil.copyfile(scientific, envelope/"scientific_results.zip")
            archive, _ = checked_zip(scientific_raw)
            archive.close()
            archive_verified = True
        receipt_path = report.parent/(report.name+"_ARCHIVE_RECEIPT.json")
        if receipt_path.is_file():
            shutil.copyfile(receipt_path, envelope/"scientific_archive_receipt.json")
        if scientific_raw is None or not receipt_path.is_file():
            raise ValueError("Scientific archive or receipt absent; preserve full prefix")
        delivery = unique_json(receipt_path.read_bytes())
        status["completion_gate"] = completed_science(scientific_raw, delivery, config)
        status["completed"] = True
        status["scientific_passed"] = status["completion_gate"]["scientific_passed"]
        if not status["source_and_inputs_unchanged"]:
            raise ValueError("Source or public input changed")
        expected_exit = 0 if status["scientific_passed"] and delivery["within_cap"] else 1
        if status["runner"]["exit_code"] != expected_exit:
            raise ValueError("Scientific exit and complete delivery status differ")
        status["artifact_kind"] = "complete_torch_qualification_evidence"
        status["phase"] = "passed" if status["scientific_passed"] else "scientific_negative"
    except BaseException as caught:
        status.update(phase=("source_or_input_identity_failed_hold_runtime" if status.get("hold_runtime")
                             else "failed_attempt"), error=failure(caught))
        raw_error = traceback.format_exc()
        with stderr_path.open("a", encoding="utf-8") as handle:
            handle.write(raw_error)
        sys.stderr.write(raw_error)
    finally:
        try:
            if status["artifact_kind"] != "complete_torch_qualification_evidence":
                if report.is_dir() and not archive_verified:
                    shutil.copytree(report, envelope/"partial_scientific_outputs")
                if source_root.is_dir() and not (envelope/"execution_sources").exists():
                    shutil.copytree(source_root, envelope/"execution_sources")
                if input_before is None and any(inputs.iterdir()):
                    shutil.copytree(inputs, envelope/"partial_inputs")
                status["artifact_kind"] = "complete_failed_attempt_evidence"
            for path in (stdout_path, stderr_path):
                shutil.copyfile(path, envelope/path.name)
            status.update(prearchive_utc=utc_now(), prearchive_wall_seconds=time.perf_counter()-started,
                          receipt_scope="Before outer ZIP packaging; final status is outside the ZIP")
            write_json(envelope/"WRAPPER_RECEIPT.json", status)
            pack_started = time.perf_counter()
            archive_identity = package_envelope(envelope, artifact)
            status.update(artifact_bytes=archive_identity["bytes"],
                          artifact_sha256=archive_identity["sha256"],
                          artifact_archive_complete=True, ended_utc=utc_now(),
                          envelope_pack_wall_seconds=time.perf_counter()-pack_started,
                          total_wall_seconds=time.perf_counter()-started,
                          receipt_scope="Through outer ZIP packaging, before final status writes")
            final_status(status, cwd)
        except BaseException as caught:
            status.update(phase="archive_failed_hold_runtime", archive_error=failure(caught),
                          artifact_archive_complete=False,
                          original_scientific_and_partial_files_preserved=True)
            write_json(status_path, status)
    import json
    print(json.dumps(status, sort_keys=True, allow_nan=False))
    return 0 if (status.get("phase") == "passed"
                 and status.get("artifact_complete_within_profile") is True) else 1


if __name__ == "__main__":
    raise SystemExit(main(CONFIG, PAYLOAD))
