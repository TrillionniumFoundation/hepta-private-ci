#!/usr/bin/env python3
"""One owned Jupyter kernel cleanup; never unassign a shared Colab runtime.

The operator supplies a private immutable plan for an already completed job.
Production execution holds the original provisioning and SQLite locks and
uses the unchanged, manifest-verified account backend. A separate durable
receipt is fsynced before the sole DELETE. Retries only observe the same ID.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import pwd
import re
import sqlite3
import stat
import sys


class Refusal(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def require(condition, code):
    if not condition:
        raise Refusal(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def validate_local(plan, record, profile, jobs, artifact_bytes):
    """Prove the precise owned identity and retained result before any mutation."""
    require(isinstance(plan, dict) and plan.get("schema") == "hepta.owned-kernel-cleanup-plan.v1",
            "PLAN_SCHEMA_MISMATCH")
    record_fields = {"key", "account_email", "endpoint", "kernel_id", "server_session_id",
                     "client_session_id", "kernel_path", "session_name", "profile_hash",
                     "profile_path", "jobs_state_dir", "bound_resource_contract_sha256"}
    job_fields = {"job_id", "endpoint", "kernel_id", "session_id", "code_sha256",
                  "payload_sha256", "profile_hash"}
    for field, required in (("record_identity", record_fields), ("job_identity", job_fields)):
        pinned = plan.get(field)
        require(isinstance(pinned, dict) and required <= pinned.keys()
                and all(isinstance(pinned[key], str) and pinned[key] for key in required),
                "PLAN_IDENTITY_INCOMPLETE")
    require(record.get("schema") == 1, "PROVISION_SCHEMA_MISMATCH")
    require(record.get("owned_kernel") is True, "KERNEL_NOT_OWNED")
    require(record.get("owned_runtime") is False, "PLAN_REQUIRES_SHARED_RUNTIME")
    require(record.get("kernel_submit_attempts") == 1, "KERNEL_OWNERSHIP_NOT_UNIQUE")
    require(record.get("jobs_ledger_initialized_before_kernel") is True,
            "ORIGINAL_LEDGER_OWNERSHIP_MISSING")
    require(record.get("phase") == "bound", "PROVISION_NOT_BOUND")
    for key, value in plan["record_identity"].items():
        require(record.get(key) == value, "PROVISION_IDENTITY_MISMATCH")
    kid = record["kernel_id"]
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,255}", kid) is not None,
            "KERNEL_IDENTIFIER_INVALID")
    require(isinstance(record.get("baseline_kernel_ids"), list)
            and kid not in record["baseline_kernel_ids"], "KERNEL_WAS_PREEXISTING")
    require(digest(profile) == record["profile_hash"], "PROFILE_HASH_MISMATCH")
    for target, source in (("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
                           ("session_id", "client_session_id"),
                           ("expected_account_email", "account_email"),
                           ("session_name", "session_name")):
        require(profile.get(target) == record[source], "PROFILE_IDENTITY_MISMATCH")
    # Restrict this helper to the single job whose output has been retained.
    # A reused kernel with any other job requires a new explicit review.
    require(len(jobs) == 1, "EXACT_KERNEL_JOB_SET_CHANGED")
    job = jobs[0]
    for key, value in plan["job_identity"].items():
        require(job.get(key) == value, "JOB_IDENTITY_MISMATCH")
    for target, source in (("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
                           ("session_id", "client_session_id")):
        require(job.get(target) == record[source], "JOB_RECORD_IDENTITY_MISMATCH")
    require(job.get("state") == "succeeded" and job.get("submit_attempts") == 1,
            "JOB_NOT_CONFIRMED_TERMINAL")
    require(job.get("profile_hash") == record["profile_hash"], "JOB_PROFILE_MISMATCH")
    require(json.loads(job["profile_json"]) == profile, "JOB_PROFILE_CONTENT_MISMATCH")
    receipt = json.loads(job["receipt_json"] or "null")
    require(isinstance(receipt, dict), "CLOUD_TERMINAL_RECEIPT_MISSING")
    for key in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id"):
        require(receipt.get(key) == job[key], "CLOUD_TERMINAL_IDENTITY_MISMATCH")
    require(receipt.get("state") == "succeeded" and receipt.get("exit_code") == 0
            and receipt.get("execution_started") is True
            and receipt.get("cloud_execution_stopped") is True
            and receipt.get("cloud_process_group_alive") is False,
            "CLOUD_EXECUTION_NOT_CONFIRMED_STOPPED")
    manifest = json.loads(job["manifest_json"] or "null")
    require(isinstance(manifest, dict), "ARTIFACT_MANIFEST_MISSING")
    entry = manifest.get("entries", {}).get("result.json", {})
    expected = plan["artifact"]
    require(entry.get("sha256") == expected["sha256"]
            and entry.get("size") == expected["size"], "RESULT_MANIFEST_MISMATCH")
    require(len(artifact_bytes) == expected["size"]
            and hashlib.sha256(artifact_bytes).hexdigest() == expected["sha256"],
            "RETAINED_RESULT_NOT_VERIFIED")
    return {"schema": "hepta.owned-kernel-cleanup-identity.v1",
            "record": plan["record_identity"], "job": plan["job_identity"],
            "artifact_sha256": expected["sha256"],
            "helper_sha256": plan["helper_sha256"]}


def inventory(backend, assignment, record, *, allow_absent):
    kernels = backend.jupyter(assignment, "GET", "/api/kernels")
    sessions = backend.jupyter(assignment, "GET", "/api/sessions")
    require(isinstance(kernels, list) and isinstance(sessions, list),
            "REMOTE_INVENTORY_SCHEMA_INVALID")
    require(all(isinstance(x, dict) and isinstance(x.get("id"), str) for x in kernels),
            "KERNEL_INVENTORY_SCHEMA_INVALID")
    require(len({x["id"] for x in kernels}) == len(kernels),
            "KERNEL_INVENTORY_AMBIGUOUS")
    require(all(isinstance(x, dict) and isinstance(x.get("id"), str)
                and isinstance(x.get("kernel"), dict) for x in sessions),
            "SESSION_INVENTORY_SCHEMA_INVALID")
    own = [x for x in kernels if x["id"] == record["kernel_id"]]
    sid = record["server_session_id"]
    related = [x for x in sessions if x["id"] == sid
               or x["kernel"].get("id") == record["kernel_id"]
               or x.get("path") == record["kernel_path"]]
    if not own:
        require(allow_absent, "OWNED_KERNEL_ABSENT_BEFORE_MUTATION")
        # A remaining stale session must not point to a replacement kernel.
        require(not related or (len(related) == 1 and related[0]["id"] == sid
                and related[0]["kernel"].get("id") == record["kernel_id"]
                and related[0].get("path") == record["kernel_path"]
                and related[0].get("name") == record["session_name"]),
                "SESSION_IDENTITY_CHANGED_AFTER_CLEANUP")
    else:
        require(len(related) == 1, "OWNED_SESSION_NOT_UNIQUE")
        session = related[0]
        require(session["id"] == sid
                and session["kernel"].get("id") == record["kernel_id"]
                and session.get("path") == record["kernel_path"]
                and session.get("name") == record["session_name"],
                "REMOTE_SESSION_IDENTITY_MISMATCH")
        require(own[0].get("execution_state") == "idle", "OWNED_KERNEL_NOT_IDLE")
        require(type(own[0].get("connections")) is int and own[0]["connections"] == 0,
                "OWNED_KERNEL_HAS_CLIENTS_OR_UNKNOWN_CONNECTIONS")
    return {"observed_utc": now(), "kernel_present": bool(own),
            "other_kernel_ids": sorted(x["id"] for x in kernels
                                       if x["id"] != record["kernel_id"]),
            "own_session_present": bool(related),
            "kernel_inventory_sha256": digest(kernels),
            "session_inventory_sha256": digest(sessions)}


def cleanup_once(identity, record, backend, assignment, load_receipt, save_receipt,
                 mode="inspect"):
    """Caller holds original journal and SQLite write locks throughout."""
    require(mode in ("inspect", "execute", "observe"), "MODE_INVALID")
    old = load_receipt()
    identity_sha = digest(identity)
    mutation_closed = False
    if old is not None:
        require(isinstance(old, dict), "CLEANUP_RECEIPT_INVALID")
        require(old.get("identity_sha256") == identity_sha
                and old.get("identity") == identity, "CLEANUP_IDENTITY_CONFLICT")
        require(old.get("schema") == "hepta.owned-kernel-cleanup-receipt.v1"
                and type(old.get("mutation_attempts")) is int and old["mutation_attempts"] in (0, 1)
                and old.get("operation") == "DELETE /api/kernels/{exact_owned_kernel_id}"
                and old.get("whole_runtime_release_attempted") is False
                and isinstance(old.get("created_utc"), str) and bool(old["created_utc"])
                and isinstance(old.get("observations"), list) and len(old["observations"]) <= 16
                and all(isinstance(x, dict) and type(x.get("kernel_present")) is bool
                        for x in old["observations"])
                and old.get("state") in ("mutation_unknown", "kernel_absence_verified",
                                         "kernel_still_present_no_resubmit")
                and type(old.get("mutation_closed", False)) is bool,
                "CLEANUP_RECEIPT_INVALID")
        if old["state"] != "mutation_unknown":
            require(bool(old["observations"])
                    and type(old.get("kernel_absence_verified")) is bool
                    and old["kernel_absence_verified"] == (not old["observations"][-1]["kernel_present"])
                    and old["kernel_absence_verified"] == (old["state"] == "kernel_absence_verified")
                    and old.get("shared_runtime_present") is True,
                    "CLEANUP_RECEIPT_OBSERVATION_CONFLICT")
        if old["mutation_attempts"] == 0:
            require(old["state"] != "mutation_unknown" and not any(key in old for key in
                    ("mutation_persisted_utc", "pre_mutation_observation", "mutation_returned",
                     "mutation_exception_type")), "CLEANUP_RECEIPT_ATTEMPT_CONFLICT")
        else:
            require(isinstance(old.get("mutation_persisted_utc"), str)
                    and bool(old["mutation_persisted_utc"])
                    and isinstance(old.get("pre_mutation_observation"), dict)
                    and old["pre_mutation_observation"].get("kernel_present") is True,
                    "CLEANUP_RECEIPT_ATTEMPT_CONFLICT")
        # Absence is a terminal observation, including when no DELETE was needed.
        # Retain this latch even if a later read sees that ID again or the bounded
        # observation window has rolled over. Legacy v1 receipts infer the latch.
        mutation_closed = (old.get("mutation_closed", False)
                           or old.get("kernel_absence_verified") is True
                           or old["state"] == "kernel_absence_verified"
                           or any(not x["kernel_present"] for x in old["observations"]))
    pre = inventory(backend, assignment, record, allow_absent=True)
    if mode == "inspect":
        pending = bool(old and (old["mutation_attempts"] == 1 or mutation_closed)
                       and pre["kernel_present"])
        return {"state": ("kernel_still_present_no_resubmit" if pending else
                          "ready" if pre["kernel_present"] else "already_absent"),
                "mutation_attempts": old.get("mutation_attempts", 0) if old else 0,
                "identity_sha256": identity_sha, "observation": pre}
    receipt = old or {"schema": "hepta.owned-kernel-cleanup-receipt.v1",
                      "identity": identity, "identity_sha256": identity_sha,
                      "created_utc": now(), "mutation_attempts": 0,
                      "operation": "DELETE /api/kernels/{exact_owned_kernel_id}",
                      "whole_runtime_release_attempted": False,
                      "observations": []}
    receipt["mutation_closed"] = mutation_closed
    if (mode == "execute" and pre["kernel_present"] and receipt["mutation_attempts"] == 0
            and not mutation_closed):
        receipt.update(state="mutation_unknown", mutation_attempts=1,
                       mutation_persisted_utc=now(), pre_mutation_observation=pre)
        save_receipt(receipt)  # atomic/fsynced before the only remote mutation
        try:
            backend.jupyter(assignment, "DELETE", "/api/kernels/" + record["kernel_id"])
        except Exception as exc:
            # Never infer failure or replay DELETE from a transport exception.
            receipt["mutation_exception_type"] = type(exc).__name__
        else:
            receipt["mutation_returned"] = True
        save_receipt(receipt)
        post = inventory(backend, assignment, record, allow_absent=True)
    else:
        post = pre
    receipt["observations"] = (receipt["observations"] + [post])[-16:]
    receipt["state"] = "kernel_absence_verified" if not post["kernel_present"] else "kernel_still_present_no_resubmit"
    receipt["kernel_absence_verified"] = not post["kernel_present"]
    receipt["mutation_closed"] = mutation_closed or not post["kernel_present"]
    receipt["verified_utc"] = now()
    receipt["shared_runtime_present"] = any(
        x.endpoint == record["endpoint"] for x in backend.assignments())
    require(receipt["shared_runtime_present"], "SHARED_RUNTIME_NOT_OBSERVED")
    if receipt.get("pre_mutation_observation"):
        receipt["other_kernels_unchanged"] = (
            receipt["pre_mutation_observation"]["other_kernel_ids"] == post["other_kernel_ids"])
    save_receipt(receipt)
    return receipt


@contextmanager
def locked_existing_ledger(path, status_parent):
    """Use mode=rw, never create/reinitialize the original database."""
    parent, name = status_parent(str(path))
    source = db = None
    try:
        source = os.open(name, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        info = os.fstat(source)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o077, "LEDGER_NOT_PRIVATE")
        for suffix in ("-wal", "-shm", "-journal"):
            try:
                aux = os.stat(name + suffix, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                continue
            require(stat.S_ISREG(aux.st_mode) and aux.st_uid == os.geteuid()
                    and aux.st_nlink == 1 and not aux.st_mode & 0o077, "LEDGER_AUXILIARY_UNSAFE")
        db = sqlite3.connect(Path(path).as_uri() + "?mode=rw", uri=True,
                             timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        require((current.st_dev, current.st_ino) == (info.st_dev, info.st_ino),
                "LEDGER_IDENTITY_CHANGED")
        yield db
    finally:
        if db is not None:
            db.rollback()
            db.close()
        if source is not None:
            os.close(source)
        os.close(parent)


def run(plan_path, mode):
    # This bootstrap dispatcher is pinned by the existing installed wrapper.
    # The private plan cannot select arbitrary unverified imports.
    account_home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    dispatcher_path = account_home / ".hepta-colab-releases/20261201-manage-control-dispatch-v2/release_dispatcher.py"
    dispatcher_sha = "6c94197c4da9211201fbbac3a748804eb37619f7ddf24c475230bc1d95cc4800"
    require(hashlib.sha256(dispatcher_path.read_bytes()).hexdigest() == dispatcher_sha,
            "DISPATCHER_BOOTSTRAP_HASH_MISMATCH")
    spec = importlib.util.spec_from_file_location("owned_cleanup_verified_dispatcher", dispatcher_path)
    dispatcher = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = dispatcher
    spec.loader.exec_module(dispatcher)
    plan = json.loads(dispatcher._read_file(Path(plan_path), private=True))
    require(hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == plan["helper_sha256"],
            "HELPER_HASH_MISMATCH")
    config_path = Path(plan["accounts_path"])
    require(config_path == account_home / ".config/hepta-colab/accounts.json"
            and Path(plan["release_map_path"]) == account_home / ".config/hepta-colab/release-map.json",
            "ORIGINAL_CONFIGURATION_PATH_MISMATCH")
    require(hashlib.sha256(dispatcher._read_file(config_path, private=True)).hexdigest()
            == plan["accounts_sha256"], "ACCOUNT_CONFIG_CHANGED")
    require(hashlib.sha256(dispatcher._read_file(Path(plan["release_map_path"]), private=True)).hexdigest()
            == plan["release_map_sha256"], "RELEASE_MAP_CHANGED")
    dispatch = dispatcher.make_plan([plan["account_alias"], "manage", "inventory"])
    require(dispatch.release == plan["control_release"]
            and dispatch.command[0] == sys.executable, "VERIFIED_RELEASE_OR_PYTHON_MISMATCH")
    release = Path(dispatch.command[5]).parent
    require(str(release) == plan["control_directory"], "VERIFIED_CONTROL_PATH_MISMATCH")
    sys.path.insert(0, str(release))
    import account_launcher
    import manage_colab
    import hepta_colab
    from authorize_colab import _open_status_parent
    os.environ["XDG_RUNTIME_DIR"] = "/run/user/" + str(os.getuid())
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=" + os.environ["XDG_RUNTIME_DIR"] + "/bus"
    logging.disable(logging.CRITICAL)
    entry = account_launcher.configure(plan["account_alias"], dispatcher._json_file(config_path))
    require(entry["state_dir"] == plan["state_dir"], "ACCOUNT_STATE_DIRECTORY_CHANGED")
    bootstrap = Path(entry["state_dir"]) / "bootstrap"
    require(bootstrap.is_dir() and (bootstrap / "provisioning").is_dir()
            and (bootstrap / "credentials").is_dir(), "ORIGINAL_JOURNAL_MISSING")
    backend = manage_colab.Backend(expected_email=entry["email"],
                                  quota_project=entry.get("quota_project"))
    try:
        journal = manage_colab.Journal(bootstrap)
        manager = manage_colab.Manager(journal, backend)
        with journal.locked():
            record = manager._record(plan["record_identity"]["key"])
            profile = manage_colab.private_read(record["profile_path"])
            artifact_bytes = dispatcher._read_file(Path(plan["artifact"]["path"]),
                                                   private=True, limit=1048576)
            ledger_path = Path(record["jobs_state_dir"]) / "jobs.sqlite3"
            with locked_existing_ledger(ledger_path, _open_status_parent) as db:
                rows = [dict(x) for x in db.execute("SELECT * FROM jobs WHERE endpoint=? AND kernel_id=?",
                        (record["endpoint"], record["kernel_id"])).fetchall()]
                identity = validate_local(plan, record, profile, rows, artifact_bytes)
                matches = [a for a in backend.assignments() if a.endpoint == record["endpoint"]]
                require(len(matches) == 1, "EXACT_SHARED_RUNTIME_NOT_FOUND")
                actual = manage_colab.assignment_projection(matches[0])
                actual.pop("endpoint")
                require(actual == record["requested_spec"], "RUNTIME_SPEC_CHANGED")
                receipt_path = Path(plan["receipt_path"])
                def load_receipt():
                    try:
                        return manage_colab.private_read(receipt_path)
                    except FileNotFoundError:
                        return None
                def save_receipt(value):
                    manage_colab.private_write(receipt_path, value)
                return cleanup_once(identity, record, backend, matches[0],
                                    load_receipt, save_receipt, mode)
    finally:
        backend.close()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--mode", choices=("inspect", "execute", "observe"), required=True)
    args = parser.parse_args()
    try:
        result = run(args.plan, args.mode)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0 if result["state"] in ("ready", "already_absent", "kernel_absence_verified") else 3
    except Exception as exc:
        code = getattr(exc, "code", "CLEANUP_EXCEPTION_" + type(exc).__name__.upper())
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z0-9_]+", code):
            code = "CLEANUP_REFUSED"
        print(json.dumps({"state": "blocked", "error_code": code,
                          "automatic_mutation_retry": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
