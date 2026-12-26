"""Recount the terminal grid independently and compare CPU timings within runs."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import json
from statistics import median
import sys
from .changes1115 import HERE, changes, git, need


def grid(s):
    need(type(s) is int and s>0 and s%2==0)
    votes = 0
    for x in range(-3*s,3*s+1):
        if abs(x)>=s:
            votes += s//2
        else:
            # Count integer p in [0,s] strictly above the call boundary.
            a = 7*s+5*x
            votes += s - (s*a+5*s*(s-abs(x)))//(2*a)
    n = (6*s+1)*(s+1)
    return [[n-(i+j)*votes,i*votes,j*votes] for i,j in ((0,0),(1,0),(0,1),(1,1))]


def terminal(exact, point):
    records = exact["groups"]
    summed = sum((Counter(x) for x in records.values()),Counter())
    need(all(x["integer_errors"]==x["hybrid_errors"]==0 for x in records.values()))
    need(summed["binary_errors"]==347)
    need(point["scale"]==8192 and point["by_mask"]==grid(point["scale"]))
    need(sum(map(sum,point["by_mask"]))==point["mask_decisions"]==4*point["probability_offset_pairs"])
    return dict(binary64=dict(summed),q13=point["by_mask"],q13_cases=point["mask_decisions"])


def offsets(registered,pmf):
    need(registered["passed"] and all(c["passed"] for c in registered["cases"]))
    need(len(registered["cases"])==registered["case_count"]==32)
    need([c["changed_words"] for c in registered["cases"][1:3]]==[147,147])
    need(not registered["quality_gain_claimed"] and pmf["passed"])
    need(pmf["world_PMFs_checked"]==192 and pmf["pooled_PMFs_checked"]==8)
    diffs = {}
    for name,cohort in pmf["cohorts"].items():
        arms = {a:{k:F(v) for k,v in row.items()} for a,row in cohort.items() if isinstance(row,dict)}
        need(len(arms)==4)
        ref = arms['e6']
        for arm in arms.values():
            need(arm['J']==arm['mean']-arm['cvar']/4-arm['calls']/100)
        diffs[name] = {a:{k:float(x-ref[k]) for k,x in arm.items()} for a,arm in arms.items() if a!='e6'}
    return diffs


def queries(raw):
    lines = [s.split(',') for s in raw.decode().splitlines()]
    need(lines[0][0]=="p")
    cost,items = Counter(),Counter()
    tickets = defaultdict(list)
    for row in lines:
        if row[0]!='q':
            continue
        need(len(row)==11)
        k = row[1]
        cpu = int(row[8])
        need(cpu>0)
        cost[k] += cpu
        items[k] += int(row[7])
        tickets[k].append(row[2:8])
    need(cost['w0']>0 and cost['w3']>0 and items["w0"]==items["w3"]>0)
    return cost['w3']/cost['w0'],tickets["w3"]==tickets["w0"],items['w0'],lines[0][1]

def native(summary, get):
    need(not any(summary[k] for k in ("production_activation","execution_authority","finality")))
    groups = defaultdict(list)
    for load,n in (("mixed",12),("uniform",4)):
        for i in range(1,n+1):
            ratio,same,tx,method = queries(get(load,i))
            if load=="mixed":
                need(tx==240)
                key = method
            else:
                need(tx in (96*64,256*64) and method=="legacy")
                key = str(tx//64)
            need((key=="256")==same)
            groups[key].append(ratio)
    data = {}
    reference = {**summary["mixed"],**summary["uniform_legacy"]}
    need(reference.keys()==groups.keys())
    for key,vals in groups.items():
        row = reference[key]
        pair = dict(cpu_ratio=[round(f(vals),6) for f in (min,median,max)],lower_cpu=sum(r<1 for r in vals))
        need(pair==row["paired"]["w3_over_w0"] and len(vals)==row["runs"])
        data[key] = dict(pair,runs=len(vals),logical_p95=[row["schedules"][a]["p95_logical_s"]
                                                       for a in ("w0","w3")])
    return data


def main(hepta,chain):
    refs = json.loads((HERE/"changes1612_refs.json").read_bytes())
    h,hd = changes(hepta,refs['hepta'],'17a1ddc1')
    c,cd = changes(chain,refs['chain'],'805eeec6')
    def single(data,key,end):
        row, = [v for (k,name),v in data.items() if k==key and name.endswith(end)]
        return row
    def get(k,end):
        return single(hd,k,end)
    prefix = "tests/experiments/confirmation_native_schedule/"
    def run(load,i):
        return git(chain,"show",refs["chain"]["05f13091"][1]+":"+prefix+f"observations/{load}/run-{i:02d}.csv")
    return dict(hepta=h,chain=c,
                terminal=terminal(get("4a7d0260","terminal_exact.json"),get("d6791088","terminal_compare.json")),
                offsets=offsets(get("26eb2d63","qualification_q1/RESULT.json"),
                                get("26eb2d63","terminal48_pmf_audit_q1.json")),
                confirmation=native(single(cd,"05f13091",prefix+"summary.json"),run))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),indent=2,sort_keys=True))
