"""Observe an original job through the normal manage control closure.

No allocation, binding, submit, resume, cancel, release, or Journal/Ledger
construction. Dependencies are manifest-bound modules, not CLI paths.
"""
from pathlib import Path
import hashlib
import re
import stage_observation
import stage_registered_runner

KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")

def inspect_account_stage(state_dir, expected_email, key, job_id, *, manager,
                          adapter, observer=stage_observation.inspect_original_job,
                          registered_resolver=stage_registered_runner.resolve_for_stage):
    """The existing launcher supplies bootstrap state and expected account."""
    def need(condition, code):
        if not condition:
            raise manager.BootstrapError(code)

    need(isinstance(key, str) and KEY.fullmatch(key), "INVALID_REQUEST_KEY")
    need(isinstance(job_id, str) and stage_observation.JOB_ID.fullmatch(job_id),
         "STAGE_ORIGINAL_JOB_ID_INVALID")
    need(isinstance(expected_email, str) and expected_email.strip(),
         "STAGE_FIXED_ACCOUNT_REQUIRED")
    need(isinstance(state_dir, str) and state_dir.startswith("/") and
         len(state_dir) <= 4096 and "\x00" not in state_dir and
         all(part not in ("", ".", "..") for part in state_dir[1:].split("/")),
         "STAGE_FIXED_BOOTSTRAP_REQUIRED")
    bootstrap = Path(state_dir)
    need(bootstrap.name == "bootstrap", "STAGE_FIXED_BOOTSTRAP_REQUIRED")
    account_root = bootstrap.parent
    key_digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    record_path = bootstrap / "provisioning" / (key_digest + ".json")
    profile_path = account_root / "profiles" / (key_digest + ".json")

    # Original bounded no-symlink/private-owner reader. No Journal or lock file.
    record = manager.private_read(record_path)
    need(isinstance(record, dict) and record.get("schema") == 1 and
         record.get("key") == key, "PROVISIONING_JOURNAL_INVALID")
    account = record.get("account_email")
    need(isinstance(account, str) and account.casefold() == expected_email.casefold(),
         "AUTH_ACCOUNT_MISMATCH")
    manager.resources.from_record(record)
    need(record.get("profile_path") == str(profile_path) and
         isinstance(record.get("profile_hash"), str) and record["profile_hash"],
         "PROVISION_PROFILE_NOT_BOUND")
    profile = adapter.Profile(**manager.private_read(profile_path))
    manager.resources.verify_profile(record, profile)
    need(profile.fingerprint == record["profile_hash"] and
         isinstance(profile.expected_account_email, str) and
         profile.expected_account_email.casefold() == expected_email.casefold() and
         profile.state_file == str(bootstrap / "credentials" / "sessions.json") and
         all(getattr(profile, field) == record.get(record_field)
             for field, record_field in (
                 ("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
                 ("session_id", "client_session_id"),
                 ("session_name", "session_name"))),
         "PROVISION_PROFILE_IDENTITY_MISMATCH")
    # Observation remains available for an original profile after unknown run;
    # this never authorizes execution or changes the provisioning phase.
    try:
        original_adapter, registered_binding = registered_resolver(
            adapter, account_root / "jobs", expected_email, job_id)
    except stage_registered_runner.RegisteredStageError as exc:
        raise manager.BootstrapError(exc.code) from None
    answer = observer(profile, account_root / "jobs", job_id, adapter=original_adapter)
    need(isinstance(answer, dict), "STAGE_OBSERVER_RESULT_INVALID")
    return answer | {
        "management_observation_schema": "hepta-colab-original-stage-control-v1",
        "provision_key_sha256": key_digest,
        "provisioning_and_profile_read_only": True,
        "account_bootstrap_or_job_state_written": False,
        "original_profile_reused": True,
        "scientific_dispatch_authorized": False,
        "original_registered_release_binding": registered_binding,
    }
