"""Normal-router retirement envelope with a durable future-request fence.

A distinct terminal only records current resource absence and retains historical
science UNKNOWN. Provider operations are reads; no allocation/replay/release.
"""
from pathlib import Path
import pwd
import time
import uuid
import hepta_compute_base as base
import resource_absence_contract_v1 as c
import resource_absence_io_v1 as io

COMMANDS = ("plan-retire-absent-history", "retire-absent-history",
            "inspect-retire-absent-history")
MANAGER = ("stage-plan-absent-history-retire", "stage-absent-history-retire",
           "stage-inspect-absent-history-retire")


class FileAPI:
    @staticmethod
    def _open_status_parent(path):
        parent = base.private_dir(Path(path).parent)
        # Resolve/ownership checks are the existing normal router contract.
        # Pin the exact checked directory for all leaf operations.
        fd = io.os.open(parent, io.os.O_RDONLY | io.os.O_DIRECTORY |
                        io.os.O_NOFOLLOW | io.os.O_CLOEXEC)
        return fd, Path(path).name


def get(router, request_id, budget):
    with io.database(FileAPI, router.store.database, budget, write_reservation=False) as db:
        values = io.rows(db, "jobs", "request_id=?", (request_id,), 1048576, 1)
        c.need(len(values) == 1, "NORMAL_REQUEST_MISSING")
        row = values[0]
        record = c.unique(row["data"])
        c.need(all(c.exact(record[k], row[k]) for k in
                   ("request_id", "digest", "provider", "account", "state")), "NORMAL_ROW_JOIN")
        c.need(type(row["lease_until"]) in (int, float)
               and type(record["lease_until"]) in (int, float)
               and row["lease_until"] == record["lease_until"], "NORMAL_LEASE_JOIN")
        return record


def save(router, previous, proposed, event, budget):
    c.need(event in {"resource_absence_plan", "resource_absence_fenced",
                     "resource_absence_pending", "resource_absence_retired"}, "FIXED_ROUTER_EVENT")
    proposed = c.clone(proposed)
    proposed["updated_at"] = c.now()
    proposed.setdefault("events", []).append({"at": c.now(), "event": event})
    c.retained_normal(proposed)
    data = c.canonical(proposed).decode()
    c.need(len(data.encode()) <= 1048576, "NORMAL_RECORD_CAP")
    with io.database(FileAPI, router.store.database, budget, write_reservation=True) as db:
        rows = io.rows(db, "jobs", "request_id=?", (previous["request_id"],), 1048576, 1)
        c.need(len(rows) == 1, "NORMAL_REQUEST_MISSING")
        row = rows[0]
        current = c.unique(row["data"])
        c.need(c.exact(current, previous), "NORMAL_COMPARE_AND_SWAP")
        if c.FIELD in current and current[c.FIELD].get("future_fence") is not None:
            c.need(c.exact(current[c.FIELD]["future_fence"], proposed[c.FIELD]["future_fence"]),
                   "NORMAL_FENCE_IMMUTABLE")
        c.need(all(current[k] == proposed[k] == row[k] for k in
                   ("request_id", "digest", "provider", "account")), "NORMAL_BINDING_IMMUTABLE")
        c.need(row["state"] not in base.TERMINAL or proposed["state"] == row["state"],
               "TERMINAL_JOB_CANNOT_BE_REVIVED")
        c.need(not (row["state"] == "PLANNED" and proposed.get("effects")
                   and row["lease_until"] <= time.time()), "PLAN_LEASE_EXPIRED_BEFORE_EFFECT")
        budget.charge("write_bytes", len(data.encode()))
        db.execute("UPDATE jobs SET state=?,lease_until=?,data=? WHERE request_id=?",
                   (proposed["state"], proposed["lease_until"], data, proposed["request_id"]))
        db.commit()
    return proposed


