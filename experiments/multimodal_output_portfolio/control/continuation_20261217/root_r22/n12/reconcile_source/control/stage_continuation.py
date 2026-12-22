"""Normal control API: one first wrapper dispatch from a complete original stage.

No allocation, submission, upload, source substitution, scientific ledger change,
log repair or automatic replay is available through this module. A separate
durable intent records the one explicit continuation before its remote effect.
"""
from contextlib import contextmanager
from pathlib import Path
import os
import re
import sqlite3
import stat
import time
import stage_phase_receipts as phases
import stage_registered_runner as registered
from stage_failure_evidence import (pins_for, ContinuationError, need, canonical,
                                    digest, validate_failure, original_worker_ended)

SCHEMA = "hepta-colab-complete-stage-continuation-v1"


def safe_error(exc):
    cls = type(exc)
    clean = lambda x: x if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", x) else "REDACTED"
    return {"module": clean(cls.__module__), "class": clean(cls.__name__)}


@contextmanager
def locked_original_ledger(adapter, root):
    """Fence original dispatch writers without changing a database row."""
    with adapter.read_only_ledger(root) as probe:
        need(probe is not None, "STAGE_CONTINUATION_ORIGINAL_LEDGER_MISSING")
        paths = [row[2] for row in probe.execute("PRAGMA database_list") if row[1] == "main"]
    need(len(paths) == 1, "STAGE_CONTINUATION_ORIGINAL_LEDGER_INVALID")
    path = Path(paths[0])
    need(path.parent == root and path.resolve() == path, "STAGE_CONTINUATION_ORIGINAL_LEDGER_PATH")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
         and before.st_nlink == 1 and not before.st_mode & 0o077,
         "STAGE_CONTINUATION_ORIGINAL_LEDGER_PERMISSIONS")
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("BEGIN IMMEDIATE")
        after = path.stat()
        need((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino),
             "STAGE_CONTINUATION_ORIGINAL_LEDGER_REPLACED")
        yield db
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")
        db.close()


