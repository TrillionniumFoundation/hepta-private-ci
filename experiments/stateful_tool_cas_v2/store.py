"""Durable tool profile with atomic (version, stage_revision) compare-and-swap."""

import hashlib
import json
import os
from pathlib import Path

from experiments.stateful_tool_dev1.store import FUNCTIONS, canonical, connect, digest, fields, integer, name


SCHEMA = "hepta.sqlite-tool-request.v2"
PROFILE = "hepta.sqlite-tools.stage-cas.v2"
I64_MAX = 2**63-1


class Rejected(Exception):
    """Resolved rejection without an object-state write; the exposure is retained."""


def config(db):
    values = dict(db.execute("SELECT key,value FROM metadata_v2"))
    if set(values) != {"config", "commitment"}:
        raise ValueError("exact v2 owner metadata required")
    hidden = json.loads(values["config"])
    if (hidden.get("schema") != "hepta.sqlite-tool-owner-config.v2" or hidden.get("profile") != PROFILE
            or digest(hidden) != values["commitment"]):
        raise ValueError("v2 profile or actual world configuration changed")
    return hidden, values["commitment"]


def world(db):
    columns = ("object_key", "value", "version", "stage_revision", "staged_value", "staged_base")
    return [dict(zip(columns, row, strict=True)) for row in db.execute(
        "SELECT object_key,value,version,stage_revision,staged_value,staged_base FROM objects_v2 ORDER BY object_key")]


