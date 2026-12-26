"""Independent proof from a binary four-position model. No simulator or policy imports."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

HERE=Path(__file__).parent


def check(x):
    if not x:
        raise ArithmeticError("orientation witness mismatch")


def atoms():
    # Condition on one fixed utterance naming the target side and one alias.
    # Each pair of target positions has 2 choices of the item that induced the request.
    pairs=list(map(set,combinations(range(4),2)))
    masses={}
    for theta in (0,1):
        outcomes=Counter()
        for group in pairs:
            for affirmative in pairs:
                visible=tuple((int(i in group),int(i in affirmative)) for i in range(3))
                same=group&affirmative if theta else group-affirmative
                for active in same:
                    outcomes[visible,tuple(sorted(same))]+=1
        check(sum(outcomes.values())==36)
        masses[theta]=outcomes
    return masses


def distribution(samples,depth):
    counts=defaultdict(lambda:[0,0])
    for t,table in samples.items():
        for (rows,target),k in table.items():
            counts[rows[:depth]][t]+=k
    return counts


def probabilities(samples,ref):
    by_level=[]
    for d,b in enumerate((1,8,48,144)):
        levels=distribution(samples,d)
        ratios=Counter({"1":216})
        first=first_direct=0
        for obs,(x,y) in levels.items():
            key=str(F(x,y)) if y else "infinity"
            ratios[key]+=x+y
            if x*y==0:
                first+=x+y
                if sum(v for v,w in obs)==2:
                    first_direct+=x+y
        row=ref["prefixes"][d]
        check(row["visible"]==34*b and row["ratios"]=={k:str(F(v,288)) for k,v in ratios.items()})
        check(F(row["certain"])==F(first,288) and F(row["direct"])==F(first_direct,288))
        check(F(row["direction_error"])==F(108+sum(min(v) for v in levels.values()),288))
        check(F(row["identical"])==F(ratios["1"],288))
        by_level.append(levels)
    for theta in (0,1):
        # The six noncommand categories have success 1,1,3/4,1/2,1/2,1/2.
        nonverb=F(17,32)
        hits=Counter()
        for (seen,target),n in samples[theta].items():
            match=tuple(i for i,(m,v) in enumerate(seen) if m)
            hits["quantity"]+=n*int(match==target)
            oriented=match[:1]
            if len(match)==2 and len({seen[i][1] for i in match})==1:
                oriented=match
            hits["none"]+=n*int(oriented==target)
            for assumed in (0,1):
                alt=tuple(i for i in match if seen[i][1]==assumed)
                chosen=alt if alt else match
                hits["map"+str(assumed)]+=n*int(chosen==target)
        hits["oracle"]=hits["map"+str(theta)]
        check(ref["success"][theta]=={k:str(nonverb+F(v,144)) for k,v in hits.items()})
    valid=defaultdict(Counter)
    for outcome in samples.values():
        for (obs,goal),n in outcome.items():
            if max(goal)<3:
                valid[obs][goal]+=n
    achieved=F(17,32)+F(sum(max(v.values()) for v in valid.values()),288)
    check(F(ref["prefixes"][3]["unknown_direction_opt"])==achieved)
    return by_level


def credit(levels):
    # Scale per trial by prior mass. Cost per new read is one. A successful trial terminates.
    v={}
    for d in range(3,-1,-1):
        for prefix,(a,b) in levels[d].items():
            cost=[]
            for t,w in enumerate((a,b,a+b)):
                # For t<2 a restart costs zero and a certificate refunds nine calls.
                # At t=2 a restart is charged by a continuation potential at the new posterior.
                if min(a,b)==0:
                    cost.append(-9*w if t<2 else 0)
                    continue
                abandon=0 if t<2 else w*(F(31,3) if a==b else 9)
                if d==3:
                    cost.append(abandon)
                    continue
                continue_value=w+sum(v[k][t] for k in levels[d+1] if k[:d]==prefix)
                cost.append(min(abandon,continue_value))
            v[prefix]=tuple(cost)
    check(v[()]==(-36,-36,672))
    return v[()]


def payments(ref):
    cases={
        "balanced":(F(1,9),F(4,9),F(2,9),F(2,9)),
        "direct":(F(1,18),F(5,18),F(1,9),F(5,9))}
    for method,(win,loss,late,failed) in cases.items():
        for side in "01":
            row=ref["screen"][method+side]
            check([F(row["by_call"][k]) for k in ("3_proof","3_unresolved","4_proof","4_unresolved")]
                  ==[win,loss,late,failed])
            usage=3+late+failed
            check(F(row["chance"])==win+late and F(row["calls"])==usage)
            check(F(row["until"])==usage/(win+late))
    for k,calls in (("all",48),("verbs",12),("early",F(31,3)),("direct",22)):
        row=ref["calibration"][k]
        cost=F(calls,50)
        check(F(row["expected_cost"])==cost)
        check(row["first_profitable_static"]==int(cost*24)+1)
        check(F(row["max_fixed_surcharge"])==F(1,2)-cost)
        wins=next((j for j in range(1,129) if (1-F(11,12)**j)>2*cost),None)
        check(wins==row["first_profitable_passive"])
        for n,gain in row["horizon_net_vs_passive"].items():
            check(F(gain)==(1-F(11,12)**int(n))/2-cost)


def historical(ref):
    def unseen(n):
        return F(11**n,12**n)
    center=F(21,32)
    for k,row in ref["histories"].items():
        p=unseen(int(k))
        delta=(1-p)/24
        check(F(row["zero_error_refusal"])==p and F(row["minimax_direction_error"])==p/2)
        check(F(row["passive_success"])==center+delta and F(row["net"])==center+delta-F(2,25))
        check(F(row["reversed_transfer"])==center-delta)
        check(F(row["direct_evidence_success"])==center+(1-F(23,24)**int(k))/24)
    for s,row in ref["drift_after_16"].items():
        r=1-2*F(s)
        for name,u in (("last_proof",r),("parity_corrected",abs(r))):
            v=F(0)
            for _ in range(16):
                v=u*(1+11*v)/12
            check(F(row[name])==v/24)
    for size,row in ref["sync"].items():
        k=int(size)
        check(row["bytes"]==2*k-2 and row["total"]==16*k and row["duplicated_gain"]==0)
        for key,label,m,n in (("gain_per_task","net_break_even_per_byte",16,16*k),
                ("fixed_gain_per_task","fixed_break_even_per_byte",16//k,16)):
            gain=(unseen(m)-unseen(n))/24
            check(F(row[key])==gain)
            check(row[label]==(str(gain*k/(2*k-2)) if k>1 else None))


def run():
    tick=process_time_ns(),perf_counter_ns()
    raw=(HERE/"results.json").read_bytes()
    ref=json.loads(raw)
    for path,h in ref["files"].items():
        check(sha256((HERE/path).read_bytes()).hexdigest()==h)
    levels=probabilities(atoms(),ref)
    root=credit(levels)
    payments(ref)
    historical(ref)
    out=dict(digest=sha256(raw).hexdigest(),command_weight=[36,36],scaled_after_listing=list(map(str,root)),
             shapes=[len(v) for v in levels],checked=["prices","drift","pool","history"])
    return out,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    report,runtime=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(runtime,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
