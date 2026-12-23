"""Independent CE reference from saved complete-policy leaf distributions."""
import gzip
import json
from fractions import Fraction as F
from ce_math import WORK, dec, exp, ln

SAVED_COUNTS = {"profiles": 28, "raw_policies": 2235, "feasible_policies": 2224,
                "records": 2506, "nodes": 215, "actions": 172, "outcomes": 187}

def load_saved(path):
    profiles, policies = [], {}
    lines = gzip.decompress(path.read_bytes()).decode("utf-8").splitlines()
    assert len(lines) == SAVED_COUNTS["records"]
    for expected_ordinal, line in enumerate(lines, 1):
        row = json.loads(line)
        assert row["ordinal"] == expected_ordinal
        payload = row["payload"]
        if row["kind"] == "profile":
            assert payload["name"] not in policies
            profiles.append(payload)
            policies[payload["name"]] = []
        elif row["kind"] == "raw_policy":
            policies[payload["profile"]].append(payload)
        else:
            assert row["kind"] in ("node_solution", "case_result")
    assert len(profiles) == SAVED_COUNTS["profiles"]
    assert sum(map(len, policies.values())) == SAVED_COUNTS["raw_policies"]
    assert sum(r["feasible"] for rows in policies.values() for r in rows) == 2224
    assert sum(len(p["nodes"]) for p in profiles) == 215
    assert sum(len(n["actions"]) for p in profiles for n in p["nodes"]) == 172
    assert sum(len(a["outcomes"]) for p in profiles for n in p["nodes"]
               for a in n["actions"]) == 187
    for rows in policies.values():
        assert [r["ordinal"] for r in rows] == list(range(len(rows)))
        for r in rows:
            if r["feasible"]:
                assert r["leaves"] and sum(F(v["probability"]) for v in r["leaves"]) == 1
                assert all(F(v["probability"]) > 0 for v in r["leaves"])
    return profiles, policies

def path_ce(leaves, gamma):
    """Only the saved full-path probabilities and complete discounted returns."""
    probabilities = [F(x["probability"]) for x in leaves]
    values = [F(x["value"]) for x in leaves]
    assert sum(probabilities) == 1
    if gamma == 0:
        return dec(sum(p*y for p, y in zip(probabilities, values))), None
    moment = sum(dec(p)*exp(-gamma*dec(y)) for p, y in zip(probabilities, values))
    return -ln(moment)/gamma, moment

def all_policy_reference(rows, gamma, label, emit):
    best = None
    for row in rows:
        record = {"profile": row["profile"], "gamma_label": label,
                  "ordinal": row["ordinal"], "feasible": row["feasible"]}
        if row["feasible"]:
            WORK["saved_policy_moments"] += 1
            value, moment = path_ce(row["leaves"], gamma)
            record.update(value=value, moment=moment, policy=row["policy"])
            if best is None or value > best:
                best = value
        else:
            record.update(value=None, failed_node=row["failed_node"], reason=row["reason"])
        emit(record)
    return best

def policy_key(policy):
    return tuple(sorted(tuple(x) for x in policy))

def witness_leaves(rows, policy):
    key = tuple(sorted(policy.items()))
    matches = [r for r in rows if r["feasible"] and policy_key(r["policy"]) == key]
    return None if not matches else matches[0]["leaves"]
