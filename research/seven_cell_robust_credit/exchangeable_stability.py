"""Expose the dependency of each aggregate improvement on particular cohorts and waves."""
from itertools import combinations
import json

from weekly_verify import read_json,require

ITEM = "H_both"
BASES = ["G_original","H_original","flat_original","S","slow"]


def sensitivity(rows,key):
    gain = [d[key]["loss"]-d[ITEM]["loss"] for d in rows]
    extra = [d[ITEM]["hits"]-d[key]["hits"] for d in rows]
    def take(ids):
        return [sum(gain)-sum(gain[j] for j in ids),sum(extra)-sum(extra[j] for j in ids)]
    def ok(pair):
        return pair[0]>0 and pair[1]>=0
    pair = take([])
    single = [take([j]) for j in range(30)]
    two = [take(ids) for ids in combinations(range(30),2)]
    waves = [take(range(j,j+10)) for j in (0,10,20)]
    def floor(seq,n):
        return sum(seq)-sum(sorted([v for v in seq if v>0],reverse=True)[:n])
    curve = [[floor(gain,k),floor(extra,k)] for k in range(31)]
    for k,cases in enumerate(([pair],single,two)):
        best = [min(column) for column in zip(*cases,strict=True)]
        require(curve[k]==[min(curve[k-1][i] if k else best[i],best[i]) for i in range(2)],"attained")
    return dict(total=pair,wins=sum(v>0 for v in gain),ties=gain.count(0),one_pass=sum(map(ok,single)),
                two_pass=sum(map(ok,two)),first_failure=next(i for i,p in enumerate(curve) if not ok(p)),
                one_worst=curve[1],two_worst=curve[2],excluding_period=waves,
                period_pass=sum(map(ok,waves)),full_periods=[[pair[0]-x,pair[1]-y] for x,y in waves])


def assess():
    items = read_json("exchangeable_trials.json")
    distribution = []
    rows = []
    for item in items["groups"]:
        d = item["results"]
        ref = read_json("coverage_results"+str(item["wave"])+".json")["groups"][item["group"]]
        change = {k:d[k]["loss"]-d["G_original"]["loss"] for k in d}
        distribution.append(sum(g<0 for g in change.values()))
        d.update(S=ref["S"],slow=ref["slow"])
        rows.append(d)
    return dict(compared={k:sensitivity(rows,k) for k in BASES},options_better_than_G=distribution)


if __name__=="__main__":
    print(json.dumps(assess(),sort_keys=True,indent=2))
