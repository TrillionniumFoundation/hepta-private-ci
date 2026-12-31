"""Fixed input/identity only. No graph builder, value solver or root routine."""
from fractions import Fraction
import hashlib
import json
import re

F = Fraction
OPERATOR = "ndu.q4.Gplus.duration-compute.gamma1.fixed-mu.v1"
INPUT_SHA = "b522cd16f34afe40d7bf65cc6869d7804ceb63bfd741386064c640c12ac1b084"
INPUT_BYTES = 8523
PHYSICAL_SHA = "2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb"
PHYSICAL_INPUT_SHA = "5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901"
P, TIME_PRICE, H, BETA, GAMMA = F(1, 2000), F(1, 1000), F(1, 4), F(1, 2), F(1)
ZERO, ZERO3 = F(0), (F(0), F(0), F(0))
POLICY = "registered_history_policy_c76f_Q4"
FILE_CAP = 32 << 20
TOTAL_CAP = 256 << 20
LOGICAL_CAP = 128
CASE_CAP = 4096


def need(ok, message):
    if ok is not True:
        raise ValueError(message)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, F, type(None)) and a == b


def pin(raw):
    need(type(raw) is bytes, "Full original bytes")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inputs(raw):
    need(pin(raw) == {"bytes": INPUT_BYTES, "sha256": INPUT_SHA}, "One fixed new-objective input")
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "Duplicate JSON key")
            out[key] = value
        return out
    def reject(_):
        raise ValueError("No JSON float/nonfinite")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                   parse_float=reject, parse_constant=reject)
    need(d["operator_id"] == OPERATOR and d["gamma"] == ["1", "1"]
         and d["time_unit_price"] == ["1", "1000"] and d["actual"] is None,
         "New profile is neither the old target nor a new actual")
    registry = d["theta_registry"]
    need(type(registry) is list and len(registry) == 13, "All thirteen fixed parameters")
    out = []
    for index, row in enumerate(registry):
        theta = []
        need(type(row["theta"]) is list and len(row["theta"]) == 3, "Three parameters")
        for item in row["theta"]:
            need(type(item) is dict and set(item) == {"q"}, "Exact tagged parameter")
            q = item["q"]
            need(type(q) is list and len(q) == 2 and all(type(s) is str for s in q)
                 and all(re.fullmatch(r"-?(0|[1-9][0-9]*)", s) for s in q), "Exact rational words")
            v = F(int(q[0]), int(q[1]))
            need([str(v.numerator), str(v.denominator)] == q and -1 <= v <= 1,
                 "Canonical parameter in the registered box")
            theta.append(v)
        out.append({"index": index, "id": row["id"], "theta": tuple(theta)})
    need(out[0] == {"index": 0, "id": "baseline", "theta": ZERO3}
         and len({x["id"] for x in out}) == 13, "Baseline and full unique registry")
    return tuple(out)
