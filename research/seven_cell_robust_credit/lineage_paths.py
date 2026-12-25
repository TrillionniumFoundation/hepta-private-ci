"""Post-hoc ceilings with larger proposal neighborhoods; no new future evaluation."""
import json
from pathlib import Path
import sys

from lineage import evaluate, compare, read
from lineage_reach import enumerate_paths, policies
from coupled_int import exact
from replay import same


def check(scores,child,base):
    return all(x["passed"] for x in compare(scores,child,base))


def analyze(root,e,f):
    earlier,later=policies(e,"E"),policies(f,"F")
    data1,data2=(evaluate(k,root,exact,json.loads(p.read_bytes())) for k,p in (("E",e),("F",f)))
    reset=read("lineage_E_scores.json")["programs"]["reset"]["choice"]
    result={}
    for radius in range(1,5):
        paths=enumerate_paths(earlier,later,radius)
        feasible=[(i,j) for i,j,*bounds in paths if min(bounds)>=4]
        initial=[(i,j) for i,j in feasible if check(data1,i,0)]
        final=[(i,j) for i,j in feasible if check(data2,j,i)]
        reset_wins=[(i,j) for i,j in final if check(data2,j,reset)]
        # Check necessity independently over all paths.
        wins=[(i,j) for i,j,*_ in paths if check(data1,i,0) and check(data2,j,i)]
        same(wins,[p for p in initial if p in final],"discarded success")
        result[radius]=dict(paths=len(paths),not_excluded=len(feasible),
             E_pass_in_subset=len(initial),F_pass_in_subset=len(final),F_also_beats_reset=len(reset_wins),
             passes_both=len(wins),passes_both_and_reset=sum(p in reset_wins for p in wins))
    return result


if __name__=="__main__":
    print(json.dumps(analyze(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
