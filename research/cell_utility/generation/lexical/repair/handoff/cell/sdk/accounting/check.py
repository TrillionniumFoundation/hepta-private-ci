"""Recompute paired costs from released totals only. Independent of the local SDK."""
from fractions import Fraction
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LANES = ("rule", "rule_restart", "P3_local", "P3_joint", "P3_withdraw",
         "R9_local", "R9_joint", "R9_withdraw", "unknown")
RECOVER = ("rule_restart", "P3_withdraw", "R9_withdraw")
PAIRS = (["rule_restart-rule", "R9_withdraw-P3_withdraw"] +
         [k+"_withdraw-"+ref for k in ("P3", "R9")
          for ref in (k+"_local", k+"_joint", "rule", "rule_restart")] +
         [k+"_joint-"+ref for k in ("P3", "R9") for ref in (k+"_local", "rule")])


def need(condition):
    if not condition:
        raise ValueError("inconsistent panel totals")


def natural(row):
    need(all(type(v) is int and v >= 0 for v in row.values()))


def costs(x, y):
    ds = x["passed"]-y["passed"]
    dc = x["requests"]-y["requests"]
    if ds:
        bound = str(Fraction(dc, ds))
        positive = "v > bound" if ds > 0 else "v < bound"
    else:
        bound = None
        positive = "all" if dc < 0 else ("never" if dc > 0 else "tie")
    return dict(success_delta=ds, request_delta=dc, bound=bound, positive=positive,
                model_delta=x["model_calls"]-y["model_calls"],
                approval_delta=x["approved"]-y["approved"])


def check_lane(name, row, n, wire):
    natural(row)
    natural(wire)
    resume = name in RECOVER
    unknown = name == "unknown"
    attempts = n*(1+int(resume))
    ended = n*int(resume or unknown)
    need(row["tasks"] == n and row["attempts"] == attempts and row["questions"] == 6*attempts)
    need(row["confirmed"] == row["issued"]-row["missing"] and row["missing"] == n*int(unknown))
    need(row["issued"] <= 10*n and row["outer"] <= min(n, row["issued"]))
    need(row["requests"] == row["questions"]+row["issued"]+row["checks"]
         == row["first_requests"]+row["recovery_requests"]
         == row["passed_requests"]+row["incomplete_requests"])
    need(row["denied"] == ended and row["approved"] == row["entered"]
         == attempts+row["issued"]+row["checks"])
    need(row["model_calls"]-attempts == row["interruptions"] == row["approved"]+ended)
    need(row["checks"] == row["passed"]+row["failed_audit"])
    need(row["checks"]+row["no_consensus"]+row["missing"]+row["conflict"] == n)
    failures = [row[k] for k in ("assertion_failure", "wrong_order", "drift")]
    need(max(failures) <= row["failed_audit"] <= sum(failures))
    if resume:
        need(row["partial"] == n-row["checks"] and row["first_requests"] == 7*n
             and row["recovery_requests"] >= 6*n and row["confirmed"] >= n)
    else:
        need(row["partial"] == row["conflict"] == row["recovery_requests"] == 0)
    if unknown:
        need(row["confirmed"] == row["checks"] == row["passed"] == 0 and row["requests"] == 7*n)
    failed = n-row["passed"]
    base = 6+7*int(resume)
    need((base+1)*row["passed"] <= row["passed_requests"] <= (base+11)*row["passed"])
    need(base*failed <= row["incomplete_requests"] <= (base+11)*failed)
    native = not name.startswith("rule")
    # Each native load sends one command and three 21-byte buffers.
    need(wire["processes"] == n*int(native))
    need(wire["sent"] == int(native)*(64*n+5*attempts+ended))
    need(wire["received"] == int(native)*(n+4*attempts+ended))
    need(wire["total"] == wire["sent"]+wire["received"])
    return dict(per_success=str(Fraction(row["requests"], row["passed"])) if row["passed"] else None,
                per_task=str(Fraction(row["requests"], n)), passed=row["passed"])


