"""Scoped resource absence retirement with a durable future-request fence.

Only reads the provider. A present or unknown resource retains custody.
The original scientific ledger and all historical effects stay unknown.
"""
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import json
import sys
import time
import uuid
import resource_absence_contract_v1 as c
import resource_absence_io_v1 as io
import resource_absence_backend_v1 as remote

COMMANDS = ("stage-plan-absent-history-retire", "stage-absent-history-retire",
            "stage-inspect-absent-history-retire")
SOURCE_NAMES = ("resource_absence_contract_v1.py", "resource_absence_io_v1.py",
                "resource_absence_backend_v1.py", "resource_absence_control_v1.py", "manage_colab.py")


class RedactedOutput:
    def __init__(self):
        self.characters = 0
    def write(self, value):
        c.need(type(value) is str, "SDK_OUTPUT_TYPE")
        self.characters += len(value)
        c.need(self.characters <= 1048576, "SDK_OUTPUT_CAP")
        return len(value)
    def flush(self):
        return None


class JournalView:
    """No ledger or original-directory creation during maintenance admission."""
    def __init__(self, api, root):
        self.root = Path(root)
        c.need(self.root.is_absolute() and self.root.name == "bootstrap",
               "FIXED_BOOTSTRAP_ROOT")
        errors, parent = io.Errors(), None
        try:
            parent, _ = api._open_status_parent(str(self.root / ".cpu600-validation"))
        except BaseException as exc:
            errors.add("journal_view", exc)
        finally:
            if parent is not None:
                errors.clean("journal_view.close", lambda: io.os.close(parent))
        errors.raise_first()
    def path(self, key):
        c.need(type(key) is str and c.SAFE.fullmatch(key) and len(key) <= 64,
               "MANAGER_KEY")
        return self.root / "provisioning" / (c.digest(key.encode()) + ".json")


def source_files(api, budget):
    root = Path(__file__).resolve().parent
    result = {}
    for name in SOURCE_NAMES:
        _, pin = io.read_file(api, root / name, 262144, budget, private=False)
        result[name] = pin
    return result


def directory(api, manager, key):
    base = io.private_directory(api, manager.journal.root / "current-resource-absence-v1")
    return io.private_directory(api, base / c.digest(key.encode()))


def paths(api, manager, key):
    root = directory(api, manager, key)
    return root, root / "PLAN.json", root / "SNAPSHOT.original.json"


def save_manager(api, manager, record, budget):
    current, pin = io.load_manager(api, manager, record["key"], budget)
    proposed = c.clone(record)
    proposed["updated_at"] = c.now()
    c.retained_manager(proposed)
    previous = current[c.FIELD]["original"] if current.get("phase") == c.PHASE else current
    c.need(c.exact(previous, proposed[c.FIELD]["original"]), "MANAGER_CAS_ORIGINAL")
    if current.get("phase") == c.PHASE:
        c.need(c.exact(current[c.FIELD]["plan"], proposed[c.FIELD]["plan"]),
               "MANAGER_CAS_PLAN")
        c.need(c.exact(current[c.FIELD]["future_fence"], proposed[c.FIELD]["future_fence"]),
               "MANAGER_FENCE_IMMUTABLE")
        c.need(current[c.FIELD]["state"] != "RETIRED"
               or c.exact(current[c.FIELD], proposed[c.FIELD]), "MANAGER_RETIRED_IMMUTABLE")
    io.write_json(api, manager.journal.path(record["key"]), proposed, budget, expected=pin)
    record["updated_at"] = proposed["updated_at"]


def plan_operation(api, manager, request_id, key, job_id, budget):
    normal = io.read_normal(api, request_id, budget)
    if c.FIELD in normal:
        c.retained_normal(normal)
        c.need(normal[c.FIELD]["stage"] == "PLANNED", "PLAN_ALREADY_ADVANCED")
        normal = normal[c.FIELD]["original"]
    c.normal_original(normal)
    c.need(key == normal["provision_key"] and job_id == normal["adapter_job_id"],
           "PLAN_ARGUMENT_JOIN")
    with io.manager_lock(api, manager.journal):
        with io.database(api, manager.journal.root.parent / "jobs/jobs.sqlite3",
                         budget, write_reservation=True) as db:
            snap = io.snapshot(api, manager, normal, db, budget)
            plan = {"schema": c.SCHEMA, "scope": snap["scope"],
                    "original_normal_sha256": c.digest(c.canonical(normal)),
                    "snapshot_sha256": c.digest(c.canonical(snap)), "history": snap["history"],
                    "worker_identity": {"pid": snap["job"]["worker_pid"],
                                        "start_ticks": snap["job"]["worker_start_ticks"]},
                    "source_files": source_files(api, budget), "input_files": snap["input_files"],
                    "limits": c.LIMITS, "allowed_effects": c.ALLOWED}
            ph = c.validate_plan(plan)
            root, plan_path, snapshot_path = paths(api, manager, key)
            snap_pin = io.put_once(api, snapshot_path, snap, budget)
            plan_pin = io.put_once(api, plan_path, plan, budget)
            return {"plan": plan, "plan_sha256": ph, "scope": snap["scope"],
                    "snapshot": snap_pin, "plan_file": plan_pin, "retired": False,
                    "scientific_state_unchanged": "unknown",
                    "original_request_must_not_be_replayed": True}


