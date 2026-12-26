"""Independent verifier. Conditional likelihood-ratio recursion and delivered path counts."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json

HERE=Path(__file__).parent
N,M,G,W=64,16,10**15,10**12
ALPHA=Q(1,20)


def check(ok):
    if not ok:
        raise ValueError("online pilot certificate mismatch")


def optimum(pos,neg,price):
    # Conditional on the path under the null. No binomial factors.
    @lru_cache(None)
    def value(t,k):
        ratio=(pos/neg)**k*((1-pos)/(1-neg))**(t-k)
        accept=(N-t)*(ratio-1)-price
        if t==M:
            return max(Q(0),accept)
        more=neg*value(t+1,k+1)+(1-neg)*value(t+1,k)-1
        return max(Q(0),accept,more)
    return value(0,0)


def paths(policy):
    check(0<=len(policy)-1<=M)
    trials=[]
    def walk(t,k):
        row=policy[t]
        check(len(row)==t+1 and set(row)<=set("ALT"))
        if row[k]=="T":
            check(t<len(policy)-1)
            walk(t+1,k)
            walk(t+1,k+1)
        else:
            used=(N-t)*int(row[k]=="A")
            trials.extend([(int(used>0),used,used+t)]*(1<<(M-t)))
    walk(0,0)
    check(len(trials)==1<<M)
    distribution=[[0,0,0,0] for _ in range(M+1)]
    for index,row in enumerate(trials):
        bucket=distribution[index.bit_count()]
        bucket[0]+=1
        for i,v in enumerate(row):
            bucket[i+1]+=v
        for b in range(M):
            if index&(1<<b):
                earlier=trials[index^(1<<b)]
                check(row[0]>=earlier[0] and row[1]>=earlier[1] and row[2]>=earlier[2])
    return distribution


def totals(distribution,p):
    result=[Q(0)]*4
    for i,row in enumerate(distribution):
        prob=p**i*(1-p)**(M-i)
        for j,v in enumerate(row):
            result[j]+=v*prob
    check(result[0]==1)
    return result[1:]


def run():
    record=json.loads((HERE/"selection.json").read_bytes())
    for name,digest in record["files"].items():
        check(sha256((HERE/name).read_bytes()).hexdigest()==digest)
    original=json.loads((HERE/"../student_teacher_decide/selection.json").read_bytes())
    signal=original["levels"]["5"]["tables"]["hidden"]
    check(record["rates"]==signal["rates"] and record["signal"]==signal["digest"])
    check(record["scale"]==W and record["probability_scale"]==G)
    check(record["epoch"]==N and record["limit"]==M and Q(record["alpha"])==ALPHA)
    rates=record["rates"]
    pos=Q(rates["hidden"][0],G)
    neg=Q(rates["independent"][1],G)
    check(rates["sizes"][1]<=neg*G)
    a=record["adaptive"]
    mix=Q(a["mixed_probability"])
    check(0<=mix<=1)
    trial_metrics=[]
    for k in ("selected","other"):
        dist=paths(a[k]["policy"])
        selected=totals(dist,pos)
        reference=totals(dist,neg)
        rate=reference[0]
        gain=selected[1]-reference[2]
        penalty=Q(a["penalty"] if k=="selected" else a["other_penalty"])
        check(penalty>=0 and gain-penalty*rate==optimum(pos,neg,penalty))
        for kind,band in rates.items():
            for p in band:
                values=totals(dist,Q(p,G))
                for metric,v in zip(("declare","active","sent","pilot"),
                                    (*values,values[2]-values[1]),strict=True):
                    lower,upper=a[k]["states"][kind][metric]
                    check(lower<=W*v<=upper)
        trial_metrics.append((rate,gain))
    (risk,score),(extra,reward)=trial_metrics
    check(risk<=ALPHA and (1-mix)*risk+mix*extra<=ALPHA)
    randomized=(1-mix)*score+mix*reward
    penalty=Q(a["penalty"])
    slack=lambda name:Q(M*(rates[name][1]-rates[name][0]),G)
    dual=optimum(pos,neg,penalty)
    upper=dual+penalty*(ALPHA+slack("independent"))+N*(slack("independent")+slack("hidden"))
    check(dual==Q(a["dual"]) and score<=randomized<=upper)
    check(a["lower"]<=W*score<a["lower"]+1)
    check(a["mixed_lower"]<=W*randomized<a["mixed_lower"]+1)
    check(a["upper"]-1<W*upper<=a["upper"])
    return dict(lower=a["lower"],mixed=a["mixed_lower"],upper=a["upper"],scale=W,
                histories=1<<M,controlled=True)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