def manager_reply(reply, command, original, expected_plan=None):
    c.need(type(reply) is dict and reply.get("schema") == c.SCHEMA
           and reply.get("status") == "CURRENT_RESOURCE_ABSENCE_MAINTENANCE"
           and reply.get("command") == command
           and reply.get("request_id") == original["request_id"]
           and reply.get("key") == original["provision_key"]
           and reply.get("job_id") == original["adapter_job_id"]
           and type(reply.get("returncode")) is int and reply["returncode"] in (0, 2)
           and reply.get("scientific_state_unchanged") == "unknown"
           and reply.get("original_request_must_not_be_replayed") is True,
           "MANAGER_REPLY_ENVELOPE")
    result = reply.get("result")
    if result is None:
        return None
    c.need(type(result) is dict and result.get("scientific_state_unchanged") == "unknown"
           and result.get("original_request_must_not_be_replayed") is True,
           "MANAGER_REPLY_BOUNDARY")
    if command == MANAGER[0]:
        plan = result["plan"]
        c.need(c.validate_plan(plan) == result["plan_sha256"]
               and plan["original_normal_sha256"] == c.digest(c.canonical(original)),
               "MANAGER_PLAN_JOIN")
    else:
        c.need(result.get("plan_sha256") == expected_plan, "MANAGER_PLAN_HASH")
    return result


def final_artifact(reply):
    pin = reply.get("final_receipt")
    c.need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256", "metadata"}
           and type(pin["path"]) is str and Path(pin["path"]).is_absolute()
           and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 1048576
           and type(pin["sha256"]) is str and c.HEX.fullmatch(pin["sha256"])
           and type(pin["metadata"]) is list and len(pin["metadata"]) == 9
           and all(type(x) is int for x in pin["metadata"])
           and any(c.exact(pin, x) for x in reply.get("artifacts", [])),
           "MANAGER_FINAL_ARTIFACT_REQUIRED")
    return pin


def retain_reply(directory, reply, budget):
    name = "MANAGER_" + uuid.uuid4().hex + ".json"
    return io.write_json(FileAPI, directory / name, reply, budget)


def _perform(router, command, request_id, expected_plan, budget):
    c.need(command in COMMANDS, "MAINTENANCE_COMMAND")
    home = Path(pwd.getpwuid(io.os.geteuid()).pw_dir)
    c.need(router.home == home and router.store.root == home / ".local/state/hepta-compute",
           "FIXED_NORMAL_STATE_REQUIRED")
    request_lock = router.store.locks / ("request-" + c.digest(request_id.encode()) + ".lock")
    with io.file_lock(FileAPI, request_lock):
        current = get(router, request_id, budget)
        if c.FIELD in current:
            c.retained_normal(current)
            original = current[c.FIELD]["original"]
        else:
            original = current
            c.normal_original(original)
        c.need(router.accounts("colab", original["account"]) == [("colab", original["account"])],
               "CONFIGURED_ORIGINAL_ACCOUNT")
        # Validate the actual frozen source bytes through the unchanged normal
        # admission function; the original approval remains intact.
        source_pin = io.input_files(FileAPI, original, budget)
        source_raw, _ = io.read_file(FileAPI, original["source"], 262144, budget)
        base.validate_provider_intent("colab", original["intent"], source_raw)
        c.need(all(base.task_owned_colab_allocation(original, original["receipts"][name])
                   for name in ("allocate", "bind")), "NORMAL_OWNERSHIP_REQUIRED")
        account_lock = router.store.locks / ("account-" +
                       c.digest(("colab:" + original["account"]).encode()) + ".lock")
        with io.file_lock(FileAPI, account_lock):
            directory = io.private_directory(FileAPI, router.store.jobs /
                                             c.digest(request_id.encode()) / "current-resource-absence-v1")
            if c.FIELD in current and current[c.FIELD]["stage"] == "RETIRED":
                return {"record": current, "retained_retirement": True}
            if command == COMMANDS[0] and c.FIELD in current:
                c.need(current[c.FIELD]["stage"] == "PLANNED", "PLAN_ALREADY_ADVANCED")
                return {"record": current, "retained_plan": True}
            index = COMMANDS.index(command)
            if index:
                c.need(c.FIELD in current and type(expected_plan) is str
                       and expected_plan == c.validate_plan(current[c.FIELD]["plan"]),
                       "EXPECTED_PLAN_REQUIRED")
                if index == 1:
                    c.need(current[c.FIELD]["stage"] == "PLANNED", "NO_SECOND_RETIRE_REQUEST")
                    proposed = c.clone(current)
                    proposed[c.FIELD]["stage"] = "FENCED"
                    proposed[c.FIELD]["approval_sha256"] = expected_plan
                    proposed[c.FIELD]["future_fence"] = c.make_fence(proposed[c.FIELD]["plan"])
                    current = save(router, current, proposed, "resource_absence_fenced", budget)
                else:
                    c.need(current[c.FIELD]["stage"] in ("FENCED", "PENDING"),
                           "INSPECT_REQUIRES_PRIOR_REQUEST")
            args = ["manage", MANAGER[index], "--key", original["provision_key"],
                    "--job-id", original["adapter_job_id"], "--request-id", request_id]
            if index:
                args += ["--plan-sha256", expected_plan]
            # The unchanged normal account launcher performs all auth/release
            # source checks. This module never instantiates an SDK client.
            reply = router.call(original, args, timeout=660)
            reply_pin = retain_reply(directory, reply, budget)
            result = manager_reply(reply, MANAGER[index], original, expected_plan)
            if not index:
                c.need(reply["returncode"] == 0 and result is not None,
                       "MANAGER_PLAN_NOT_COMPLETE")
                final_artifact(reply)
                proposed = c.clone(original)
                proposed[c.FIELD] = {"schema": c.SCHEMA, "original": c.clone(original),
                    "plan": result["plan"], "stage": "PLANNED", "approval_sha256": None,
                    "future_fence": None, "manager_receipt": reply, "artifacts": [reply_pin]}
                current = save(router, current, proposed, "resource_absence_plan", budget)
            else:
                proposed = c.clone(current)
                envelope = proposed[c.FIELD]
                envelope["manager_receipt"] = reply
                envelope["artifacts"].append(reply_pin)
                # Missing/failed final receipt can never release the reservation.
                retired = result is not None and result.get("retired") is True
                if retired:
                    final_artifact(reply)
                    c.validate_proof(result["proof"], envelope["plan"])
                    envelope["stage"] = "RETIRED"
                    proposed["state"] = c.TERMINAL
                    proposed["lease_until"] = 0
                    event = "resource_absence_retired"
                else:
                    envelope["stage"] = "PENDING"
                    event = "resource_absence_pending"
                current = save(router, current, proposed, event, budget)
            return {"record": current, "manager_reply_file": reply_pin,
                    "source_inputs_checked": source_pin}


