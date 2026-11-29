"""Local consistency of artifacts recovered by the original formal launcher."""
import hashlib
import io
import zipfile
from cell_admission import FILE_CAP, checked_json

IDENTITY = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")


def bind_prior(status_bytes, status_sha256, archive_bytes, expected_launch, previous):
    if len(status_bytes) > 65536:
        raise ValueError("original terminal receipt exceeds provider cap")
    job = checked_json(status_bytes, status_sha256)
    receipt = job["cloud_receipt"]
    if (job["state"] != "succeeded" or receipt["state"] != "succeeded"
            or type(receipt["exit_code"]) is not int or receipt["exit_code"] != 0
            or job["cloud_execution_stopped"] is not True
            or receipt["cloud_execution_stopped"] is not True
            or receipt["cloud_process_group_alive"] is not False
            or type(job["submit_attempts"]) is not int or job["submit_attempts"] != 1
            or job["code_sha256"] != expected_launch["code_sha256"]
            or job.get("cloud_observation") not in ("fresh", "retained")):
        raise ValueError("original formal job has no qualified stopped terminal result")
    if any(job.get(k) != expected_launch[k] or receipt.get(k) != expected_launch[k] for k in IDENTITY):
        raise ValueError("original formal job identity changed")
    manifest_size = receipt["artifact_manifest_size"]
    if (type(manifest_size) is not int or not 0 < manifest_size <= 65536
            or not isinstance(receipt["artifact_manifest_sha256"], str)
            or len(receipt["artifact_manifest_sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in receipt["artifact_manifest_sha256"])):
        raise ValueError("formal adapter's retained manifest binding absent")
    entry = job["artifacts"]["RESULTS.zip"]
    archive_sha = hashlib.sha256(archive_bytes).hexdigest()
    if (len(archive_bytes) > FILE_CAP or entry["size"] != len(archive_bytes)
            or entry["sha256"] != archive_sha
            or entry["remote_path"] != job["remote_dir"] + "/work/RESULTS.zip"):
        raise ValueError("verified complete first-job artifact differs")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate artifact ZIP members")
        for name, key in (("JOB_RECEIPT.json", "receipt_bytes"),
                          ("ATTEMPT_LEDGER.json", "ledger_bytes")):
            with archive.open(name) as stream:
                raw = stream.read(FILE_CAP + 1)
            if len(raw) > FILE_CAP or raw != previous[key]:
                raise ValueError("scientific receipt/ledger are not the actual collected artifact bytes")
    return dict(original_job_id=job["job_id"], code_sha256=job["code_sha256"],
        payload_sha256=job["payload_sha256"], status_sha256=status_sha256,
        complete_results_zip_sha256=archive_sha, cloud_observation=job["cloud_observation"],
        refresh_error=job.get("refresh_error"),
        provider_manifest_sha256=receipt["artifact_manifest_sha256"],
        provider_manifest_verification_source="Original formal adapter; this checker does not re-hash raw manifest bytes",
        local_check_scope="Consistency only. The unique executor must obtain these original bytes by formal authenticated status and verified collect, bound to the original submit identity. Local JSON is not a provider signature.")
