"""Paired costs across all frozen source assignments. Diagnostics, never an invocation."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import encoded,task_root
from . import actions as a

h,p,HOME = a.h,a.p,a.HOME
FIELDS = ("brier","accuracy","top_cost4","top_tp","top_fp","cost1","tp1","fp1",
          "cost4","tp4","fp4","op_tp4","handoff_tp4","cost9","tp9","fp9")
BI,ACC,TOP,TT,TF,LOW,LT,LF,MAIN,TP,FP,OP,HO,HIGH,HT,HF = range(len(FIELDS))


def average(rows):
    return tuple(sum(a,F(0))/len(a) for a in zip(*rows,strict=True))


def collect(repo,domain,episodes):
    # Only after the complete forecast seal matches, split transfers from
    # other effects by inspecting the FIRST name on the observed assistant turn.
    eps,_,test = h.inventory(repo,domain)
    extra = {}
    for t,name in enumerate(h.TEACHERS):
        for ep in eps[name]:
            key = task_root(domain,ep["task_id"])
            if key not in test:
                continue
            history = ep["messages"]
            outcomes = []
            for previous,turn in zip(history,history[1:]):
                if previous["role"]=="tool" and turn["role"]=="assistant":
                    calls = turn.get("tool_calls") or ()
                    outcomes.append(bool(calls and calls[0]["name"]=="transfer_to_human_agents"))
            extra[t,(key,ep["trial"])] = outcomes
    owners = defaultdict(Counter)
    for owner,t,key,job in episodes:
        for event,handoff in zip(job.actions,extra[t,key],strict=True):
            h.check(not handoff or event.truth==2)
            owners[owner][event.bucket,3 if handoff else event.truth] += 1
    total = sum(owners.values(),Counter())
    weights = {k:sum(F(sample[k],sum(sample.values())) for sample in owners.values())/len(owners)
               for k in total}
    h.check(sum(weights.values())==1)
    return total,weights,len(owners)


def context(data,mass):
    micro = [Counter() for _ in range(30)]
    by_owner = [Counter() for _ in range(30)]
    for (x,y),n in data.items():
        micro[x][y] = n
        by_owner[x][y] = mass[x,y]
    return tuple(zip(micro,by_owner,strict=True))


def statistics(table,mode,version,observations):
    costs = [0]*len(FIELDS)
    for x,(counts,weights) in enumerate(observations):
        if not counts:
            continue
        probs,winner,flags = table[x][mode][version]
        n = sum(weights.values())
        mass = weights[2]+weights[3]
        active = counts[2]+counts[3]
        idle = counts[0]+counts[1]
        truth = (weights[0],weights[1],mass)
        costs[BI] += n*(1+sum(v*v for v in probs))-2*sum(v*z for v,z in zip(probs,truth,strict=True))
        costs[ACC] += truth[winner]
        costs[TOP] += (n-mass) if winner==2 else 4*mass
        if winner==2:
            costs[TT] += active
            costs[TF] += idle
        for alarm,weight,idx in zip(flags,p.RATES,(LOW,MAIN,HIGH),strict=True):
            costs[idx] += n-mass if alarm else weight*mass
            if alarm:
                costs[idx+1] += active
                costs[idx+2] += idle
        if flags[1]:
            costs[OP] += counts[2]
            costs[HO] += counts[3]
    h.check(costs[TP]==costs[OP]+costs[HO])
    return tuple(costs)


def interpreted(row,effects,transfers,n):
    positives = effects+transfers
    out = dict(zip(FIELDS,row,strict=True))
    def ratio(a,b):
        return F(a)/b if b else None
    out.update(recall4=ratio(row[TP],positives),recall_operations4=ratio(row[OP],effects),
        recall_transfers4=ratio(row[HO],transfers),false_per_1000=ratio(1000*row[FP],n),
        micro_cost4=ratio(4*(positives-row[TP])+row[FP],n),
        recall_top=ratio(row[TT],positives),micro_top_cost4=ratio(4*(positives-row[TT])+row[TF],n),
        extra_fp_per_top_gain=ratio(row[FP]-row[TF],row[TP]-row[TT]) if row[TP]>row[TT] else None)
    return out


def margin(path):
    # Change just one slot to a different teacher. Marginal improvement
    # averages over the three slots and the nine fixed complementary pairs.
    summary = {}
    for i,j in ((0,1),(0,2),(1,2)):
        changes = []
        for key in p.ARM:
            for slot in range(3):
                if int(key[slot])==i:
                    new = key[:slot]+str(j)+key[slot+1:]
                    changes.append(tuple(path[key][k]-path[new][k] for k in (BI,MAIN)))
        h.check(len(changes)==27)
        x,y = average(changes)
        summary[str(i)+str(j)] = dict(brier_improvement=x,cost4_improvement=y,
            strict_wins=sum(int(a>0 and b>0) for a,b in changes))
    return summary


def accepts(group):
    current = group["three"]
    return all(current[k]<group[arm][k] for k in (BI,MAIN)
               for arm in (*p.TEACHERS,"two",*p.BASELINES))


def versions(raw,balanced):
    x,y = raw["three"],balanced["three"]
    return y[BI]<=x[BI] and y[MAIN]<x[MAIN] and y[TP]>x[TP]


def evaluate(observed,policies):
    steps,mass,accounts = observed
    inputs = context(steps,mass)
    n = sum(steps.values())
    effects,transfers = (sum(row[j] for row,_ in inputs) for j in (2,3))
    positive_mass = sum(row[2]+row[3] for _,row in inputs)
    # Descriptive in-sample ceiling for any deterministic alarm on x, computed after scoring.
    overlap = sum(min(4*(q[2]+q[3]),q[0]+q[1]) for _,q in inputs)
    records = {}
    cohort = {}
    assignment_order = (*p.ARM,*p.BASELINES)
    for v,label in enumerate(p.VERSIONS):
        detailed,groups = {},{}
        for key,policy in policies.items():
            scores = {t:statistics(policy,t,v,inputs) for t in assignment_order}
            detailed[key] = scores
            groups[key] = {g:average([scores[t] for t in members]) for g,members in p.GROUPS.items()}
        pooled = {name:average([sample[name] for sample in groups.values()]) for name in p.GROUPS}
        mean_scores = {t:average([s[t] for s in detailed.values()]) for t in assignment_order}
        h.check(all(average([mean_scores[t] for t in members])==pooled[g]
                    for g,members in p.GROUPS.items()))
        cohort[label] = (groups,pooled)
        short = (BI,MAIN,TP,FP,TT,TF)
        compressed = {c:[[row[i] for i in short] for row in g.values()] for c,g in groups.items()}
        records[label] = dict(comparison={g:interpreted(x,effects,transfers,n) for g,x in pooled.items()},
            single_replacement=margin(mean_scores),
            exact_by_assignment=sha256(json.dumps(detailed,sort_keys=True,default=str).encode()).hexdigest(),
            cohorts=compressed,cohort_fields=[FIELDS[i] for i in short],group_names=list(p.GROUPS),
            assignment_order=list(assignment_order),assignment_fields=list(FIELDS),
            assignments=[mean_scores[t] for t in assignment_order],
            three_better=accepts(pooled),three_better_cohorts=sum(accepts(g) for g in groups.values()))
    (r,x),(b,y) = cohort.values()
    return dict(versions=records,owners=accounts,steps=n,operations=effects,transfers=transfers,
        matching_sets=len(policies),fee_if_always=1-positive_mass,fee_if_never=4*positive_mass,
        empirical_context_min_cost4=overlap,correction_better=versions(x,y),
        correction_better_cohorts=sum(versions(r[i],b[i]) for i in r))


def simplified(z):
    if type(z) is F:
        return round(float(z),10)
    if type(z) is dict:
        return {k:simplified(v) for k,v in z.items()}
    if type(z) in (tuple,list):
        return [simplified(v) for v in z]
    return z


def run(repo):
    source = (HOME/"actions.json").read_bytes()
    checks,episodes,tables,replay = a.run(repo)
    h.check(json.loads(encoded(checks))==json.loads(source))
    when = h.now()
    result = {d:evaluate(collect(repo,d,episodes[d]),tables[d]) for d in episodes}
    summary = {label:all(d["versions"][label]["three_better"] for d in result.values())
               for label in p.VERSIONS}
    output = dict(inputs=sha256(source).hexdigest(),domains=result,three_better=summary,
                  correction_better=all(d["correction_better"] for d in result.values()))
    return simplified(output),dict(replay=replay,score=h.elapsed(when))


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    result,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
