"""Validate release summaries with no input panel and no CDF implementation."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from renewal_data import BASE,RUN,S,Q,K,KEYS,check,sha


def verify(data):
    check(data["parent_manifest"]==RUN and not data["original_panel_passed"])
    check((data["interval_scale"],data["weight_scale"],data["decimal_scale"])==(S,Q,K))
    check(data["original_failures"]==[["m0_8",0,48]])
    check(tuple(g["key"] for g in data["groups"])==KEYS)
    total = dict(matrix_rows=0,proof_cells=0,steps=0,horizons=0,original_failed=0,
                 failed_runs=0,shared_values=0)
    for c in data["shared"]:
        check(c["compatible_tail"][0]<=c["compatible_tail"][1] and c["identical_pairs"]==200)
        total["shared_values"] += c["identical_pairs"]
    for g in data["groups"]:
        m,L = g["nodes"],g["L"]
        check(m==9*L+5 and g["q48_bytes"]==8*m*(m+1))
        check(g["defect_entries"]==m*6*L)
        total["matrix_rows"] += m
        total["proof_cells"] += g["defect_entries"]
        check(g["original_passed"]==all(r["original_passed"] for r in g["runs"]))
        for run in g["runs"]:
            check(run["steps"]==6*L)
            total["steps"] += run["steps"]
            check(run["original_passed"]==all(p["original_inside"] for p in run["points"]))
            total["failed_runs"] += int(not run["original_passed"])
            check([p["step"] for p in run["points"]]==[L,3*L,6*L])
            for p in run["points"]:
                t = p["step"]
                cap = K//(50 if L==4 else 100)
                check(p["original_inside"]==(min(p["original_total"],p["original_parts"])<=cap))
                check(p["denominator_pow2"]==48*t+2)
                check(0<=p["event_numerator"]<=t*(1<<p["denominator_pow2"]))
                total["horizons"] += 1
                total["original_failed"] += int(not p["original_inside"])
                left,right = p["signed_hull"]
                a,b = p["analytic_minus_stored"]
                check(left<=a<=b<=right)
                prior_state = prior_proj = p["original_total"]
                for size in (1,2,4):
                    group = p["post_hoc"][str(size)]
                    rows = group["blocks"]
                    check([z[0] for z in rows]==list(range(size,t+1,size)))
                    check(sha(json.dumps(rows,separators=(",",":")).encode())==group["blocks_sha"])
                    for _,x,y,st,pr in rows:
                        check(x<=y and max(-x,y)==pr<=st)
                    n = len(rows)
                    check(0<=left-sum(z[1] for z in rows)<n)
                    check(0<=sum(z[2] for z in rows)-right<n)
                    check(group["state"]<=prior_state and group["projection"]<=prior_proj)
                    prior_state,prior_proj = group["state"],group["projection"]
                    check(max(-left,right,p["binary64_deviation"])<=prior_proj<=prior_state)
                    for j,u in [(3,prior_state),(4,prior_proj)]:
                        check(0<=sum(z[j] for z in rows)+p["binary64_arithmetic"]-u<=n)
    check(total["horizons"]==36 and total["failed_runs"]==total["original_failed"]==1)
    return total


if __name__=="__main__":
    print(json.dumps(verify(json.loads((BASE/"RECHECK.json").read_bytes())),sort_keys=True))
