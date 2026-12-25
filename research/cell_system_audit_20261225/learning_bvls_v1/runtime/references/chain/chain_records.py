"""Bounded normalized chain records. Actual owner/runtime provenance is checked by A2."""
from dataclasses import dataclass
import hashlib
import re
from exact_metrics import Q, ID, integer, measure, require, stable_digest

ARMS = ("frozen", "hia_local", "reverse_mode", "box_lsq", "two_sided",
        "last_row", "shuffled_credit")
SEEDS = tuple(range(20261223101, 20261223109))
HEX = re.compile(r"[0-9a-f]{64}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_.:/-]{1,192}\Z")

def sha(value, name):
    require(type(value) is str and HEX.fullmatch(value) is not None, name)
    return value

def token(value, name):
    require(type(value) is str and TOKEN.fullmatch(value) is not None, name)
    return value

def keys(row, expected, name):
    require(type(row) is dict and set(row) == set(expected), name)
    return row

@dataclass(frozen=True)
class Head:
    json_sha256: str
    semantic_sha256: str
    numeric49_sha256: str
    qk24_sha256: str
    fixed_profile_sha256: str

    def to_json(self):
        return dict(self.__dict__)

def checked_head(row, fixed_profile):
    keys(row, ("json_sha256", "semantic_sha256", "numeric49_sha256", "qk24_sha256",
               "fixed_profile_sha256"), "complete head identity")
    for name, value in row.items():
        sha(value, name)
    require(row["fixed_profile_sha256"] == fixed_profile, "fixed profile changed")
    return Head(**row)

def payload_identity(payload, semantic_sha256, numeric49_sha256, qk24_sha256, fixed_profile_sha256):
    """Bind complete original JSON bytes; the original decoder supplies other digests."""
    require(type(payload) is bytes and 0 < len(payload) <= 65536, "bounded original head bytes")
    return checked_head({
        "json_sha256": hashlib.sha256(payload).hexdigest(),
        "semantic_sha256": semantic_sha256,
        "numeric49_sha256": numeric49_sha256,
        "qk24_sha256": qk24_sha256,
        "fixed_profile_sha256": fixed_profile_sha256,
    }, fixed_profile_sha256)

@dataclass(frozen=True)
class FrozenSet:
    role: str
    ids: tuple
    subjects: tuple
    metric_set_sha256: str

def frozen_set(role, ids, subjects, metric_set_sha256):
    require(role in ("V1", "V2", "E"), "frozen role")
    require(type(ids) is list and type(subjects) is list, "frozen set list types")
    count, cap = (9, 64) if role == "E" else (3, 32)
    require(len(subjects) == count, "frozen subject count")
    for subject in subjects:
        integer(subject, 1, 30, "frozen subject")
    require(subjects == sorted(set(subjects)), "frozen sorted subjects")
    require(2 * count * 16 <= len(ids) <= 2 * count * cap, "frozen row count")
    for key in ids:
        require(type(key) is str and ID.fullmatch(key) is not None, "canonical window ID")
        require(key.startswith("test:" if role == "E" else "train:"), "role split")
        require(int(key.split(":")[1]) % 2 == 0, "original even index")
    require(len(ids) == len(set(ids)), "duplicate frozen ID")
    return FrozenSet(role, tuple(ids), tuple(subjects), sha(metric_set_sha256, "metric set"))

def claim(row, completion):
    token(row["invocation_id"], "original invocation")
    sha(row["raw_receipt_sha256"], "original raw receipt")
    token(row["scope_id"], "original scope")
    require(row["completion"] == completion, "unconfirmed or noncommitted operation")
    return (row["invocation_id"], row["raw_receipt_sha256"])

def owner_load(row, head):
    keys(row, ("invocation_id", "raw_receipt_sha256", "scope_id", "completion",
               "head_json_sha256", "current_sha256"), "owner load schema")
    identity = claim(row, "CONFIRMED_READ")
    sha(row["current_sha256"], "original CURRENT")
    require(row["head_json_sha256"] == head.json_sha256, "loaded original full payload differs")
    return identity

def batch(row, head):
    keys(row, ("invocation_id", "raw_receipt_sha256", "scope_id", "completion",
               "head_json_sha256", "current_before_sha256", "current_after_sha256",
               "predictions"), "forward batch schema")
    identity = claim(row, "CONFIRMED_COMMITTED")
    require(row["head_json_sha256"] == head.json_sha256, "forward used different full head bytes")
    sha(row["current_before_sha256"], "CURRENT before")
    sha(row["current_after_sha256"], "CURRENT after")
    require(row["current_before_sha256"] == row["current_after_sha256"],
            "postcommit stale CURRENT cannot produce scored evidence")
    predictions = row["predictions"]
    require(type(predictions) is list and 1 <= len(predictions) <= 64, "bounded actual batch")
    seen = set()
    for item in predictions:
        keys(item, ("id", "reader_score_q24", "committed_score_q24"), "original score projection")
        key = item["id"]
        require(type(key) is str and ID.fullmatch(key) is not None and key not in seen,
                "canonical unique original prediction")
        integer(item["reader_score_q24"], 0, Q, "actual Reader score")
        integer(item["committed_score_q24"], 0, Q, "actual committed score")
        require(item["reader_score_q24"] == item["committed_score_q24"],
                "Reader and committed axis0 differ")
        seen.add(key)
    return identity, predictions

def evaluation(row, head, expected):
    keys(row, ("labels", "batches"), "evaluation evidence schema")
    require(type(row["batches"]) is list and
            1 <= len(row["batches"]) <= (len(expected.ids) + 63) // 64,
            "fixed bounded evaluation chunk count")
    claims, predictions = [], []
    for entry in row["batches"]:
        identity, rows = batch(entry, head)
        claims.append(identity)
        predictions.extend(rows)
    require(tuple(item["id"] for item in predictions) == expected.ids,
            "original full frozen window order")
    metric = measure(expected.role, list(expected.ids), list(expected.subjects),
                     row["labels"], predictions)
    require(metric.evaluation_set_sha256 == expected.metric_set_sha256,
            "labels or frozen evaluation identity changed")
    return metric, claims

def next_use(row, head, permitted_ids):
    identity, predictions = batch(row, head)
    require(len(predictions) == 1 and predictions[0]["id"] in permitted_ids,
            "next-use requires one actual pre-E training/validation window")
    return identity

def fresh_claims(claims, seen_invocations, seen_receipts):
    invocations, receipts = [x[0] for x in claims], [x[1] for x in claims]
    require(len(invocations) == len(set(invocations)) and
            len(receipts) == len(set(receipts)), "duplicate operation within event")
    require(not set(invocations) & seen_invocations and not set(receipts) & seen_receipts,
            "original operation cannot be counted twice")
    return set(invocations), set(receipts)

def row_digest(row):
    return stable_digest(row)
