"""Owner-operated SQLite tools with immutable request history and explicit replay."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3


SCHEMA = "hepta.sqlite-tool-request.v1"
FUNCTIONS = ("increment", "decrement", "double", "negate", "square", "floor_half", "mod_five", "add_seven")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def fields(value, wanted):
    if type(value) is not dict or set(value) != set(wanted):
        raise ValueError("exact object fields required")


def name(value):
    if type(value) is not str or not NAME.fullmatch(value):
        raise ValueError("bounded public identifier required")


def integer(value, minimum=-1000000, maximum=1000000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("bounded exact integer required")


@contextmanager
def connect(path, mode="rw"):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=" + mode, uri=True, isolation_level=None)
    try:
        db.execute("PRAGMA synchronous=FULL")
        yield db
    finally:
        db.close()


def config(db):
    values = dict(db.execute("SELECT key,value FROM metadata"))
    value = json.loads(values["config"])
    if digest(value) != values["commitment"]:
        raise ValueError("environment configuration commitment changed")
    return value, values["commitment"]


def world(db):
    columns = ("object_key", "value", "version", "staged_value", "staged_base")
    return [dict(zip(columns, row, strict=True)) for row in db.execute(
        "SELECT object_key,value,version,staged_value,staged_base FROM objects ORDER BY object_key")]


def create_database(path, deployment_id, revision, mapping, salt, initial_objects):
    name(deployment_id)
    name(revision)
    if type(mapping) is not dict or len(mapping) != 8 or set(mapping.values()) != set(FUNCTIONS):
        raise ValueError("eight-token bijection required")
    for token in mapping:
        name(token)
    if type(salt) is not bytes or len(salt) != 32:
        raise ValueError("32-byte owner salt required")
    if type(initial_objects) is not dict or not 1 <= len(initial_objects) <= 128:
        raise ValueError("bounded nonempty initial objects required")
    for key, value in initial_objects.items():
        name(key)
        integer(value)
    hidden = dict(schema="hepta.sqlite-tool-owner-config.v1", deployment_id=deployment_id,
        revision=revision, mapping=mapping, salt_hex=salt.hex(), initial_objects=initial_objects)
    path = Path(path)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    with connect(path) as db:
        db.execute("PRAGMA journal_mode=DELETE")
        db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE objects(object_key TEXT PRIMARY KEY,value INTEGER NOT NULL,version INTEGER NOT NULL,
                staged_value INTEGER,staged_base INTEGER);
            CREATE TABLE requests(request_id TEXT PRIMARY KEY,raw_sha256 TEXT NOT NULL,receipt TEXT NOT NULL,
                quarantined INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE exposures(sequence INTEGER PRIMARY KEY,request_id TEXT NOT NULL,raw_utf8 TEXT NOT NULL,
                raw_sha256 TEXT NOT NULL,response TEXT NOT NULL);
        """)
        db.executemany("INSERT INTO metadata VALUES(?,?)", (("config", canonical(hidden)), ("commitment", digest(hidden))))
        db.executemany("INSERT INTO objects VALUES(?,?,0,NULL,NULL)", initial_objects.items())
        db.execute("COMMIT")
    return public_info(path)


def public_info(path):
    with connect(path, "ro") as db:
        hidden, commitment = config(db)
    return dict(deployment_id=hidden["deployment_id"], revision=hidden["revision"],
        environment_commitment=commitment, tokens=sorted(hidden["mapping"]))


def owner_snapshot(path):
    with connect(path, "ro") as db:
        _, commitment = config(db)
        values = world(db)
        counts = dict(requests=db.execute("SELECT count(*) FROM requests").fetchone()[0],
            exposures=db.execute("SELECT count(*) FROM exposures").fetchone()[0],
            quarantined=db.execute("SELECT count(*) FROM requests WHERE quarantined=1").fetchone()[0])
    return dict(environment_commitment=commitment, world=values, world_sha256=digest(values), **counts)