def payload_for(job, profile):
    payload = {key: job[key] for key in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    payload.update(code=job["code"], code_sha256=job["code_sha256"], remote_dir=job["remote_dir"],
                   wall_seconds=job["wall_seconds"], artifacts=job["artifacts"],
                   max_artifact_bytes=profile.max_artifact_bytes, max_output_bytes=profile.max_output_bytes,
                   private_inputs=job["private_input"]["contract"],
                   phase_capture=job["private_input"]["phase_capture"])
    return payload


def verify_complete_stage(provider, payload, private):
    declaration, stage, claim = private.contract(payload)
    raw = provider.read_bytes(str(stage / "claim.json"))
    need(len(raw) <= 65536 and private.unique_json(raw) == claim, "STAGE_CONTINUATION_REMOTE_CLAIM_MISMATCH")
    claim_info = {"claim_bytes": len(raw), "claim_sha256": digest(raw)}
    raw = provider.read_bytes(str(stage / "inputs.zip"))
    need(len(raw) == declaration["archive"]["bytes"] and digest(raw) == declaration["archive"]["sha256"],
         "STAGE_CONTINUATION_REMOTE_ARCHIVE_MISMATCH")
    try:
        provider.contents._request("GET", payload["remote_dir"], params={"content": "0"})
    except FileNotFoundError:
        pass
    else:
        raise ContinuationError("STAGE_CONTINUATION_RUNNER_ROOT_ALREADY_PRESENT")
    return claim_info | {"archive_bytes": len(raw), "archive_sha256": digest(raw),
            "runner_root": "ABSENT_THIS_READ", "atomic_remote_snapshot": False,
            "archive_uploaded_by_continuation": False, "original_runner_exclusive_mkdir_preserved": True}


def create_intent(path, value, private):
    raw = canonical(value) + b"\n"
    try:
        private.create_file(path, raw)
    except FileExistsError:
        raise ContinuationError("STAGE_CONTINUATION_ALREADY_ATTEMPTED_NO_REPLAY") from None
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return digest(raw)


def dispatch_once(provider, job, wrapper, intent_path, result, *, private, write_completion):
    """The only remote mutation in this API. Every outcome leaves an intent."""
    intent_sha256 = create_intent(intent_path, result, private)
    event_path = intent_path.with_name(job["job_id"] + ".stage-continuation-v1.iopub.jsonl")
    fd = os.open(event_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    def capture(value):
        if result["iopub_capture"]["disabled"]:
            return
        try:
            raw = canonical(value) + b"\n"
            need(result["iopub_capture"]["bytes"] + len(raw) <= 1 << 20, "STAGE_CONTINUATION_IOPUB_CAP")
            view = memoryview(raw)
            while view:
                count = os.write(fd, view)
                need(count > 0, "STAGE_CONTINUATION_IOPUB_WRITE")
                view = view[count:]
            os.fsync(fd)
            result["iopub_capture"]["bytes"] += len(raw)
        except BaseException as exc:
            result["iopub_capture"].update(disabled=True, error=safe_error(exc))
    try:
        try:
            provider.execute(job, wrapper, capture)
            result["status"] = "ORIGINAL_WRAPPER_DISPATCH_RETURNED"
        except BaseException as exc:
            result.update(status="ORIGINAL_WRAPPER_DISPATCH_UNCONFIRMED", error=safe_error(exc))
    finally:
        os.close(fd)
    result["finished_wall_ns"] = time.time_ns()
    result["intent_record_sha256"] = intent_sha256
    completion_path = intent_path.with_name(job["job_id"] + ".stage-continuation-v1.completion.json")
    write_completion(completion_path, result, no_clobber=True)
    return result


def continue_original_stage(manager, key, job_id, *, adapter, manager_api):
    need(isinstance(job_id, str) and registered.JOB_ID.fullmatch(job_id), "STAGE_CONTINUATION_JOB_ID_INVALID")
    bootstrap = manager.journal.root
    root = bootstrap.parent / "jobs"
    need(bootstrap.name == "bootstrap", "STAGE_CONTINUATION_FIXED_ACCOUNT_STATE")
    with manager.journal.locked():
        record = manager._record(key)
        need(record.get("phase") == "bound" and record.get("owned_runtime") is True
             and record.get("owned_kernel") is True and record.get("runtime_submit_attempts") == 1
             and record.get("kernel_submit_attempts") == 1 and record.get("release_submit_attempts", 0) == 0
             and record.get("jobs_state_dir") == str(root), "STAGE_CONTINUATION_ORIGINAL_PROVISIONING_STATE")
        expected_profile = bootstrap.parent / "profiles" / (digest(key.encode()) + ".json")
        need(record.get("profile_path") == str(expected_profile), "STAGE_CONTINUATION_ORIGINAL_PROFILE_PATH")
        profile = adapter.Profile(**manager_api.private_read(expected_profile))
        manager_api.resources.verify_profile(record, profile)
        need(getattr(profile, "resource_contract", None) is None,
             "STAGE_CONTINUATION_PRIVATE_PROFILE_REQUIRED")
        need(profile.fingerprint == record["profile_hash"]
             and profile.state_file == str(bootstrap / "credentials" / "sessions.json")
             and isinstance(profile.expected_account_email, str)
             and profile.expected_account_email.casefold() == record["account_email"].casefold()
             and all(getattr(profile, p) == record[r] for p, r in (
                 ("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
                 ("session_id", "client_session_id"), ("session_name", "session_name"))),
             "STAGE_CONTINUATION_ORIGINAL_PROFILE_IDENTITY")
        original, release_binding = registered.resolve_for_stage(adapter, root, record["account_email"], job_id)
        with locked_original_ledger(original, root) as db:
            row = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            need(row is not None, "STAGE_CONTINUATION_ORIGINAL_JOB_MISSING")
            job = original.Ledger.decoded(row)
            pins = pins_for(job)
            sources = {}
            for name, expected in pins.items():
                raw = registered.router._read_file(original.RUNNER.parent / name)
                need(digest(raw) == expected, "STAGE_CONTINUATION_ORIGINAL_SOURCE_CHANGED")
                sources[name] = raw
            need(digest(Path(phases.__file__).read_bytes()) == pins["stage_phase_receipts.py"],
                 "STAGE_CONTINUATION_PHASE_VERIFIER_CHANGED")
            need(job.get("idempotency_key") == key and job["profile_hash"] == profile.fingerprint
                 and all(job[k] == getattr(profile, k) for k in ("endpoint", "kernel_id", "session_id"))
                 and job["remote_dir"] == profile.remote_root + "/" + job_id,
                 "STAGE_CONTINUATION_ORIGINAL_JOB_BINDING")
            phase_path = root / (job_id + ".stage-receipts-v1.jsonl")
            phase_raw = original.private.regular_bytes(phase_path, phases.MAX_BYTES, owner_private=True)
            failure = validate_failure(job, phase_raw)
            worker = original_worker_ended(job)
            payload = payload_for(job, profile)
            declaration, _, _ = original.private.contract(payload)
            original.private.regular_bytes(job["private_input"]["archive_path"], original.private.MAX_BUNDLE,
                expected=declaration["archive"], owner_private=True)
            need(declaration["router_binding"]["account_identity_sha256"] ==
                 digest(("colab:" + record["account_email"].strip().casefold()).encode()),
                 "STAGE_CONTINUATION_ORIGINAL_ACCOUNT_BINDING")
            # The normal manager reads the original assignment and session.
            # Its bounded observation writes only this temporary record copy.
            assignment = manager._assignment(dict(record))
            current = dict(record)
            need(manager._observe_kernel(current, assignment) is True
                 and all(current[k] == record[k] for k in (
                     "endpoint", "kernel_id", "client_session_id", "server_session_id")),
                 "STAGE_CONTINUATION_ORIGINAL_KERNEL_NOT_CONFIRMED")
            intent_path = root / (job_id + ".stage-continuation-v1.json")
            need(not intent_path.exists(), "STAGE_CONTINUATION_ALREADY_ATTEMPTED_NO_REPLAY")
            provider = original.OfficialSDKProvider(profile)
            try:
                observed = verify_complete_stage(provider, payload, original.private)
                need(original.private.regular_bytes(phase_path, phases.MAX_BYTES, owner_private=True) == phase_raw,
                     "STAGE_CONTINUATION_ORIGINAL_PHASE_CHANGED")
                original_worker_ended(job)
                wrapper = sources["colab_private_protocol.py"].decode() + "\n"
                wrapper += "_HEPTA_PAYLOAD = " + repr(payload) + "\n" + sources["remote_runner.py"].decode()
                result = {"schema": SCHEMA, "job_id": job_id, "status": "CONTINUATION_INTENT_RECORDED",
                          "continuation_attempts": 1, "original_submit_attempts": 1,
                          "scientific_terminal_claimed": False, "original_scientific_ledger_written": False,
                          "new_submission_or_upload": False, "automatic_retry": False,
                          "original_registered_release_resolution": release_binding,
                          "source_bound_failure": failure, "original_worker": worker,
                          "remote_stage_observation": observed, "wrapper_sha256": digest(wrapper.encode()),
                          "started_wall_ns": time.time_ns(), "iopub_capture": {"bytes": 0, "disabled": False}}
                return dispatch_once(provider, job, wrapper, intent_path, result,
                    private=original.private, write_completion=manager_api.private_write)
            finally:
                try:
                    provider.close()
                except BaseException:
                    pass  # Never interpret disconnect failure as permission to retry.
