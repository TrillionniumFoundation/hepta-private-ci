"""Normal manager entry for a new, separately approved CPU600 closure.

Plan is provider-read-free apart from the unchanged authorization constructor.
Close has at most one durable unassign intent; inspect cannot retry a mutation.
All original records are retained. No scientific receipt is invented.
"""
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import json
import sys
import time
import uuid
import cpu600_stage_current_contract_v2 as c
import cpu600_stage_current_io_v2 as io
import cpu600_stage_current_backend_v2 as remote

COMMANDS = ("stage-plan-cpu600-close-current-v2", "stage-close-cpu600-current-v2",
            "stage-inspect-cpu600-close-current-v2")
SOURCE_NAMES = ("cpu600_stage_current_contract_v2.py", "cpu600_stage_current_io_v2.py",
                "cpu600_stage_current_backend_v2.py", "cpu600_stage_current_control_v2.py", "manage_colab.py")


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
    base = io.private_directory(api, manager.journal.root / "cpu600-stage-close-current-v2")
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
        c.need(current[c.FIELD]["state"] != "CLOSED" or c.exact(
            current[c.FIELD], proposed[c.FIELD]), "MANAGER_CLOSED_IMMUTABLE")
        old_intent = current[c.FIELD]["unassign_intent"]
        c.need(old_intent is None or c.exact(old_intent, proposed[c.FIELD]["unassign_intent"]),
               "UNASSIGN_INTENT_IMMUTABLE")
    io.write_json(api, manager.journal.path(record["key"]), proposed, budget, expected=pin)
    # Keep the progress object owned by the caller; replacing it would silently
    # orphan a subsequently recorded observation or the durable release intent.
    record["updated_at"] = proposed["updated_at"]


def plan_operation(api, manager, request_id, key, job_id, budget):
    normal = io.read_normal(api, request_id, budget)
    if c.FIELD in normal:
        c.retained_normal(normal)
        c.need(normal[c.FIELD]["stage"] == "PLANNED", "PLAN_ALREADY_ADVANCED")
        normal = normal[c.FIELD]["original"]
    c.normal_original(normal)
    c.need(key == normal["provision_key"] and job_id == normal["adapter_job_id"], "PLAN_ARGUMENT_JOIN")
    with io.manager_lock(api, manager.journal):
        with io.database(api, manager.journal.root.parent / "jobs/jobs.sqlite3",
                         budget, write_reservation=True) as db:
            snap = io.snapshot(api, manager, normal, db, budget)
            plan = {"schema": c.SCHEMA, "scope": snap["scope"],
                    "original_normal_sha256": c.digest(c.canonical(normal)),
                    "snapshot_sha256": c.digest(c.canonical(snap)), "failure": snap["failure"],
                    "source_files": source_files(api, budget), "input_files": snap["input_files"],
                    "limits": c.LIMITS, "allowed_effects": c.ALLOWED}
            ph = c.validate_plan(plan)
            root, plan_path, snapshot_path = paths(api, manager, key)
            snap_pin = io.put_once(api, snapshot_path, snap, budget)
            plan_pin = io.put_once(api, plan_path, plan, budget)
            return {"plan": plan, "plan_sha256": ph, "scope": snap["scope"],
                    "snapshot": snap_pin, "plan_file": plan_pin, "closed": False,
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
           and c.exact(snap["failure"], plan["failure"])
           and c.digest(c.canonical(snap["original_normal"])) == plan["original_normal_sha256"],
           "PLAN_SNAPSHOT_JOIN")
    return root, plan, snap


def recheck_plan(api, plan, snap, budget):
    c.need(c.exact(source_files(api, budget), plan["source_files"]), "MAINTENANCE_SOURCE_CHANGED")
    c.need(c.exact(io.input_files(api, snap["original_normal"], budget), plan["input_files"]),
           "APPROVED_INPUT_CHANGED")


def new_progress(original, plan):
    record = c.clone(original)
    record["phase"] = c.PHASE
    record[c.FIELD] = {"schema": c.SCHEMA, "original": c.clone(original), "plan": c.clone(plan),
                       "state": "PENDING", "attempts": 1, "unassign_intent": None,
                       "unassign_observation": None, "observations": [], "proof": None}
    c.retained_manager(record)
    return record


