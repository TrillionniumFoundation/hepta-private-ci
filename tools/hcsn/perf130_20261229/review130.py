"""Offline audit of a fresh three-host run of this independent REG130 variant."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from controller130 import ORDER, sequence
from history import DEADLINE_NS, check
from prepare130 import verify_installation
from reg72_review import review, transcript
from reg96_tickcheck import ORDER as STAGES


def read(path):
    return json.loads(path.read_bytes())


def count(value, floor=0):
    check(type(value) is int and value >= floor, "integer counter")
    return value


def hex32(h):
    check(re.fullmatch("[a-f0-9]{64}", h) and h != "0" * 64, "missing digest")


def inspect_transport(mode, template, logs, before, b, after):
    check(before < b < after, "B accounting")
    if mode == "R":
        check(template is None, "unexpected template")
        marker = []
        cost = 0
        elapsed = 0
    else:
        for item in ("nonce", "sha256", "frontier"):
            hex32(template[item])
        check(template["seals"] == 15 and len(template["lengths"]) == 2
              and all(count(n, 4096) <= 16 << 20 for n in template["lengths"]), "frame")
        x, y = count(template["cpu_before"]), count(template["cpu_after"])
        check(before <= x < y <= b, "preparation outside batch")
        elapsed = count(template["wall_ns"], 1)
        cost = y - x
        marker = ["REG130_RECEIVED " + template["nonce"] + " " + template["sha256"]]
    for body in logs:
        lines = body.decode().splitlines()
        check([x for x in lines if x.startswith("REG130_")] == marker, "per-lane transport")
        check(sum("1 passed; 0 failed" in x for x in lines) == 1, "libtest result")
        accounts = [x.split() for x in lines if x.startswith("ACCOUNT ")]
        check([row[1] for row in accounts] == STAGES, "accounting trajectory")
        if marker:
            a, z = [next(i for i, s in enumerate(lines) if s.startswith("ACCOUNT " + k + " "))
                    for k in ("preparing", "prepared")]
            check(a < lines.index(marker[0]) < z, "receiver timing")
        prior = [0] * 4
        for _, _, *values in accounts:
            current = list(map(int, values))
            check(len(current) == 4 and all(m <= n for m, n in zip(prior, current, strict=True)),
                  "accounting monotonicity")
            prior = current
    return cost, elapsed


def examine(controller, actor, scorer, pin, binary):
    ix = controller["ix"]
    mode = "RT"[controller["variant"]]
    lanes = {6: 2, 8: 16}[ix]
    check(controller["images"] is True and controller["pin"] == pin
          and controller["program"] == binary, "identity")
    records = {role: transcript(folder / "rows.jsonl")
               for role, folder in (("actor", actor), ("scorer", scorer))}
    replay = review(dict(records, relay=controller))
    check(replay["count"] == lanes and len(set(replay["refused"])) == 23, "delivery")
    for role, folder in (("actor", actor), ("scorer", scorer)):
        charge = read(folder / "charge.json")
        check(charge["arm"] == mode and charge["pin"] == pin, "installation or arm")
        s = controller["status"][role]
        for k, v in s["before"][1].items():
            count(s["after"][k], count(v))
        check(s["after"]["usage_usec"] > s["before"][1]["usage_usec"], "CPU")
    status = controller["status"]
    pre, post = status["actor"]["before"][1], status["actor"]["after"]
    charge = read(actor / "charge.json")
    b_mark, b_use = charge["before_B"]
    rows = records["actor"]
    check(rows[1][0] <= count(b_mark) <= rows[2][0] and rows[2][2][0] == "B", "B mark")
    tickets = [k for k, _ in rows[1][2][1]]
    check({p.stem for p in actor.glob("*.log")} == set(tickets), "worker logs")
    logs = [(actor / (key + ".log")).read_bytes() for key in tickets]
    for phase in ("B", "B2", "C", "end"):
        profile = read(actor / ("profile." + phase))
        check(profile["pids.events"] == "max 0"
              and int(profile["pids.peak"]) <= post["pids.peak"], "profile")
    cost, elapsed = inspect_transport(mode, charge["template"], logs, pre["usage_usec"],
                                      b_use["usage_usec"], post["usage_usec"])
    t = count(controller["elapsed_ns"], 1)
    b = count(controller["marks"][1][2], 1)
    total = count(controller["total_ns"], t + count(controller["startup_ns"]))
    check(elapsed <= b and (not elapsed or elapsed <= b_mark - rows[1][0]), "builder clock")
    scorer = status["scorer"]
    return dict(arm=mode, label=controller["label"], lanes=lanes, window_ns=t,
                within=t <= DEADLINE_NS, total_ns=total, to_B_ns=b, after_B_ns=t-b,
                actor_us=post["usage_usec"] - pre["usage_usec"],
                actor_pre_B_us=b_use["usage_usec"] - pre["usage_usec"],
                actor_post_B_us=post["usage_usec"] - b_use["usage_usec"],
                scorer_us=scorer["after"]["usage_usec"] - scorer["before"][1]["usage_usec"],
                template_builder_us=cost, template_builder_ns=elapsed,
                throttle_us=post["throttled_usec"] - pre["throttled_usec"],
                memory_peak=post["memory.peak"], task_peak=post["pids.peak"],
                scorer_mem_peak=scorer["after"]["memory.peak"],
                scorer_task_peak=scorer["after"]["pids.peak"],
                scorer_throttle_us=scorer["after"]["throttled_usec"] - scorer["before"][1]["throttled_usec"],
                log_hashes=[sha256(x).hexdigest() for x in logs],
                receipts=replay["verified"], refused=replay["refused"])


def summarize(rows):
    check([(r["lanes"], r["arm"]) for r in rows] ==
          [({6: 2, 8: 16}[ix], "RT"[v]) for ix, v in ORDER], "wrong order")
    formal = rows[2:]
    delta = []
    for i in range(0, 8, 2):
        r, t = sorted(formal[i:i+2], key=lambda row: row["arm"])
        delta.append({k:t[k] - r[k] for k in r if k.endswith(("_ns", "_us"))})
    worst = {arm:max(r["window_ns"] for r in formal if r["arm"] == arm) for arm in "RT"}
    return dict(pilots=rows[:2], formal=formal, T_minus_R=delta, worst_ns=worst,
                candidate_timing_gate=worst["T"] <= DEADLINE_NS,
                requires_independent_host_and_build_check=True, no_deployment_authority=True)


def audit(journal, actor, scorer, pin, package):
    record = verify_installation("controller", None, pin)
    groups, attempts, _ = sequence(journal, pin, package)
    check(len(groups) == 10 and actor.resolve() != scorer.resolve(), "series incomplete")
    rows, seen = [], set()
    for control in groups:
        label = control["label"]
        result = examine(control, actor / label, scorer / label, pin, record["program"])
        if result["arm"] == "T":
            n = read(actor / label / "charge.json")["template"]["nonce"]
            check(n not in seen, "cross-batch reuse")
            seen.add(n)
        rows.append(result)
    return dict(summarize(rows), pre_start_failures=attempts-10, pin=pin)


if __name__ == "__main__":
    j, a, s, pin, package = sys.argv[1:]
    print(json.dumps(audit(Path(j), Path(a), Path(s), pin, package), indent=2, sort_keys=True))