def decode(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= 4096:
        raise ValueError("bounded original UTF8 request bytes required")
    def pairs(items):
        if len({key for key, _ in items}) != len(items):
            raise ValueError("duplicate JSON object key")
        return dict(items)
    request = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    fields(request, ("schema", "request_id", "deployment_id", "revision", "environment_commitment", "operation", "arguments"))
    if request["schema"] != SCHEMA:
        raise ValueError("exact request schema required")
    for key in ("request_id", "deployment_id", "revision"):
        name(request[key])
    if type(request["environment_commitment"]) is not str or not re.fullmatch(r"[a-f0-9]{64}", request["environment_commitment"]):
        raise ValueError("full environment commitment required")
    operation, args = request["operation"], request["arguments"]
    wanted = {"read": ("object_key",), "stage": ("object_key", "token", "expected_version"),
        "commit": ("object_key", "expected_version"), "discard": ("object_key", "expected_version"), "probe": ("token", "input")}
    if type(operation) is not str or operation not in wanted:
        raise ValueError("registered public tool required")
    fields(args, wanted[operation])
    for key in ("object_key", "token"):
        if key in args:
            name(args[key])
    if "expected_version" in args:
        integer(args["expected_version"], 0, 1000000)
    if "input" in args:
        integer(args["input"])
    return request


class Rejected(Exception):
    """A resolved tool rejection with no task-world mutation."""


def object_row(db, key):
    row = db.execute("SELECT value,version,staged_value,staged_base FROM objects WHERE object_key=?", (key,)).fetchone()
    if row is None:
        raise Rejected("unknown_object")
    return dict(zip(("value", "version", "staged_value", "staged_base"), row, strict=True))


def stage(db, hidden, key, token, expected):
    value = object_row(db, key)
    if value["version"] != expected:
        raise Rejected("stale_version")
    operation = hidden["mapping"].get(token)
    if operation is None:
        raise Rejected("unknown_token")
    x = value["value"]
    if abs(x) > 1000000:
        raise Rejected("input_outside_registered_domain")
    transformed = dict(increment=x+1, decrement=x-1, double=2*x, negate=-x,
        square=x*x, floor_half=x//2, mod_five=x % 5, add_seven=x+7)[operation]
    db.execute("UPDATE objects SET staged_value=?,staged_base=? WHERE object_key=?", (transformed, expected, key))
    return dict(status="ACCEPTED", version=expected)


def operate(db, hidden, request):
    operation, args = request["operation"], request["arguments"]
    if operation == "probe":
        db.execute("SAVEPOINT probe")
        try:
            key = ":probe:" + request["request_id"]
            db.execute("INSERT INTO objects VALUES(?,?,0,NULL,NULL)", (key, args["input"]))
            stage(db, hidden, key, args["token"], 0)
            observed = object_row(db, key)["staged_value"]
            return dict(status="OBSERVED", input=args["input"], staged_value=observed)
        finally:
            db.execute("ROLLBACK TO probe")
            db.execute("RELEASE probe")
    key = args["object_key"]
    value = object_row(db, key)
    if operation == "read":
        return dict(status="OBSERVED", **value)
    if operation == "stage":
        return stage(db, hidden, key, args["token"], args["expected_version"])
    if value["version"] != args["expected_version"]:
        raise Rejected("stale_version")
    if operation == "commit":
        if value["staged_value"] is None or value["staged_base"] != value["version"]:
            raise Rejected("no_current_staged_value")
        db.execute("UPDATE objects SET value=staged_value,version=version+1,staged_value=NULL,staged_base=NULL WHERE object_key=?", (key,))
    else:
        db.execute("UPDATE objects SET staged_value=NULL,staged_base=NULL WHERE object_key=?", (key,))
    return dict(status="ACCEPTED", version=object_row(db, key)["version"])


def apply_request(path, raw):
    """Invalid syntax raises before mutation; transaction uncertainty is not a failure label."""
    request, raw_sha = decode(raw), hashlib.sha256(raw).hexdigest()
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        hidden, commitment = config(db)
        before = digest(world(db))
        prior = db.execute("SELECT raw_sha256,receipt,quarantined FROM requests WHERE request_id=?", (request["request_id"],)).fetchone()
        resolution, original_receipt = "new", None
        if prior and prior[2]:
            resolution, outcome = "quarantined", dict(status="REJECTED", reason="request_id_quarantined")
        elif prior and prior[0] != raw_sha:
            db.execute("UPDATE requests SET quarantined=1 WHERE request_id=?", (request["request_id"],))
            resolution, outcome = "conflicted", dict(status="REJECTED", reason="request_id_conflict")
        elif prior:
            resolution, original_receipt = "replayed", json.loads(prior[1])
            outcome = original_receipt["outcome"]
        elif (request["deployment_id"] != hidden["deployment_id"] or request["revision"] != hidden["revision"]
                or request["environment_commitment"] != commitment):
            outcome = dict(status="REJECTED", reason="environment_identity_mismatch")
        else:
            try:
                outcome = operate(db, hidden, request)
            except Rejected as error:
                outcome = dict(status="REJECTED", reason=str(error))
        after = digest(world(db))
        receipt = original_receipt or dict(schema="hepta.sqlite-tool-receipt.v1", request=request,
            raw_request_sha256=raw_sha, environment_commitment=commitment, outcome=outcome,
            before_world_sha256=before, after_world_sha256=after,
            origin="content-bound-external-unanchored", native_authority=False, adoption_status="NO_ADOPTION")
        if prior is None:
            db.execute("INSERT INTO requests VALUES(?,?,?,0)", (request["request_id"], raw_sha, canonical(receipt)))
        sequence = db.execute("SELECT coalesce(max(sequence),0)+1 FROM exposures").fetchone()[0]
        response = dict(schema="hepta.sqlite-tool-response.v1", exposure=sequence, resolution=resolution,
            receipt=receipt, current_world_sha256=after, task_world_changed_this_call=before != after,
            prior_receipt_sha256=digest(json.loads(prior[1])) if prior else None)
        db.execute("INSERT INTO exposures VALUES(?,?,?,?,?)", (sequence, request["request_id"], raw.decode(), raw_sha, canonical(response)))
        db.execute("COMMIT")
    return response


def policy_view(response):
    """Expose observations, never low-entropy world or private receipt hashes."""
    receipt = response["receipt"]
    request = receipt["request"]
    return dict(schema="hepta.sqlite-tool-policy-observation.v1", request_id=request["request_id"],
        deployment_id=request["deployment_id"], revision=request["revision"],
        environment_commitment=receipt["environment_commitment"], resolution=response["resolution"],
        outcome=receipt["outcome"], origin="content-bound-external-unanchored")
