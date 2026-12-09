"""Exact conditional query-complexity bound and replay on archived public returns."""
import argparse
from fractions import Fraction
from itertools import combinations, permutations
import json
import math
from pathlib import Path
import sys

from verify_software_credit import cost, difference, put, sha

def check_sources(run, repo):
    sys.path.insert(0, str(repo))
    from experiments.stateful_tool_loop_v2 import belief, common, planner
    manifest=json.loads((run/"PLAN.json").read_bytes())
    for module in (belief,common,planner):
        assert manifest["sources"][module.__name__]==sha(Path(module.__file__).read_bytes())
    observed=[]
    for world in range(8):
        folder=run/f"world{world}-ordinary"
        published=json.loads((folder/"PUBLIC-RESULT.json").read_bytes())
        pins=json.loads((run/"RESULT.json").read_bytes())["rows"]
        pin=next(x for x in pins if x["arm"]=="ordinary" and x["world"]==world)
        assert sha((folder/"PUBLIC-RESULT.json").read_bytes())==pin["public_result"]
        by_tag={v["tag"]:v["public"].encode() for v in published["receipts"]}
        goal_values=list(common.function_values(13).values())
        identified=common.function_values(11)
        assert len(set(identified.values()))==8
        order=[]
        for n in range(7):
            body=json.loads(by_tag["probe"+str(n)])
            result=body["observation"]["outcome"]["staged_value"]
            order.append(next(i for i,f in enumerate(common.FUNCTIONS) if identified[f]==result))
        order.extend(set(range(8))-set(order))
        assert len(order)==8
        rows=[]
        for n in range(1,8):
            prefixes=[by_tag["probe"+str(i)] for i in range(n)]
            memory=belief.checkpoint(prefixes)
            assert memory["derived"]["contexts"][0]["compatible_bijections"]==math.factorial(8-n)
            for i,goal in enumerate(goal_values):
                tag=f"task{i}step0"
                saved_intent=json.loads((folder/(tag+"-before.json")).read_bytes())["intent"]
                decision=planner.decide(memory,goal,[by_tag[tag]],[saved_intent])
                can=n==7 or i in order[:n]
                act=decision["next_action"]
                assert bool(act)==can
                if act:
                    assert act["operation"]=="stage"
                    token=act["arguments"]["token"]
                    assert token=="k"+str(order.index(i))
                rows.append({"n":n,"goal_index":i,"action":act,"status":decision["status"]})
        observed.append({"public_result_sha256":pin["public_result"],"decisions":rows})
    return observed

def exhaustive():
    table={}
    for d in range(1,9):
        # Exchangeability makes any fixed goal subset have this exact rank distribution.
        hist=[0]*8
        for ranks in combinations(range(1,9),d):
            hist[min(max(ranks),7)]+=1
        analytic=Fraction(9*d,d+1)-Fraction(d,8)
        empirical=Fraction(sum(i*c for i,c in enumerate(hist)),sum(hist))
        assert empirical==analytic
        table[str(d)]={"rank_subsets":sum(hist),"minimum_expected_probes":str(analytic),"counts_by_probe_count":hist}
    # Full permutation check also protects the exchangeability index convention.
    total=[0]*8
    count=0
    for p in permutations(range(8)):
        count+=1
        for d in range(1,9):
            positions=[p.index(i)+1 for i in range(d)]
            total[d-1]+=min(max(positions),7)
    assert count==40320
    assert all(Fraction(v,count)==Fraction(table[str(d)]["minimum_expected_probes"]) for d,v in enumerate(total,1))
    return table

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for arg in ("repo","run","out"):parser.add_argument(arg,type=Path)
    a=parser.parse_args();started=cost()
    data=check_sources(a.run,a.repo.resolve());table=exhaustive()
    out={"assumptions":"Uniform unknown bijection of eight known transforms; distinguishing input; certified correct token required for each distinct requested output; only nondestructive single-token probes may reduce mapping uncertainty before choice; no timing side channel or use of uncertified writes.",
         "proof":"Unseen assignments are exchangeable conditional on each adaptive history. Until a requested function has been observed or seven distinct tokens have been observed, at least two extensions assign that unseen requested function to different tokens. Any certified policy must continue. Probing unused tokens until this stopping condition achieves the bound. The stopping count is min(maximum requested rank,7).",
         "criterion":"Uniform expected bound under guaranteed correctness in this interface. Repeated probes and finite-error guesses are distinct decision problems.",
         "table":table,"actual_cold_source_decisions":data,"replayed_planner_decisions":sum(len(x["decisions"]) for x in data),
         "new_environment_calls":0,"new_model_calls":0,"all_permutations_exhausted":40320,"cost":difference(started)}
    print(put(a.out,out))