def close_operation(api, manager, request_id, key, job_id, ph, budget, *, observe_only):
    normal = io.read_normal(api, request_id, budget)
    c.retained_normal(normal)
    env = normal[c.FIELD]
    c.need(env["stage"] in {"REQUESTED", "PENDING", "CLOSED"}
           and env["approval_sha256"] == ph == c.validate_plan(env["plan"])
           and key == normal["provision_key"] and job_id == normal["adapter_job_id"],
           "DURABLE_NORMAL_APPROVAL_REQUIRED")
    with io.manager_lock(api, manager.journal):
        with io.database(api, manager.journal.root.parent / "jobs/jobs.sqlite3",
                         budget, write_reservation=True) as db:
            root, plan, snap = read_bound_plan(api, manager, key, ph, budget)
            c.need(c.exact(plan, env["plan"]), "NORMAL_MANAGER_PLAN_JOIN")
            current, _ = io.load_manager(api, manager, key, budget)
            if current.get("phase") == c.PHASE:
                c.retained_manager(current)
                c.need(c.exact(current[c.FIELD]["plan"], plan), "MANAGER_RETAINED_PLAN")
                if current[c.FIELD]["state"] == "CLOSED":
                    return c.public_manager(current)
                c.need(observe_only, "PENDING_USE_INSPECT_NO_REPLAY")
                c.need(current[c.FIELD]["attempts"] < c.LIMITS["max_inspections"],
                       "INSPECTION_CAP")
                current[c.FIELD]["attempts"] += 1
            else:
                c.need(not observe_only and c.exact(current, snap["original_manager"]),
                       "ORIGINAL_MANAGER_SNAPSHOT")
                current = new_progress(current, plan)
            io.recheck(api, manager, snap, db, budget)
            recheck_plan(api, plan, snap, budget)
            save_manager(api, manager, current, budget)
            progress = current[c.FIELD]
            c.need(len(progress["observations"]) + (2 if observe_only else 3) <= 32,
                   "RETAINED_OBSERVATION_CAP")
            first, assignment = remote.observe(manager.backend, plan["scope"], budget, api)
            progress["observations"].append(first)
            save_manager(api, manager, current, budget)
            if first["present"] and not observe_only:
                c.need(progress["unassign_intent"] is None, "RELEASE_ALREADY_ATTEMPTED")
                preconditions = remote.present_preconditions(manager.backend, assignment, snap, budget, api)
                io.put_once(api, root / "PRESENT_PRECONDITIONS.json", preconditions, budget)
                io.recheck(api, manager, snap, db, budget)
                recheck_plan(api, plan, snap, budget)
                progress["unassign_intent"] = {
                    "plan_sha256": ph, "endpoint": plan["scope"]["endpoint"],
                    "submit_attempts": 1, "at": c.now(),
                    "preconditions_sha256": c.digest(c.canonical(preconditions))}
                save_manager(api, manager, current, budget)  # durable BEFORE normal unassign
                try:
                    progress["unassign_observation"] = remote.release_once(
                        manager.backend, plan["scope"], budget)
                except BaseException as exc:
                    progress["unassign_observation"] = {
                        "effect": "unassign", "status": "raised", "error": c.error_type(exc),
                        "endpoint": plan["scope"]["endpoint"], "at": c.now(),
                        "completion_proven_by_return": False}
                    # Preserve the original release error; a later INSPECT alone
                    # may establish absence. No second mutation is authorized.
                    errors = io.Errors()
                    errors.add("normal_unassign", exc)
                    errors.clean("save_release_failure", lambda: save_manager(
                        api, manager, current, budget))
                    errors.raise_first()
                save_manager(api, manager, current, budget)
                first, assignment = remote.observe(manager.backend, plan["scope"], budget, api)
                progress["observations"].append(first)
                save_manager(api, manager, current, budget)
            if first["present"]:
                return c.public_manager(current)
            time.sleep(2.0)
            second, _ = remote.observe(manager.backend, plan["scope"], budget, api)
            progress["observations"].append(second)
            save_manager(api, manager, current, budget)
            if second["present"]:
                return c.public_manager(current)
            io.recheck(api, manager, snap, db, budget)
            recheck_plan(api, plan, snap, budget)
            proof = {"schema": c.SCHEMA, "plan_sha256": ph, "scope": plan["scope"],
                     "mode": "NORMAL_RELEASE_THEN_ABSENT" if progress["unassign_intent"] else "ALREADY_ABSENT",
                     "observations": [first, second],
                     "unassign_intent": progress["unassign_intent"],
                     "unassign_observation": progress["unassign_observation"],
                     "original_rechecked": True, "current_endpoint_absent": True,
                     "scientific_state_unchanged": "unknown", "historical_remote_effect": "unknown",
                     "original_request_must_not_be_replayed": True}
            c.validate_proof(proof, plan)
            io.put_once(api, root / "CLOSURE_PROOF.json", proof, budget)
            progress.update(state="CLOSED", proof=proof)
            save_manager(api, manager, current, budget)
            return c.public_manager(current)


def _cli(api, args):
    """Bounded JSON response with an independent final receipt on every admitted path."""
    budget, errors = io.Budget(), io.Errors()
    backend = manager = None
    result = None
    artifacts, final_receipt = [], None
    sink_out, sink_err = RedactedOutput(), RedactedOutput()
    operation_id = uuid.uuid4().hex
    destination = None
    with redirect_stdout(sink_out), redirect_stderr(sink_err):
        try:
            backend = (api.Backend(args.expected_email, quota_project=args.quota_project)
                       if args.quota_project else api.Backend(args.expected_email))
            manager = api.Manager(JournalView(api, args.state_dir), backend)
            destination = directory(api, manager, args.key) / ("OPERATION_" + operation_id + ".json")
            if args.command == COMMANDS[0]:
                result = plan_operation(api, manager, args.request_id, args.key, args.job_id, budget)
            else:
                result = close_operation(api, manager, args.request_id, args.key, args.job_id,
                                         args.plan_sha256, budget,
                                         observe_only=args.command == COMMANDS[2])
        except BaseException as exc:
            errors.add("manager_operation", exc)
        finally:
            if backend is not None:
                errors.clean("backend.close", backend.close)
    reply = {"schema": c.SCHEMA, "status": "CPU600_MAINTENANCE", "command": args.command,
             "request_id": args.request_id, "key": args.key, "job_id": args.job_id,
             "result": result, "complete": result is not None, "failures": errors.failures,
             "primary_error": c.error_type(errors.primary) if errors.primary is not None else None,
             "budget": budget.public(), "sdk_stdout_characters_redacted": sink_out.characters,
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

