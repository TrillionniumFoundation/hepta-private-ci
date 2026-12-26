"""Validate projected laws and routing prices without the training, generation or LP programs."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

import numpy as np

from . import independent as audit

HERE=Path(__file__).parent
check=audit.check
KEYS=["".join(vals) for vals in product("012",repeat=3)]


def gate(obs):
    def best(cell):
        return min(range(8),key=lambda k:(-int(cell[k+1]),k!=0,-k.bit_count(),k))
    return [best(row) for row in obs],best(obs.sum(axis=0))


def check_controls(table,old,grammar):
    sums=[0]*4
    sparse=json.loads((HERE.parent/"student_teacher_headminimum"/"branch.json").read_bytes())
    for key,(row,point) in table.items():
        sums[0]+=int(row[0])
        sums[1]+=int(row[point])
        for j,name in enumerate(("prefix","scope")):
            choice=max(range(7),key=lambda k:sum(key[85*k+i]*w for i,w in sparse[name]["head"]))
            sums[2+j]+=int(row[choice])
    check(sums+[grammar]==old["scores"][-5:])
    check(sum(int(max(r[:7])) for r,_ in table.values())==old["free_choice"])
    check(sum(int(r[7]) for r,_ in table.values())==old["blocked"])


def census(table,bills,cube,old):
    features=np.array([list(x) for x in table],np.int64).reshape(-1,7,85)
    mass=np.stack([obj[0] for obj in table.values()])
    classes=(features[:,0,16]>0)+2*features[:,0,3]
    keys=np.arange(len(table))
    achieved={}
    for tag in KEYS:
        trained=cube["models"][tag]
        record=bills["records"][tag]
        routes,blind=gate(np.array(trained["heldout"]))
        check(routes==trained["route"] and blind==trained["flat"])
        # Reuse each single worker's head from the corresponding uniform-source baseline.
        same=[cube["models"][src*3]["full"][i+1] for i,src in enumerate(tag)]
        check(trained["full"][1:]==same)
        local=np.array(same,np.int64)
        masks=((np.arange(8)[:,None]>>np.arange(3))&1)
        # Independent contraction order. Build action scores before merging paths.
        contributions=np.einsum("nak,hk->nah",features,local,optimize=False)
        scores=np.einsum("nah,ph->npa",contributions,masks,optimize=False)
        scores[:,0]=np.einsum("nak,k->na",features,np.array(trained["full"][0],np.int64))
        winners=scores.argmax(axis=-1)
        reward=mass[keys[:,None],winners]
        tally=[]
        for c in range(4):
            tally.append(reward[classes==c].sum(axis=0).tolist())
        check(tally==record["by_class"])
        check(int(reward.max(axis=1).sum())==record["arbitrary_path"])
        choices=[]
        for k in routes:
            shifted=sum((1<<((j+1)%3)) for j in range(3) if k&(1<<j))
            choices.append([k,0,7,blind,shifted,1,2,4])
        gain=reward[keys[:,None],np.array(choices)[classes]].sum(axis=0).tolist()
        check(gain==record["scores"])
        achieved[tag]=gain
    for j,tag in enumerate(("000","111","222","012","120","201")):
        check(achieved[tag]==old["scores"][8*j:8*(j+1)])
    for size in range(1,4):
        tags=[k for k in KEYS if len(set(k))==size]
        group=bills["groups"][str(size)]
        check(group["n"]==len(tags) and group["denominator"]==len(tags)*bills["mass"])
        for j in range(8):
            hits=[achieved[k][j] for k in tags]
            check((sum(hits),min(hits),max(hits))==
                  tuple(group[x][j] for x in ("sum","min","max")))
            check([k for k in tags if achieved[k][j]==max(hits)]==group["leaders"][j])
    threshold=max(achieved[x*3][0] for x in "012")
    check(threshold==bills["baseline"])
    return {k:F(achieved[k][0]-threshold,bills["mass"]) for k in KEYS}


def verify_game(bills,payoff):
    out={}
    for label in ("all","balanced","single","three"):
        solution=bills["solutions"][label]
        def allowed(tag):
            return label in ("all","balanced") or len(set(tag))=={"single":1,"three":3}[label]
        p={k:F(v) for k,v in solution["weights"].items()}
        check(set(p)<=set(KEYS) and all(allowed(k) for k in p) and min(p.values())>0 and sum(p.values())==1)
        if label=="balanced":
            for i in range(3):
                for teacher in "012":
                    check(sum(v for k,v in p.items() if k[i]==teacher)==F(1,3))
        gaps=[sum(p[k]*point[k] for k in p) for point in payoff]
        check(list(map(str,gaps))==solution["gaps"] and str(min(gaps))==solution["lower"])
        q=tuple(map(F,solution["prices"]))
        w=tuple(map(F,solution["marginal_prices"]))
        check(len(q)==4 and sum(q)==1 and min(q)>=0 and len(w)==(7 if label=="balanced" else 1))
        def price(k):
            if len(w)==1:
                return w[0]
            return w[0]+sum((w[2*i+1],w[2*i+2],F(0))[int(k[i])] for i in range(3))
        slack=[]
        for k in KEYS:
            if allowed(k):
                expected=sum(q[j]*payoff[j][k] for j in range(4))
                slack.append(price(k)-expected)
        check(min(slack)>=0)
        bound=w[0]+sum(w[1:],F(0))/3
        check(str(bound)==solution["upper"] and min(gaps)<=bound)
        tight=min(gaps)==bound
        check(tight==solution["exact"])
        out[label]=dict(support=len(p),binding=slack.count(0),verified_exact=tight)
    return out


def run():
    clock=process_time_ns(),perf_counter_ns()
    source=(HERE/"evaluation.json").read_bytes()
    bills=json.loads(source)
    for k,v in bills["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==v)
    old=json.loads((HERE.parent/"student_teacher_crosslaw"/"law.json").read_bytes())
    cube=json.loads((HERE/"models.json").read_bytes())
    results={}
    endpoints=[]
    for name,n in (("equipment",4),("library",5)):
        laws,stats=audit.events(n)
        records=[]
        for j,table in enumerate(laws):
            digest,rows=audit.decode(n,table)
            origin=old["results"][name]["variants"][j]
            check(origin["digest"]==digest and origin["unique"]==len(rows))
            trials=bills["endpoints"][len(endpoints)]
            check((name,j,stats["mass"])==(trials["service"],trials["variant"],trials["mass"]))
            check_controls(rows,origin,stats["grammar"])
            endpoints.append(census(rows,trials,cube,origin))
            records.append(dict(digest=digest,rows=len(rows)))
        results[name]=dict(summary=stats,variants=records)
    check({k:str(min(row[k] for row in endpoints)) for k in KEYS}==bills["worst"])
    check([k for k in KEYS if all(row[k]>0 for row in endpoints)]==bills["strictly_better"])
    verified=verify_game(bills,endpoints)
    times=dict(total=[process_time_ns()-clock[0],perf_counter_ns()-clock[1]])
    return dict(source=sha256(source).hexdigest(),counts=results,verified=verified),times


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,clocks=run()
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(clocks,sort_keys=True,indent=2),file=stream)
    print(json.dumps(data,sort_keys=True,indent=2))
