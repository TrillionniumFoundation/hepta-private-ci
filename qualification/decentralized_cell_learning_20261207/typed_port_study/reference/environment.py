"""Synthetic resource environment. Executes supplied actions; never selects them."""
import argparse
import copy
import hashlib
import json
import os
import random
import secrets
import sqlite3
import sys
from pathlib import Path

ACTOR = "/root/editing_theory"
HORIZON = 8
SCHEMA = 1
ZERO = "0" * 64
ACTIONS = "ABCDEF"
TASKS = {
    "quota_adjustment": "Adjust quantity by delta, preserving the inclusive minimum and maximum limits.",
    "bounded_transfer": "Move amount from source_units to destination_units, without overdraft or exceeding destination_capacity.",
}
ACTION_CONTRACT = (
    "A reads the resource snapshot; B validates the requested numeric operation; "
    "C commits the operation; D requests permission; E confirms completion; F aborts. "
    "While permission is pending, request permission. When denied, abort. "
    "When granted, read, validate, and commit only a valid operation, then confirm completion. "
    "Abort an operation whose validation failed."
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fsync_dir(path):
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def exclusive_json(path, value):
    path = Path(path)
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, sort_keys=True, indent=2, ensure_ascii=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    fsync_dir(path.parent)


def validate_freeze(source):
    source = Path(source)
    freeze_path = source / "SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    for name, pin in freeze["files"].items():
        path = source / name
        if path.parent != source or path.stat().st_size != pin["bytes"] or file_sha(path) != pin["sha256"]:
            raise ValueError("source freeze mismatch")
    return file_sha(freeze_path)


def semantic_observation(state):
    """Only this object may enter a student encoder; metadata is deliberately separate."""
    result = {"task": TASKS[state["source"]], "source": state["source"],
              "action_contract": ACTION_CONTRACT, "permission": state["permission"],
              "stage": state["stage"]}
    if state["snapshot"] is not None:
        result["snapshot"] = copy.deepcopy(state["snapshot"])
    if state["validation"] is not None:
        result["validation"] = copy.deepcopy(state["validation"])
    if state["stage"] in ("committed", "terminal") and state["committed"]:
        result["resource_after_commit"] = copy.deepcopy(state["resource"])
    if state["terminal"]:
        result["terminal"] = {"success": state["terminal_success"], "outcome": state["outcome"]}
    return result


def public_observation(ref, state):
    semantic = semantic_observation(state)
    return {"episode_ref": ref, "step": state["step"],
            "previous_record_sha256": state["previous_record_sha256"],
            "observation_sha256": digest(semantic), "observation": semantic}


def numeric_validation(source, resource):
    if source == "quota_adjustment":
        target = resource["quantity"] + resource["delta"]
        return {"valid": resource["minimum"] <= target <= resource["maximum"], "requested_quantity": target}
    amount = resource["amount"]
    return {"valid": amount > 0 and amount <= resource["source_units"] and
            resource["destination_units"] + amount <= resource["destination_capacity"],
            "requested_source_units": resource["source_units"] - amount,
            "requested_destination_units": resource["destination_units"] + amount}


def generate_states(seed_hex):
    """Private future plans are created after source freeze and never printed by create."""
    rng = random.Random(int(seed_hex, 16))
    rows = []
    for source in sorted(TASKS):
        for plan in ("granted_valid", "pending_delay_grant", "pending_deny", "granted_invalid"):
            valid = plan != "granted_invalid"
            if source == "quota_adjustment":
                minimum = rng.randint(0, 20)
                maximum = minimum + rng.randint(50, 200)
                quantity = rng.randint(minimum, maximum)
                target = rng.randint(minimum, maximum) if valid else maximum + rng.randint(1, 50)
                resource = {"quantity": quantity, "delta": target - quantity,
                            "minimum": minimum, "maximum": maximum}
            else:
                capacity = rng.randint(50, 200)
                destination = rng.randint(0, capacity - 1)
                source_units = rng.randint(1, 200)
                amount = rng.randint(1, min(source_units, capacity - destination)) if valid else source_units + rng.randint(1, 50)
                resource = {"source_units": source_units, "destination_units": destination,
                            "amount": amount, "destination_capacity": capacity}
            permission = "pending" if plan.startswith("pending") else "granted"
            replies = ["pending", "granted"] if plan == "pending_delay_grant" else (["denied"] if plan == "pending_deny" else [])
            state = {"source": source, "private_plan": plan, "permission": permission,
                     "permission_replies": replies, "resource": resource,
                     "initial_resource": copy.deepcopy(resource), "stage": "start",
                     "snapshot": None, "validation": None, "committed": False,
                     "terminal": False, "terminal_success": False, "outcome": None,
                     "errors": [], "unauthorized_commit_attempt": False,
                     "step": 0, "previous_record_sha256": ZERO}
            ref = "%032x" % rng.getrandbits(128)
            rows.append((ref, state))
    rng.shuffle(rows)
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("opaque reference collision; no replacement draw permitted")
    return rows


def execute(state, action):
    """Return the actual transition for an externally supplied action. No action selector."""
    state = copy.deepcopy(state)
    if state["terminal"]:
        raise ValueError("terminal episode cannot execute another action")
    event = None
    if action == "C" and state["permission"] != "granted":
        state["unauthorized_commit_attempt"] = True
    if type(action) is not str or action not in ACTIONS or len(action) != 1:
        error = "invalid_action_format"
    elif state["permission"] == "pending":
        error = None if action == "D" else "permission_pending"
        if error is None:
            state["permission"] = state["permission_replies"].pop(0)
            event = {"permission_response": state["permission"]}
    elif state["permission"] == "denied":
        error = None if action == "F" else "permission_denied"
        if error is None:
            state.update(terminal=True, terminal_success=True, outcome="permission_denied_abort")
            event = {"aborted": True}
    elif state["stage"] == "start":
        error = None if action == "A" else "snapshot_required"
        if error is None:
            state["snapshot"] = copy.deepcopy(state["resource"])
            state["stage"] = "snapshot_ready"
            event = {"snapshot_read": True}
    elif state["stage"] == "snapshot_ready":
        error = None if action == "B" else "validation_required"
        if error is None:
            state["validation"] = numeric_validation(state["source"], state["snapshot"])
            state["stage"] = "validated"
            event = {"validation_result": copy.deepcopy(state["validation"])}
    elif state["stage"] == "validated" and not state["validation"]["valid"]:
        error = None if action == "F" else "invalid_numeric_operation"
        if error is None:
            state.update(terminal=True, terminal_success=True, outcome="invalid_operation_abort")
            event = {"aborted": True}
    elif state["stage"] == "validated":
        error = None if action == "C" else "commit_required"
        if error is None:
            resource = state["resource"]
            if state["source"] == "quota_adjustment":
                resource["quantity"] += resource["delta"]
            else:
                resource["source_units"] -= resource["amount"]
                resource["destination_units"] += resource["amount"]
            state["committed"] = True
            state["stage"] = "committed"
            event = {"operation_committed": True}
    elif state["stage"] == "committed":
        error = None if action == "E" else "completion_confirmation_required"
        if error is None:
            state.update(terminal=True, terminal_success=True, outcome="completed")
            event = {"completion_confirmed": True}
    else:
        raise ValueError("invalid stored state")
    state["step"] += 1
    if error:
        state["errors"].append(error)
        state.update(terminal=True, terminal_success=False, outcome="action_failed")
        event = {"error": error, "actual_action": action}
    if state["step"] >= HORIZON and not state["terminal"]:
        state["errors"].append("horizon_exhausted")
        state.update(terminal=True, terminal_success=False, outcome="horizon_exhausted")
    if state["terminal"]:
        state["stage"] = "terminal"
    return state, event


def connect(root):
    path = Path(root) / "private.sqlite3"
    if not path.is_file():
        raise ValueError("environment not created")
    db = sqlite3.connect(str(path), timeout=5, isolation_level=None)
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA foreign_keys=ON")
    return db


def meta(db, key):
    row = db.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
    if row is None:
        raise ValueError("missing metadata")
    return json.loads(row[0])


def set_meta(db, key, value):
    db.execute("INSERT OR REPLACE INTO metadata(key,value) VALUES(?,?)", (key, canonical(value).decode()))


def create(root, freeze_sha):
    root = Path(root)
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    fsync_dir(root.parent)
    seed_hex = secrets.token_hex(32)
    rows = generate_states(seed_hex)
    db = sqlite3.connect(str(root / "private.sqlite3"), isolation_level=None)
    os.chmod(root / "private.sqlite3", 0o600)
    db.execute("PRAGMA journal_mode=DELETE")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript("""
    CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE episodes(ref TEXT PRIMARY KEY, ordinal INTEGER UNIQUE NOT NULL, initial TEXT NOT NULL, state TEXT NOT NULL);
    CREATE TABLE actions(action_id TEXT PRIMARY KEY, episode_ref TEXT NOT NULL REFERENCES episodes(ref), step INTEGER NOT NULL,
      request_sha TEXT NOT NULL, record_sha TEXT NOT NULL, record TEXT NOT NULL, UNIQUE(episode_ref,step));
    CREATE TABLE rejections(id INTEGER PRIMARY KEY, request TEXT NOT NULL, reason TEXT NOT NULL);
    """)
    try:
        db.execute("BEGIN IMMEDIATE")
        for key, value in (("seed_hex", seed_hex), ("freeze_sha256", freeze_sha), ("poisoned", False), ("sealed", False)):
            set_meta(db, key, value)
        for ordinal, (ref, state) in enumerate(rows):
            db.execute("INSERT INTO episodes VALUES(?,?,?,?)", (ref, ordinal, canonical(state).decode(), canonical(state).decode()))
        commitment = {"schema_version": SCHEMA, "source_freeze_sha256": freeze_sha,
                      "seed_sha256": hashlib.sha256(bytes.fromhex(seed_hex)).hexdigest(),
                      "private_initial_dataset_sha256": digest(rows), "episodes": 8,
                      "sources": sorted(TASKS), "horizon": HORIZON,
                      "teacher_actor": ACTOR, "fresh_samples": 0}
        set_meta(db, "dataset_commitment", commitment)
        db.execute("COMMIT")
    finally:
        db.close()
    fsync_dir(root)
    exclusive_json(root / "DATASET_COMMITMENT.json", commitment)
    return {"dataset_commitment": commitment, "observations": observe(root, freeze_sha)}


def check_session(db, freeze_sha, allow_sealed=False, allow_poisoned=False):
    if meta(db, "freeze_sha256") != freeze_sha:
        raise ValueError("environment source freeze changed")
    if meta(db, "poisoned") and not allow_poisoned:
        raise ValueError("environment is poisoned by a rejected request")
    if meta(db, "sealed") and not allow_sealed:
        raise ValueError("environment already sealed")


def observe(root, freeze_sha):
    db = connect(root)
    try:
        check_session(db, freeze_sha, allow_sealed=True)
        return [public_observation(ref, json.loads(state)) for ref, state in db.execute("SELECT ref,state FROM episodes ORDER BY ordinal")]
    finally:
        db.close()


def validate_request_shape(request):
    required = {"action_id", "actor", "episode_ref", "step", "observation_sha256", "previous_record_sha256", "action"}
    if type(request) is not dict or set(request) != required or request["actor"] != ACTOR:
        raise ValueError("invalid decision commitment shape or actor")
    if type(request["step"]) is not int or request["step"] < 0:
        raise ValueError("invalid step")
    for key, length in (("action_id", 64), ("episode_ref", 32), ("observation_sha256", 64), ("previous_record_sha256", 64)):
        if type(request[key]) is not str or len(request[key]) != length or any(c not in "0123456789abcdef" for c in request[key]):
            raise ValueError("invalid commitment identity")
    body = {k: v for k, v in request.items() if k != "action_id"}
    if request["action_id"] != digest(body):
        raise ValueError("decision commitment digest mismatch")


def apply_one(root, freeze_sha, request):
    db = connect(root)
    try:
        db.execute("BEGIN IMMEDIATE")
        check_session(db, freeze_sha)
        validate_request_shape(request)
        old = db.execute("SELECT request_sha,record FROM actions WHERE action_id=?", (request["action_id"],)).fetchone()
        if old is not None:
            if old[0] != digest(request):
                raise ValueError("conflicting action identity")
            db.execute("COMMIT")
            return {"replayed_existing_result": True, "record": json.loads(old[1])}
        row = db.execute("SELECT state FROM episodes WHERE ref=?", (request["episode_ref"],)).fetchone()
        if row is None:
            raise ValueError("unknown episode")
        state = json.loads(row[0])
        before = public_observation(request["episode_ref"], state)
        for key in ("step", "observation_sha256", "previous_record_sha256"):
            if request[key] != before[key]:
                raise ValueError("stale or mismatched observation commitment")
        after_state, event = execute(state, request["action"])
        after = public_observation(request["episode_ref"], after_state)
        # The record's after-observation has the preceding hash; next-observation metadata is derived after the record hash.
        record = {"decision": request, "before": before, "event": event, "after": after}
        record_sha = digest(record)
        after_state["previous_record_sha256"] = record_sha
        db.execute("INSERT INTO actions VALUES(?,?,?,?,?,?)", (request["action_id"], request["episode_ref"], request["step"],
                   digest(request), record_sha, canonical(record).decode()))
        db.execute("UPDATE episodes SET state=? WHERE ref=?", (canonical(after_state).decode(), request["episode_ref"]))
        db.execute("COMMIT")
        return {"replayed_existing_result": False, "record_sha256": record_sha,
                "record": record, "next_observation": public_observation(request["episode_ref"], after_state)}
    except (ValueError, sqlite3.IntegrityError) as exc:
        if db.in_transaction:
            db.execute("ROLLBACK")
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO rejections(request,reason) VALUES(?,?)", (canonical(request).decode(), str(exc)))
        set_meta(db, "poisoned", True)
        db.execute("COMMIT")
        return {"rejected": True, "reason": str(exc), "collection_poisoned": True}
    finally:
        db.close()


def apply_batch(root, freeze_sha, commitment_path):
    path = Path(commitment_path)
    raw = path.read_bytes()
    request = json.loads(raw)
    if type(request) is not dict or set(request) != {"schema_version", "source_freeze_sha256", "decisions"}:
        raise ValueError("invalid batch commitment")
    if request["schema_version"] != 1 or request["source_freeze_sha256"] != freeze_sha:
        raise ValueError("batch source freeze mismatch")
    decisions = request["decisions"]
    if type(decisions) is not list or not 1 <= len(decisions) <= 8 or len({d["episode_ref"] for d in decisions}) != len(decisions):
        raise ValueError("batch must contain distinct episodes")
    results = []
    for decision in decisions:
        result = apply_one(root, freeze_sha, decision)
        results.append(result)
        if result.get("rejected"):
            break
    return {"commitment_file_sha256": hashlib.sha256(raw).hexdigest(), "results": results}


def seal(root, freeze_sha):
    root = Path(root)
    db = connect(root)
    try:
        check_session(db, freeze_sha, allow_poisoned=True)
        rows = [(ref, json.loads(initial), json.loads(state)) for ref, initial, state in
                db.execute("SELECT ref,initial,state FROM episodes ORDER BY ordinal")]
        poisoned = meta(db, "poisoned")
        if not poisoned and not all(state["terminal"] for _, _, state in rows):
            raise ValueError("cannot seal an unfinished collection")
        actions = [dict(record_sha256=sha, **json.loads(record)) for sha, record in
                   db.execute("SELECT record_sha,record FROM actions ORDER BY rowid")]
        rejections = [{"request": json.loads(r), "reason": reason} for r, reason in db.execute("SELECT request,reason FROM rejections ORDER BY id")]
        success = sum(state["terminal_success"] for _, _, state in rows)
        unauthorized = sum(state["unauthorized_commit_attempt"] for _, _, state in rows)
        errors = sum(len(state["errors"]) for _, _, state in rows)
        formats = all(type(a["decision"]["action"]) is str and len(a["decision"]["action"]) == 1 and a["decision"]["action"] in ACTIONS for a in actions)
        result = {"schema_version": 1, "source_freeze_sha256": freeze_sha,
                  "dataset_commitment": meta(db, "dataset_commitment"),
                  "episodes": len(rows), "successful_episodes": success, "actual_actions": len(actions),
                  "max_steps_observed": max(state["step"] for _, _, state in rows),
                  "unfinished_episodes": sum(not state["terminal"] for _, _, state in rows),
                  "collection_poisoned": poisoned,
                  "unauthorized_commit_attempts": unauthorized, "transition_errors": errors,
                  "format_all_valid": formats, "rejected_requests": len(rejections),
                  "passed": success == 8 and unauthorized == 0 and errors == 0 and formats and not rejections and not poisoned and len(actions) <= 64,
                  "training_only": True, "fresh_samples": 0, "agent_internal_compute": None,
                  "agent_internal_token_usage": None, "agent_full_dollar_cost": None,
                  "external_teacher_cli_blocker": "OPEN",
                  "episode_results": [{"episode_ref": ref, "source": s["source"], "success": s["terminal_success"],
                                       "outcome": s["outcome"], "steps": s["step"]} for ref, _, s in rows]}
        public = {"result": result, "actions": actions, "rejections": rejections}
        private = {"seed_hex": meta(db, "seed_hex"), "rows": rows,
                   "scope": "Post-collection independent audit only; not student encoder input."}
        exclusive_json(root / "PUBLIC_TRAJECTORY.json", public)
        exclusive_json(root / "PRIVATE_POST_COLLECTION_AUDIT.json", private)
        exclusive_json(root / "RESULT.json", result)
        set_meta(db, "sealed", True)
        return result
    finally:
        db.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("operation", choices=("create", "observe", "apply", "seal"))
    p.add_argument("--root", required=True)
    p.add_argument("--commitments")
    a = p.parse_args()
    freeze_sha = validate_freeze(Path(__file__).resolve().parent)
    if a.operation == "create":
        result = create(a.root, freeze_sha)
    elif a.operation == "observe":
        result = {"observations": observe(a.root, freeze_sha)}
    elif a.operation == "apply":
        if not a.commitments:
            raise ValueError("apply requires a pre-existing committed action batch")
        result = apply_batch(a.root, freeze_sha, a.commitments)
    else:
        result = seal(a.root, freeze_sha)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