def create_database(path, deployment_id, revision, mapping, salt, initial_objects):
    name(deployment_id)
    name(revision)
    if type(mapping) is not dict or len(mapping) != 8 or set(mapping.values()) != set(FUNCTIONS):
        raise ValueError("eight-token bijection required")
    for token in mapping:
        name(token)
    if type(salt) is not bytes or len(salt) != 32:
        raise ValueError("32-byte independent owner salt required")
    if type(initial_objects) is not dict or not 1 <= len(initial_objects) <= 128:
        raise ValueError("bounded initial objects required")
    for key, value in initial_objects.items():
        name(key)
        integer(value)
    hidden = dict(schema="hepta.sqlite-tool-owner-config.v2", profile=PROFILE, deployment_id=deployment_id,
        revision=revision, mapping=mapping, salt_hex=salt.hex(), initial_objects=initial_objects)
    descriptor = os.open(Path(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    with connect(path) as db:
        db.execute("PRAGMA journal_mode=DELETE")
        db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE metadata_v2(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE objects_v2(object_key TEXT PRIMARY KEY,value INTEGER NOT NULL,
                version INTEGER NOT NULL CHECK(typeof(version)='integer' AND version>=0),
                stage_revision INTEGER NOT NULL CHECK(typeof(stage_revision)='integer' AND stage_revision>=0),
                staged_value INTEGER,staged_base INTEGER,
                CHECK((staged_value IS NULL)=(staged_base IS NULL)));
            CREATE TABLE requests_v2(request_id TEXT PRIMARY KEY,raw_sha256 TEXT NOT NULL,
                receipt TEXT NOT NULL,quarantined INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE exposures_v2(sequence INTEGER PRIMARY KEY,request_id TEXT NOT NULL,
                raw_utf8 TEXT NOT NULL,raw_sha256 TEXT NOT NULL,response TEXT NOT NULL);
        """)
        db.executemany("INSERT INTO metadata_v2 VALUES(?,?)", (("config", canonical(hidden)), ("commitment", digest(hidden))))
        db.executemany("INSERT INTO objects_v2 VALUES(?,?,0,0,NULL,NULL)", initial_objects.items())
        db.execute("COMMIT")
    return public_info(path)


def public_info(path):
    with connect(path, "ro") as db:
        hidden, commitment = config(db)
    return dict(profile=PROFILE, deployment_id=hidden["deployment_id"], revision=hidden["revision"],
        environment_commitment=commitment, tokens=sorted(hidden["mapping"]))


def owner_snapshot(path):
    with connect(path, "ro") as db:
        _, commitment = config(db)
        values = world(db)
        counts = dict(requests=db.execute("SELECT count(*) FROM requests_v2").fetchone()[0],
            exposures=db.execute("SELECT count(*) FROM exposures_v2").fetchone()[0],
            quarantined=db.execute("SELECT count(*) FROM requests_v2 WHERE quarantined=1").fetchone()[0])
    return dict(profile=PROFILE, environment_commitment=commitment, world=values, world_sha256=digest(values), **counts)


def decode(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= 4096:
        raise ValueError("bounded complete original v2 request required")
    def pairs(items):
        if len({key for key, _ in items}) != len(items):
            raise ValueError("duplicate JSON object key")
        return dict(items)
    request = json.loads(raw.decode(), object_pairs_hook=pairs)
    fields(request, ("schema", "profile", "request_id", "deployment_id", "revision", "environment_commitment", "operation", "arguments"))
    if request["schema"] != SCHEMA or request["profile"] != PROFILE:
        raise ValueError("exact stage-CAS v2 schema and profile required")
    for key in ("request_id", "deployment_id", "revision"):
        name(request[key])
    commitment = request["environment_commitment"]
    if type(commitment) is not str or len(commitment) != 64 or any(c not in "0123456789abcdef" for c in commitment):
        raise ValueError("full world commitment required")
    operation, args = request["operation"], request["arguments"]
    wanted = {"read": ("object_key",), "probe": ("token", "input"),
        "stage": ("object_key", "token", "expected_version", "expected_stage_revision"),
        "commit": ("object_key", "expected_version", "expected_stage_revision"),
        "discard": ("object_key", "expected_version", "expected_stage_revision")}
    if type(operation) is not str or operation not in wanted:
        raise ValueError("registered stage-CAS operation required")
    fields(args, wanted[operation])
    for key in ("object_key", "token"):
        if key in args:
            name(args[key])
    for key in ("expected_version", "expected_stage_revision"):
        if key in args:
            integer(args[key], 0, I64_MAX)
    if "input" in args:
        integer(args["input"])
    return request


def object_row(db, key):
    row = db.execute("SELECT value,version,stage_revision,staged_value,staged_base FROM objects_v2 WHERE object_key=?", (key,)).fetchone()
    if row is None:
        raise Rejected("unknown_object")
    return dict(zip(("value", "version", "stage_revision", "staged_value", "staged_base"), row, strict=True))


def mutate(db, hidden, operation, args):
    key = args["object_key"]
    current = object_row(db, key)
    v, r = current["version"], current["stage_revision"]
    if v != args["expected_version"]:
        raise Rejected("stale_version")
    if r != args["expected_stage_revision"]:
        raise Rejected("stale_stage_revision")
    if r >= I64_MAX:
        raise Rejected("stage_revision_exhausted")
    if operation == "stage":
        function = hidden["mapping"].get(args["token"])
        if function is None:
            raise Rejected("unknown_token")
        x = current["value"]
        if abs(x) > 1000000:
            raise Rejected("input_outside_registered_domain")
        transformed = dict(increment=x+1, decrement=x-1, double=2*x, negate=-x,
            square=x*x, floor_half=x//2, mod_five=x % 5, add_seven=x+7)[function]
        cursor = db.execute("UPDATE objects_v2 SET staged_value=?,staged_base=version,stage_revision=stage_revision+1 "
            "WHERE object_key=? AND version=? AND stage_revision=?", (transformed, key, v, r))
    elif operation == "commit":
        if current["staged_value"] is None or current["staged_base"] != v:
            raise Rejected("no_current_staged_value")
        if v >= I64_MAX:
            raise Rejected("version_exhausted")
        cursor = db.execute("UPDATE objects_v2 SET value=staged_value,version=version+1,stage_revision=stage_revision+1,"
            "staged_value=NULL,staged_base=NULL WHERE object_key=? AND version=? AND stage_revision=?", (key, v, r))
    else:
        cursor = db.execute("UPDATE objects_v2 SET staged_value=NULL,staged_base=NULL,stage_revision=stage_revision+1 "
            "WHERE object_key=? AND version=? AND stage_revision=?", (key, v, r))
    if cursor.rowcount != 1:
        raise Rejected("stale_cas")
    value = object_row(db, key)
    return dict(status="ACCEPTED", version=value["version"], stage_revision=value["stage_revision"])


def operate(db, hidden, request):
    operation, args = request["operation"], request["arguments"]
    if operation == "probe":
        db.execute("SAVEPOINT probe")
        try:
            key = ":probe:"+request["request_id"]
            db.execute("INSERT INTO objects_v2 VALUES(?,?,0,0,NULL,NULL)", (key, args["input"]))
            mutate(db, hidden, "stage", dict(object_key=key, token=args["token"], expected_version=0, expected_stage_revision=0))
            return dict(status="OBSERVED", input=args["input"], staged_value=object_row(db, key)["staged_value"])
        finally:
            db.execute("ROLLBACK TO probe")
            db.execute("RELEASE probe")
    if operation == "read":
        return dict(status="OBSERVED", **object_row(db, args["object_key"]))
    return mutate(db, hidden, operation, args)


def apply_request(path, raw):
    request, raw_sha = decode(raw), hashlib.sha256(raw).hexdigest()
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        hidden, commitment = config(db)
        before = digest(world(db))
        scope_matches = all(request[k] == hidden[k] for k in ("profile", "deployment_id", "revision")) and request["environment_commitment"] == commitment
        prior = db.execute("SELECT raw_sha256,receipt,quarantined FROM requests_v2 WHERE request_id=?", (request["request_id"],)).fetchone() if scope_matches else None
        resolution, original = "new", None
        if not scope_matches:
            resolution, outcome = "scope_rejected", dict(status="REJECTED", reason="environment_identity_mismatch")
        elif prior and prior[2]:
            resolution, outcome = "quarantined", dict(status="REJECTED", reason="request_id_quarantined")
        elif prior and prior[0] != raw_sha:
            db.execute("UPDATE requests_v2 SET quarantined=1 WHERE request_id=?", (request["request_id"],))
            resolution, outcome = "conflicted", dict(status="REJECTED", reason="request_id_conflict")
        elif prior:
            resolution, original = "replayed", json.loads(prior[1])
            outcome = original["outcome"]
        else:
            try:
                outcome = operate(db, hidden, request)
            except Rejected as error:
                outcome = dict(status="REJECTED", reason=str(error))
        after = digest(world(db))
        receipt = original or dict(schema="hepta.sqlite-tool-receipt.v2", profile=PROFILE, request=request,
            raw_request_sha256=raw_sha, environment_commitment=commitment, outcome=outcome,
            before_world_sha256=before, after_world_sha256=after,
            origin="content-bound-external-unanchored", native_authority=False, adoption_status="NO_ADOPTION")
        if prior is None and scope_matches:
            db.execute("INSERT INTO requests_v2 VALUES(?,?,?,0)", (request["request_id"], raw_sha, canonical(receipt)))
        sequence = db.execute("SELECT coalesce(max(sequence),0)+1 FROM exposures_v2").fetchone()[0]
        response = dict(schema="hepta.sqlite-tool-response.v2", profile=PROFILE, exposure=sequence,
            resolution=resolution, receipt=receipt, current_world_sha256=after, object_state_changed_this_call=before != after,
            prior_receipt_sha256=digest(json.loads(prior[1])) if prior else None)
        db.execute("INSERT INTO exposures_v2 VALUES(?,?,?,?,?)", (sequence, request["request_id"], raw.decode(), raw_sha, canonical(response)))
        db.execute("COMMIT")
    return response


def lookup_original(path, raw):
    """Read the original durable operation, never a fresh world observation or redispatch."""
    request = decode(raw)
    with connect(path, "ro") as db:
        hidden, commitment = config(db)
        if any(request[k] != hidden[k] for k in ("profile", "deployment_id", "revision")) or request["environment_commitment"] != commitment:
            raise ValueError("original readback belongs to another world")
        row = db.execute("SELECT raw_sha256,receipt,quarantined FROM requests_v2 WHERE request_id=?", (request["request_id"],)).fetchone()
    if row is not None and row[0] != hashlib.sha256(raw).hexdigest():
        raise ValueError("original request identity conflicts")
    return dict(schema="hepta.sqlite-tool-original-readback.v2", status="RECORDED" if row else "ABSENT",
        resolution="historical_only", receipt=json.loads(row[1]) if row else None,
        quarantined=bool(row[2]) if row else None, native_authority=False, adoption_status="NO_ADOPTION")
