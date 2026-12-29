"""Local optional file-prefix receipts. No provider, activation or authorization API."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from contextlib import closing, contextmanager

RULE = "hepta.lexical-hard-prefix-320.v1"
MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 4096


class Refused(ValueError):
    """No new side observation was accepted."""


def need(ok, reason):
    if not ok:
        raise Refused(reason)


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(obj):
    return sha(encode(obj))


def fields(value, *names):
    need(type(value) is dict and set(value) == set(names), "fields")


def tag(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "digest")


def integer(x, low, high):
    need(type(x) is int and low <= x <= high, "integer")


def validate(plan, pin):
    fields(plan, "rule", "batch", "principal", "generation", "model", "producer", "files")
    need(plan["rule"] == RULE and digest(plan) == pin, "plan")
    for key in ("batch", "principal", "model", "producer"):
        tag(plan[key])
    integer(plan["generation"], 1, 2**64 - 1)
    files = plan["files"]
    need(type(files) is dict and 1 <= len(files) <= MAX_ROWS, "files")
    total = 0
    for file_id, spec in files.items():
        tag(file_id)
        fields(spec, "content", "bytes", "spans")
        tag(spec["content"])
        integer(spec["bytes"], 1, MAX_BYTES)
        spans = spec["spans"]
        need(type(spans) is list and spans, "spans")
        total += len(spans)
        need(total <= MAX_ROWS, "capacity")
        last = 0
        for span in spans:
            need(type(span) is list and len(span) == 2, "span")
            start, end = span
            integer(start, last, spec["bytes"] - 1)
            integer(end, start + 1, spec["bytes"])
            last = end


def initial(pin, file_id):
    return digest(["hepta.file-prefix.start.v1", pin, file_id])


def native_binding(plan, request):
    # Existing NativeRunRecord.request only. No prompt, thread or terminal claims.
    fields(request, "request_id", "principal_id", "worker_generation", "model", "payload_digest")
    for key in ("request_id", "principal_id", "model"):
        value = request[key]
        need(type(value) is str and 0 < len(value.encode()) <= 256, "native identifier")
    tag(request["payload_digest"])
    integer(request["worker_generation"], 1, 2**64 - 1)
    need(sha(request["principal_id"].encode()) == plan["principal"], "principal")
    need(sha(request["model"].encode()) == plan["model"], "model")
    need(request["worker_generation"] == plan["generation"], "generation")
    return digest(["native-id", request["request_id"]]), digest(["native-request", request])


def create(path, plan, pin):
    """One new journal per immutable plan. Never initialize over an existing DB."""
    validate(plan, pin)
    path = Path(path)
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"):
        pass
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE plan (body BLOB NOT NULL)")
        db.execute("INSERT INTO plan VALUES (?)", (encode(plan),))
        db.execute(
            "CREATE TABLE logs (file TEXT, seq INTEGER, request TEXT UNIQUE NOT NULL, "
            "receipt BLOB NOT NULL, PRIMARY KEY (file, seq))"
        )
        db.commit()
    return {"plan": pin}


@contextmanager
def opened(path, pin, writing=False):
    mode = "rw" if writing else "ro"
    uri = Path(path).absolute().as_uri() + "?mode=" + mode
    with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
        if writing:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
        else:
            db.execute("BEGIN")
        (row,) = db.execute("SELECT body FROM plan").fetchall()
        plan = json.loads(row[0])
        validate(plan, pin)
        yield db, plan
        db.commit()


def advance(pin, file_id, spec, seq, prev, observation):
    """Step on raw lexical votes, never the smoothed predictions."""
    fields(observation, "request", "binding", "previous", "piece", "lexical")
    for key in ("request", "binding", "previous", "piece"):
        tag(observation[key])
    key = observation["lexical"]
    integer(key, 0, 2)
    prior = prev["head"] if prev else initial(pin, file_id)
    need(observation["previous"] == prior, "prefix")
    votes = prev["votes"][:] if prev else [0, 0, 0]
    votes[key] += 1
    top = max(votes)
    shadow = votes.index(top) if votes.count(top) == 1 else key
    record = {
        "plan": pin, "file": file_id, "source": spec["content"],
        "ordinal": seq, "span": spec["spans"][seq], "observation": observation,
        "votes": votes, "shadow": shadow, "authority": False,
    }
    record["head"] = digest(["hepta.file-prefix.receipt.v1", record])
    return record


def replay(db, pin, file_id, spec):
    history = []
    rows = db.execute(
        "SELECT seq, request, receipt FROM logs WHERE file=? ORDER BY seq", (file_id,)
    )
    for seq, request, raw in rows:
        need(seq == len(history) < len(spec["spans"]), "continuity")
        obs = json.loads(raw)["observation"]
        prior = history[-1] if history else None
        rec = advance(pin, file_id, spec, seq, prior, obs)
        need(request == obs["request"] and encode(rec) == raw, "receipt")
        history.append(rec)
    return history


def lookup(plan, file_id, ordinal):
    tag(file_id)
    need(file_id in plan["files"], "file")
    spec = plan["files"][file_id]
    integer(ordinal, 0, len(spec["spans"]) - 1)
    return spec


def observe(path, pin, *, file_id, ordinal, previous, source, request, lexical, producer):
    """Caller supplies authorized file bytes. Persistence contains digests only for text and IDs."""
    with opened(path, pin, writing=True) as (db, plan):
        spec = lookup(plan, file_id, ordinal)
        need(producer == plan["producer"], "producer")
        need(type(source) is bytes and len(source) == spec["bytes"], "size")
        need(sha(source) == spec["content"], "content")
        req, bound = native_binding(plan, request)
        history = replay(db, pin, file_id, spec)
        need(ordinal <= len(history), "gap")
        a, b = spec["spans"][ordinal]
        obs = {
            "request": req, "binding": bound, "previous": previous,
            "piece": sha(source[a:b]), "lexical": lexical,
        }
        prior = history[ordinal - 1] if ordinal else None
        rec = advance(pin, file_id, spec, ordinal, prior, obs)
        if ordinal < len(history):
            need(history[ordinal] == rec, "different replay")
            return history[ordinal]
        need(not db.execute("SELECT 1 FROM logs WHERE request=?", (req,)).fetchone(), "request reused")
        db.execute("INSERT INTO logs VALUES (?, ?, ?, ?)", (file_id, ordinal, req, encode(rec)))
    return rec


def read(path, pin, file_id, ordinal, expected):
    """Read back an exact historical receipt. This is not a statement of current authority."""
    tag(expected)
    with opened(path, pin) as (db, plan):
        history = replay(db, pin, file_id, lookup(plan, file_id, ordinal))
        need(ordinal < len(history), "missing")
        rec = history[ordinal]
        need(rec["head"] == expected, "expected head")
        return rec


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--observe-only", required=True, action="store_true")
    cli.add_argument("--journal", type=Path, required=True)
    cli.add_argument("--plan-sha256", required=True)
    cli.add_argument("operation", choices=["create", "observe", "read"])
    args = cli.parse_args()
    journal, pin = args.journal, args.plan_sha256
    tag(pin)
    raw = sys.stdin.buffer.read(2 * MAX_BYTES + 1)
    need(len(raw) <= 2 * MAX_BYTES, "input size")
    item = json.loads(raw)
    if args.operation == "create":
        result = create(journal, item, pin)
    elif args.operation == "read":
        fields(item, "file_id", "ordinal", "expected")
        result = read(journal, pin, **item)
    else:
        fields(item, "file_id", "ordinal", "previous", "source_b64", "request", "lexical", "producer")
        source = base64.b64decode(item.pop("source_b64"), validate=True)
        result = observe(journal, pin, source=source, **item)
    sys.stdout.buffer.write(encode(result) + b"\n")


if __name__ == "__main__":
    try:
        main()
    except Refused as error:
        sys.exit(str(error))
    except (ValueError, OSError, sqlite3.Error, TypeError, KeyError):
        sys.exit("unavailable or malformed input")
