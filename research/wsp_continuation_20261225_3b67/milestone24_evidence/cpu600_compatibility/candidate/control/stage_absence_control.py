"""Proposed normal-manager closure for lost pre-science private jobs.

SOURCE_ONLY. This file is not part of the v72 installed candidate. It must be
qualified and registered in a new control release before it is callable.
"""
from pathlib import Path
import copy
import time
from stage_failure_evidence import absence_pins_for, need, digest, original_worker_ended
from stage_cpu600_failure_v2 import RESOURCE_CONTRACT, profile_pair, _same
from stage_continuation import locked_original_ledger
import stage_phase_receipts as phases
import stage_registered_runner as registered
import stage_absence_contract as contract
from stage_absence_backend import observe_original_endpoint


def retire_original_stage(manager, key, job_id, *, adapter, manager_api):
    need(isinstance(job_id, str) and registered.JOB_ID.fullmatch(job_id), "STAGE_ABSENCE_JOB_ID_INVALID")
    bootstrap = manager.journal.root
    root = bootstrap.parent / "jobs"
    need(bootstrap.name == "bootstrap", "STAGE_ABSENCE_FIXED_ACCOUNT_STATE")
    with manager.journal.locked():
        record = manager._record(key)
        if record.get("phase") == contract.PHASE:
            retained = contract.public_retirement(record)
            need(retained["job_id"] == job_id, "STAGE_ABSENCE_RETAINED_JOB_ID_MISMATCH")
            return retained
        # A retained retirement is never recomputed using a later observation
        # or silently upgraded to a scientific result.
        need(record.get("phase") == "bound" and not record.get("pre_science_absence_retirement")
             and record.get("jobs_state_dir") == str(root), "STAGE_ABSENCE_ORIGINAL_MANAGER_STATE")
        expected_profile = bootstrap.parent / "profiles" / (digest(key.encode()) + ".json")
        need(record.get("profile_path") == str(expected_profile), "STAGE_ABSENCE_ORIGINAL_PROFILE_PATH")
        profile = adapter.Profile(**manager_api.private_read(expected_profile))
        manager_api.resources.verify_profile(record, profile)
        profile_contract = getattr(profile, "resource_contract", None)
        need(profile_contract is None or _same(profile_contract, RESOURCE_CONTRACT),
             "STAGE_ABSENCE_PRIVATE_PROFILE_REQUIRED")
        need(profile.fingerprint == record["profile_hash"]
             and profile.state_file == str(bootstrap / "credentials" / "sessions.json")
             and isinstance(profile.expected_account_email, str)
             and profile.expected_account_email.casefold() == record["account_email"].casefold()
             and all(getattr(profile, p) == record[r] for p, r in (
                 ("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
                 ("session_id", "client_session_id"), ("session_name", "session_name"))),
             "STAGE_ABSENCE_ORIGINAL_PROFILE_IDENTITY")
        original, release_binding = registered.resolve_for_stage(adapter, root, record["account_email"], job_id)
        with locked_original_ledger(original, root) as db:
            row = db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            need(row is not None, "STAGE_ABSENCE_ORIGINAL_JOB_MISSING")
            job = original.Ledger.decoded(row)
            profile_pair(job, profile_contract)
            pins = absence_pins_for(job)
            for name, expected in pins.items():
                need(digest(registered.router._read_file(original.RUNNER.parent / name)) == expected,
                     "STAGE_ABSENCE_ORIGINAL_SOURCE_CHANGED")
            need(digest(Path(phases.__file__).read_bytes()) == pins["stage_phase_receipts.py"],
                 "STAGE_ABSENCE_PHASE_VERIFIER_CHANGED")
            need(job["remote_dir"] == profile.remote_root + "/" + job_id, "STAGE_ABSENCE_ORIGINAL_NAMESPACE")
            # Any independently durable continuation intent means an additional
            # effect may exist, regardless of the old observational phase log.
            intent = root / (job_id + ".stage-continuation-v1.json")
            need(not intent.exists() and not intent.is_symlink(), "STAGE_ABSENCE_CONTINUATION_EFFECT_UNRESOLVED")
            phase_path = root / (job_id + ".stage-receipts-v1.jsonl")
            raw_phase = original.private.regular_bytes(phase_path, phases.MAX_BYTES, owner_private=True)
            scope, _ = contract.original_scope(record, job, raw_phase)
            original_worker_ended(job)
            first = observe_original_endpoint(manager.backend, scope, now=manager_api.now)
            # The two-second separation is an observation-stability condition,
            # not a proof of historical or future absence.
            time.sleep(2.0)
            second = observe_original_endpoint(manager.backend, scope, now=manager_api.now)
            need(original.private.regular_bytes(phase_path, phases.MAX_BYTES, owner_private=True) == raw_phase,
                 "STAGE_ABSENCE_ORIGINAL_PHASE_CHANGED")
            need(not intent.exists() and not intent.is_symlink(), "STAGE_ABSENCE_CONTINUATION_EFFECT_UNRESOLVED")
            worker = original_worker_ended(job)
            proof = contract.retirement(record, job, raw_phase, [first, second], manager_api.now(),
                                        worker=worker, release_binding=release_binding)
            # Preserve all existing manager fields and the complete old record
            # inside the new observation. No scientific job row is modified.
            proposed = copy.deepcopy(record)
            proposed["pre_science_absence_retirement"] = {
                "original_manager_record": copy.deepcopy(record),
                "original_job_snapshot": copy.deepcopy(job),
                "original_phase_log": raw_phase.decode("utf-8"), "proof": proof}
            proposed["phase"] = contract.PHASE
            contract.validate_retained(proposed)
            manager.journal.save(proposed)
            return contract.public_retirement(manager.journal.load(key))