def one(key, p, old, sdk):
    n, blocks = {"large": (160, 10), "small": (82, 2)}[key]
    total, seen, wire = p["summary"], p["observed"], p["accounting"]
    need(total["slots"] == n and set(total["pairs"]) == set(PAIRS))
    lanes = total["lanes"]
    need(set(lanes) == set(p["native"]) == set(LANES))
    per_lane = {name: check_lane(name, row, n, p["native"][name]) for name, row in lanes.items()}
    deltas = {}
    for keypair, counts in total["pairs"].items():
        a, b = (lanes[name] for name in keypair.split("-"))
        uv, u, v, zero = [counts[k] for k in ("both", "candidate_only", "reference_only", "neither")]
        delta = counts["both_request_delta"]
        need(min(u, v, uv, zero) >= 0 and uv+u+v+zero == n)
        need(uv+u == a["passed"] and uv+v == b["passed"])
        need(abs(delta) <= 16*uv)
        if not u and not v:
            need(delta == a["passed_requests"]-b["passed_requests"])
        deltas[keypair] = costs(a, b)
    need(seen == dict(audit_copies=8*n, service_copies=9*n, unconfirmed_effects=n//2,
                      unconfirmed_ineffective=n//2, audit_passed=sum(x["passed"] for x in lanes.values())))
    payload = 6*12*n
    size = len(json.dumps(total, sort_keys=True, separators=(",", ":")).encode("ascii"))
    need(wire == dict(processes=7*blocks+2, before_commit=blocks, lost_reply=blocks,
                      pending=2*blocks, previous=2*blocks, admitted=blocks, payload=3*payload,
                      sent=3*(7*blocks+2)+3*payload, received=5*blocks+1+size))
    for name in ("rule", "P3_joint", "R9_joint"):
        x = lanes[name]
        for k, expected in old["baseline"][key].items():
            field = dict(calls="requests", runs="tasks", writes="issued", completed="passed").get(k, k)
            need(x[field] == expected == sdk["groups"][key][k])
    if key == "large":
        for schedule in ("P3", "R9"):
            x = lanes[schedule+"_withdraw"]
            previous = old["groups"][schedule+"_after_one"]["both"]
            for k in ("passed", "partial", "assertion_failure", "drift", "no_consensus"):
                need(x[k] == previous[dict(assertion_failure="assertion_failures",
                                           no_consensus="refused").get(k, k)])
            for k in ("questions", "issued", "checks", "requests", "interruptions",
                      "approved", "entered", "denied", "model_calls"):
                alias = dict(requests="calls", issued="writes").get(k, k)
                need(x[k] == previous["old_"+alias]+previous["fresh_"+alias])
    aggregate = {k: sum(x[k] for x in lanes.values()) for k in
                 ("tasks", "attempts", "questions", "issued", "confirmed", "checks", "requests",
                  "interruptions", "denied", "approved", "entered", "model_calls")}
    aggregate.update(slots=n, native_bytes=sum(v["total"] for v in p["native"].values()),
                     native_processes=sum(v["processes"] for v in p["native"].values()),
                     worker_bytes=wire["sent"]+wire["received"], receipt_once_bytes=payload,
                     # One strict audit copy for each non-missing branch, excluded from service costs.
                     audit_side_requests=8*old["baseline"][key]["calls"],
                     audit_terminal_predicates=8*n+sum(v["checks"] for v in lanes.values()))
    return dict(experiment=aggregate, cost=per_lane, differences=deltas)


def verify(report):
    def load(path):
        return json.loads(path.read_text())
    old = load(HERE.parent/"resume"/"results.json")
    sdk = load(HERE.parent/"results.json")
    train = load(HERE.parent.parent/"reserve"/"lock.json")
    need(report["overlap"] == old["overlap"] == sdk["overlap"])
    need(set(report["panels"]) == {"large", "small"})
    training = {schedule: {k: train["runs"][schedule][k]["mean"] for k in
                           ("requests", "teacher_requests", "teacher", "student", "bytes")}
                for schedule in ("P3", "R9")}
    return dict(training_mean32=training,
                panels={key: one(key, p, old, sdk) for key, p in report["panels"].items()})


if __name__ == "__main__":
    result = verify(json.loads(Path(sys.argv[1]).read_text()))
    print(json.dumps(result, indent=2, allow_nan=False, sort_keys=True))
