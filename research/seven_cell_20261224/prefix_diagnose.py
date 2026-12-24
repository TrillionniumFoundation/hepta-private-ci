"""Post-run decompositions and a nondeployable bound for the fixed segmentation."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack
import sys

from lag_native import P
from room_data import check,encode,digest
from site_data import HERE,read

B=P*P
SIDE=P//2


def cost(x,y):
    return ((x-y*P)**2 if y<2 else 0,1+int((x>=SIDE)!=y))


def examine(raw,ref):
    check(sha256(raw).hexdigest()==ref["answers"],"original records")
    score=B
    reads=2
    diag=Counter()
    ideal=[0,0]
    unguarded=[B,2]
    worst=[B,2]
    for u in iter_unpack("<10I10B10B",raw):
        p,q,x,y=u[0],u[5],u[8],u[10]
        best=(max(p,q) if y==1 else min(p,q)) if y!=2 else p
        opt=cost(best,y)
        base=cost(p,y)
        raw_cost=cost(q,y)
        safe=cost(x,y)
        check(min(p,q)<=x<=max(p,q) and all(a==min(b,c) for a,b,c in zip(opt,base,raw_cost,strict=True)),
              "pointwise envelope comparison")
        for k in (0,1):
            ideal[k]+=opt[k]
            unguarded[k]+=base[k]-raw_cost[k]
            worst[k]=min(worst[k],unguarded[k])
        if x!=q:
            if (x>=SIDE)==(q>=SIDE):
                reason="within_side"
            elif reads==0:
                reason="reads"
            else:
                edge=SIDE if q>=SIDE else SIDE-1
                check(max(cost(edge,t)[0]-cost(p,t)[0] for t in (0,1))>score,"cannot cross")
                reason="score"
            event="lost" if raw_cost[1]<safe[1] else "prevented" if raw_cost[1]>safe[1] else "neutral"
            diag[reason+"_"+event]+=1
            diag[reason+"_square_cost"]+=safe[0]-raw_cost[0]
        score+=base[0]-safe[0]
        reads+=base[1]-safe[1]
    check([score,reads]==ref["final"][0],"end budget")
    return dict(changes=dict(diag),upper=ideal,required=[B-worst[0],2-worst[1]])


def run(root):
    ledger=read(HERE/"prefix_ledger.json")
    return {task:{nm:examine((root/task/(nm+".records")).read_bytes(),station)
                  for nm,station in row["stations"].items()} for task,row in ledger["records"].items()}


def review(data):
    scores=read(HERE/"prefix_result.json")
    panel={}
    for task,sites in data.items():
        current=scores["tasks"][task]
        check(set(current)==set(sites),"sites")
        totals=Counter()
        wins=[0,0,0]
        for name,r in sites.items():
            total=Counter(r["changes"])
            row=current[name]
            count,sq=row["reads"],row["squared"]
            check(sum(total[z+"_lost"]-total[z+"_prevented"] for z in ("reads","score"))==count[8]-count[5]
                  and sum(total[z+"_square_cost"] for z in ("reads","score","within_side"))==sq[8]-sq[5],
                  "complete cost attribution")
            check(sum(total["reads_"+z] for z in ("lost","prevented","neutral"))==row["restrictions"][0][3],
                  "read-caused reversals")
            a,b=r["upper"]
            check(0<=a<=min(sq[0],sq[5],sq[8]) and 20398-row["known"]<=b<=min(count[0],count[5],count[8]),
                  "envelope")
            for j in (0,1,2):
                wins[j]+=int(a<sq[j] and b<count[j])
            totals.update(total)
            totals["ideal_saving"]+=count[0]-b
            x,y=r["required"]
            totals["read_over"]+=int(y>2)
            totals["score_over"]+=int(x>B)
            totals["either_over"]+=int(y>2 or x>B)
        panel[task]=dict(diagnostic=dict(totals),best_joint_vs_012=wins,
                         raw_needed_reads=max(s["required"][1] for s in sites.values()),
                         raw_needed_brier=max(s["required"][0] for s in sites.values())/B)
    return panel


if __name__=="__main__":
    if len(sys.argv)>1:
        out=run(Path(sys.argv[1]))
    else:
        out=review(read(HERE/"prefix_decomposition.json"))
    sys.stdout.buffer.write(encode(out))