def _operate(router, command, request_id, expected_plan=None):
    budget, errors = io.Budget(), io.Errors()
    result = None
    receipt = None
    destination = None
    try:
        c.need(type(request_id) is str and base.SAFE_ID.fullmatch(request_id), "REQUEST_ID")
        directory = io.private_directory(FileAPI, router.store.jobs /
                                         c.digest(request_id.encode()) / "current-resource-absence-v1")
        destination = directory / ("ROUTER_" + uuid.uuid4().hex + ".json")
        result = _perform(router, command, request_id, expected_plan, budget)
    except BaseException as exc:
        errors.add("router_operation", exc)
    report = {"schema": c.SCHEMA, "request_id": request_id, "command": command,
              "complete": result is not None, "result": result, "budget": budget.public(),
              "failures": errors.failures,
              "primary_error": c.error_type(errors.primary) if errors.primary is not None else None,
              "scientific_state_unchanged": "unknown", "provider_retry_authorized": False}
    if destination is not None:
        try:
            receipt = io.write_json(FileAPI, destination, report, budget)
        except BaseException as exc:
            errors.add("router_final_receipt", exc, True)
    if errors.primary is not None:
        raise base.RouterError("CURRENT_RESOURCE_RETIREMENT_INCOMPLETE", {
            "first_error": c.error_type(errors.primary), "failures": errors.failures,
            "receipt": receipt, "artifacts": [receipt] if receipt else [],
            "original_request_must_not_be_replayed": True}) from errors.primary
    return {**result, "maintenance_receipt": receipt, "artifacts": [receipt],
            "scientific_state_unchanged": "unknown"}


def operate(router, command, request_id, expected_plan=None):
    with io.capture_failures():
        return _operate(router, command, request_id, expected_plan)

