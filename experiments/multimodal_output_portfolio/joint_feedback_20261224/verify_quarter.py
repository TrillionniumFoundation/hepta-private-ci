"""Reconstruct the checked workloads. No private media or binaries are needed."""
from hashlib import sha256
import json
import random
import weighted
import portion
import quarter
from native_quarter import combine, digits, ELF
from quarter import Q, CAP, REFUSE
from verify_extension import check, read, sha
import verify_extension as ev


def digest(v):
    return sha256((json.dumps(v, separators=(",", ":"))+"\n").encode()).hexdigest()


def verify():
    for module, code in zip((weighted, portion, quarter), ("unsupported", "unknown", "proved")):
        label = module.__name__
        build = read(label+"-build")
        workload = module.workload()
        policy = dict(schema="hepta.hia.agent.cost-policy.v1",
                      expected_invocations=str(3*len(workload["cases"])),
                      external_costs_complete=False,
                      external_costs=dict(model_tokens=None, model_wall_ns=None, discovery_wall_ns=None))
        check(build["cost"] == digest(policy) and build["source"] == sha(label+".hia")
              and build["workload"] == digest(workload), "sources")
        check(build["core_admitted"] and not build["adopted"] and not build["external_assembler"]
              and not build["llvm"] and build["backend"] == "hia-direct"
              and build["objective"] == read("room-build")["objective"]
              and build["installation"] == read("room-build")["installation"], "installation")
        check([(u["claim"], u["status"]) for u in build["checks"]] ==
              [("core_admission", "proved"), ("encoding_check", "proved"),
               ("lowering_refinement", code)] and
              not any(u["global_safety_proved"] or u["execution_authority_granted"]
                      for u in build["checks"]), "limits")
    live = read("quarter-live")
    base = read("joint-votes-live")
    check(live["shared"] == ELF == build["shared"] and live["debit"] == base["elf"], "libraries")
    check(live["checks"] == dict(workload=114, individual=114+13**3+8192+3*8192*3, portfolios=8192,
                                  refused=34746, mismatches=0), "fuzz")
    for k, v in live["sources"].items():
        check(sha(k) == v, k)
    total = 0
    for stage, n in (("cal", 512), ("outer", 883)):
        rows = live["panels"][stage]
        parent = base["panels"][stage]["execution"]
        check(rows.keys() == parent.keys() and len(rows) == 13, "policies")
        hits = read("audience-"+stage+"-bank")["matched"][0]
        for key, r in rows.items():
            cap = parent[key]["capital"]
            calls = 48*((n-hits)*len(digits(cap[0]))+hits*len(digits(cap[-1])))
            check(r["paths"] == 3*n and r["numerators"] == r["debit"] == 48*n
                  and r["calls"] == calls and r["mismatches"] == 0 and r["max_num"] <= CAP
                  and 0 <= r["min_cash"] <= 15*Q, "one book")
            total += r["calls"]
    check(total == 14029200, "visits")
    rng = random.Random(1317)
    for d in range(1, 9):
        for _ in range(512):
            boundaries = [0]+sorted(rng.randrange(Q+1) for i in range(d-1))+[Q]
            w = [b-a for a, b in zip(boundaries, boundaries[1:])]
            u = [rng.randrange(Q+1) for i in range(d)]
            exact = sum(x*y for x, y in zip(w, u))
            check(combine(quarter.quarter, w, u) == (exact, exact//Q), "radix four")
    for args in (([True, Q-1], [1, 2]), ([Q], [-1]), ([Q], [Q+1]), ([Q], [True]),
                 ([Q], []), ([], []), ([Q-1], [1]), ([Q]+[0]*8, [0]*9)):
        try:
            combine(lambda *_: 0, *args)
        except ValueError:
            check(True, "refused")
        else:
            raise ValueError("invalid host inputs")
    check(quarter.quarter(CAP, CAP, 0) == CAP and quarter.quarter(CAP, 1, 1) == REFUSE, "boundary")
    print(ev.count)


if __name__ == "__main__":
    verify()