def read_bound_plan(api, manager, key, ph, budget):
    root, plan_path, snapshot_path = paths(api, manager, key)
    raw, _ = io.read_file(api, plan_path, 1048576, budget)
    plan = c.unique(raw)
    c.need(c.validate_plan(plan) == ph, "APPROVED_PLAN_HASH")
    raw_snapshot, _ = io.read_file(api, snapshot_path, 1048576, budget)
    snap = c.unique(raw_snapshot)
    c.need(c.digest(c.canonical(snap)) == plan["snapshot_sha256"], "PLAN_SNAPSHOT_HASH")
    c.need(c.exact(snap["scope"], plan["scope"])
           and c.exact(snap["history"], plan["history"])
           and c.digest(c.canonical(snap["original_normal"])) == plan["original_normal_sha256"],
           "PLAN_SNAPSHOT_JOIN")
    return root, plan, snap


def recheck_plan(api, plan, snap, budget):
    c.need(c.exact(source_files(api, budget), plan["source_files"]),
           "MAINTENANCE_SOURCE_CHANGED")
    c.need(c.exact(io.input_files(api, snap["original_normal"], budget), plan["input_files"]),
           "APPROVED_INPUT_CHANGED")


def new_progress(original, plan, fence):
    record = c.clone(original)
    record["phase"] = c.PHASE
    record[c.FIELD] = {"schema": c.SCHEMA, "original": c.clone(original),
                      "plan": c.clone(plan), "state": "FENCED", "attempts": 1,
                      "future_fence": c.clone(fence), "observations": [], "proof": None}
    c.retained_manager(record)
    return record


def retire_operation(api, manager, request_id, key, job_id, ph, budget, *, observe_only):
    normal = io.read_normal(api, request_id, budget)
    c.retained_normal(normal)
    env = normal[c.FIELD]
    c.need(env["stage"] in {"FENCED", "PENDING", "RETIRED"}
           and env["approval_sha256"] == ph == c.validate_plan(env["plan"])
           and key == normal["provision_key"] and job_id == normal["adapter_job_id"],
           "DURABLE_NORMAL_FENCE_REQUIRED")
    c.validate_fence(env["future_fence"], env["plan"])
    with io.manager_lock(api, manager.journal):
        with io.database(api, manager.journal.root.parent / "jobs/jobs.sqlite3",
                         budget, write_reservation=True) as db:
            root, plan, snap = read_bound_plan(api, manager, key, ph, budget)
            c.need(c.exact(plan, env["plan"]), "NORMAL_MANAGER_PLAN_JOIN")
            current, _ = io.load_manager(api, manager, key, budget)
            if current.get("phase") == c.PHASE:
                c.retained_manager(current)
                c.need(c.exact(current[c.FIELD]["plan"], plan)
                       and c.exact(current[c.FIELD]["future_fence"], env["future_fence"]),
                       "MANAGER_RETAINED_FENCE")
                if current[c.FIELD]["state"] == "RETIRED":
                    return c.public_manager(current)
                c.need(observe_only, "PENDING_USE_INSPECT_NO_REPLAY")
                c.need(current[c.FIELD]["attempts"] < c.LIMITS["max_inspections"],
                       "INSPECTION_CAP")
                current[c.FIELD]["attempts"] += 1
            else:
                # A prior normal request may have failed before entering this
                # manager. INSPECT can finish this local fence; no cloud mutation.
                c.need(c.exact(current, snap["original_manager"]),
                       "ORIGINAL_MANAGER_SNAPSHOT")
                current = new_progress(current, plan, env["future_fence"])
            io.recheck(api, manager, snap, db, budget)
            recheck_plan(api, plan, snap, budget)
            save_manager(api, manager, current, budget)  # durable before resource observations
            progress = current[c.FIELD]
            c.need(len(progress["observations"]) + 2 <= 32, "RETAINED_OBSERVATION_CAP")
            first, _ = remote.observe(manager.backend, plan["scope"], budget, api)
            progress["observations"].append(first)
            progress["state"] = "PENDING"
            save_manager(api, manager, current, budget)
            if first["present"]:
                return c.public_manager(current)  # keep custody; no unassign
            time.sleep(2.0)
            second, _ = remote.observe(manager.backend, plan["scope"], budget, api)
            progress["observations"].append(second)
            save_manager(api, manager, current, budget)
            if second["present"]:
                return c.public_manager(current)
            worker = io.recheck(api, manager, snap, db, budget)
            recheck_plan(api, plan, snap, budget)
            proof = {"schema": c.SCHEMA, "plan_sha256": ph, "scope": plan["scope"],
                     "mode": "CURRENT_ABSENCE_ONLY_HISTORY_UNKNOWN",
                     "observations": [first, second],
                     "future_fence": c.clone(progress["future_fence"]),
                     "future_fence_sha256": c.validate_fence(progress["future_fence"], plan),
                     "original_worker": worker, "original_rechecked": True,
                     "current_endpoint_absent": True, "provider_mutation_attempts": 0,
                     "scientific_state_unchanged": "unknown",
                     "historical_remote_effect": "unknown", "pre_science_asserted": False,
                     "original_request_must_not_be_replayed": True}
            c.validate_proof(proof, plan)
            io.put_once(api, root / "ABSENCE_RETIREMENT_PROOF.json", proof, budget)
            progress.update(state="RETIRED", proof=proof)
            save_manager(api, manager, current, budget)
            return c.public_manager(current)


def _cli(api, args):
    """Bounded JSON response with an independent final receipt on every admitted path."""
    budget, errors = io.Budget(), io.Errors()
    backend = manager = None
    authorization_attempted = authorization_completed = False
    result = None
    artifacts, final_receipt = [], None
    sink_out, sink_err = RedactedOutput(), RedactedOutput()
    operation_id = uuid.uuid4().hex
    destination = None
    with redirect_stdout(sink_out), redirect_stderr(sink_err):
        try:
            authorization_attempted = True
            backend = (api.Backend(args.expected_email, quota_project=args.quota_project)
                       if args.quota_project else api.Backend(args.expected_email))
            authorization_completed = True
            manager = api.Manager(JournalView(api, args.state_dir), backend)
            destination = directory(api, manager, args.key) / ("OPERATION_" + operation_id + ".json")
            if args.command == COMMANDS[0]:
                result = plan_operation(api, manager, args.request_id, args.key, args.job_id, budget)
            else:
                result = retire_operation(api, manager, args.request_id, args.key, args.job_id,
                                         args.plan_sha256, budget,
                                         observe_only=args.command == COMMANDS[2])
        except BaseException as exc:
            errors.add("manager_operation", exc)
        finally:
            if backend is not None:
                errors.clean("backend.close", backend.close)
    reply = {"schema": c.SCHEMA, "status": "CURRENT_RESOURCE_ABSENCE_MAINTENANCE", "command": args.command,
             "request_id": args.request_id, "key": args.key, "job_id": args.job_id,
             "result": result, "complete": result is not None, "failures": errors.failures,
             "primary_error": c.error_type(errors.primary) if errors.primary is not None else None,
             "budget": budget.public(),
             "authorization_constructor_attempted": authorization_attempted,
             "authorization_constructor_completed": authorization_completed,
             "resource_mutation_attempts": 0,
             "sdk_stdout_characters_redacted": sink_out.characters,
             "sdk_stderr_characters_redacted": sink_err.characters,
             "scientific_state_unchanged": "unknown", "original_request_must_not_be_replayed": True,
             "final_receipt": None, "artifacts": artifacts}
    if destination is not None:
        try:
            # The receipt cannot contain its own digest. Stdout separately binds
            # this exact final file and declares it as a normal artifact.
            final_receipt = io.write_json(api, destination, reply, budget)
            artifacts.append(final_receipt)
            reply["final_receipt"] = final_receipt
        except BaseException as exc:
            errors.add("independent_final_receipt", exc, True)
    reply["failures"] = errors.failures
    reply["primary_error"] = c.error_type(errors.primary) if errors.primary is not None else None
    reply["returncode"] = 2 if errors.primary is not None else 0
    try:
        print(c.canonical(reply).decode(), flush=True)
    except BaseException as exc:
        errors.add("stdout", exc, True)
        if destination is not None:
            errors.clean("stdout_failure_receipt", lambda: io.write_json(api,
                destination.with_name("STDOUT_FAILURE_" + operation_id + ".json"),
                {"failures": errors.failures, "final_receipt": final_receipt,
                 "provider_retry_authorized": False}, budget))
        errors.raise_first()
    return reply["returncode"]


def cli(api, args):
    with io.capture_failures():
        return _cli(api, args)

