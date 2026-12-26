"""Reconstruct all endpoint certificates without importing the policy fitter."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE=Path(__file__).parent
G=10**12
S=10**18
W=G*S
RATES={"free":[0,0,1],"low":[1,1,64],"main":[10,10,64],"upfront":[10,10,1],"high":[50,50,64]}
FROZEN=(0,15,240,255)


def check(flag):
    if not flag:
        raise ArithmeticError("mask certificate mismatch")


def read(table,key):
    return json.loads((HERE.parent/("student_teacher_"+table)/(key+".json")).read_bytes())


def summary(mass,full):
    # Direct inclusion and exclusion in the 8-state partition.
    for mask in range(256):
        ask=[v for j,v in enumerate(mass) if mask>>j&1]
        rest=[v for j,v in enumerate(mass) if not mask>>j&1]
        low=max(sum(x for x,y in ask),full[0]-sum(y for x,y in rest))
        high=min(sum(y for x,y in ask),full[1]-sum(x for x,y in rest))
        check(0<=low<=high<=G)
        yield low,high


def corners(slopes,bounds):
    values=[Q(0)]
    for c,(low,high) in zip(slopes,bounds,strict=True):
        values=[v+w*c for v in values for w in (low,high)]
    return (min(values)*S)//G,-((-max(values)*S)//G)


def table(tag,computed):
    history=read("masks","history")
    charges=read("pilot","price")
    past=read("renewal","results")
    check(all(sha256((HERE/p).read_bytes()).hexdigest()==v for p,v in computed["files"].items()))
    check(history["grid"]==past["grid"]==G)
    check(computed["coefficient_grid"]==W*64 and computed["summary_grid"]==S)
    check(computed["prices"]==RATES and tuple(computed["controls"])==FROZEN)
    if tag=="prior":
        proof=read("invariance","transfer")["evidence"][-1]
        check(computed["confidence"]=="19/20" and computed["independent"] is None)
    else:
        check(tag=="joint")
        raw=(HERE.parent/"student_teacher_paired"/"transfer.json").read_bytes()
        transfer=json.loads(raw)
        proof=transfer["lower"]
        check(not any(transfer["conflict"].values()))
        check(computed["confidence"]==transfer["confidence"] and computed["independent"]==sha256(raw).hexdigest())
    check(computed["proof"]==proof)
    costs={}
    for label,(bp,cp,periods) in RATES.items():
        b,c=Q(bp,10**6),Q(cp,100)
        step=c*Q(charges["extra_choice"])
        report=b*Q(145,48)+c*Q(charges["tree"])
        fixed=[0]+[-((-(b*(24+int(i not in (15,255)))/periods+c*Q(64,10**6))*W)//1) for i in range(1,256)]
        costs[label]=dict(step=step,report=report,fixed=fixed,values=[],flow=[])
    extra=[]
    paths=computed["scenarios"]
    check(len(paths)==len(set(map(tuple,paths)))==520)
    for old,new,cut in paths:
        key=old+"_to_"+new
        path=past["methods"]["exact"]["records"][key]["rows"][cut]
        check(path[0]==cut and 0<=cut<=64)
        union=list(summary(history["paths"][key][min(32,cut)],path[1]))
        extra.append(union[-1])
        for option in costs.values():
            term=option["step"]
            income=(Q(proof[old])-term,Q(proof[new])-term,-option["report"])
            lo,hi=corners(income,path[10:13])
            option["flow"].append(hi)
            line=[min(lo*x,lo*y)-bill for (x,y),bill in zip(union,option["fixed"],strict=True)]
            option["values"].append(line)
    return paths,costs,extra


def at(line,x):
    return line[0]*x.denominator+line[1]*x.numerator


def line(ids,other,v):
    i=min(ids,key=v.__getitem__)
    j=min(other,key=v.__getitem__)
    return [min(v[i],v[j]),max(0,v[i]-v[j]),i,j]


def threshold(pair):
    first,last=pair[0],sum(pair[:2])
    if first>0:
        return "all"
    return str(Q(-first,last-first)) if last>0 else None


def point(lines,p):
    score=[at(x,p) for x in lines]
    return max(score),score.index(max(score))


def verify(points,data,values,all_paths):
    # Endpoint dominance suffices on every closed linear segment. At a crossing
    # an isolated winner may be distinct from both neighboring masks.
    knots=[Q(x) for x,i in points["points"]]
    check(knots==sorted(set(knots)) and knots[0]==0 and knots[-1]==1)
    claims=[]
    for x,(_,id_) in zip(knots,points["points"],strict=True):
        score,winner=point(data,x)
        check(id_==winner)
    support={tuple(row[2:]) for row in data}
    for l,r,m in zip(knots[:-1],knots[1:],points["between"],strict=True):
        check(point(data,(l+r)/2)[1]==m)
        endpoints=(l,r)
        for t in endpoints:
            check(point(data,t)[0]==at(data[m],t))
        # Stronger test. Does one pair of admissible scenarios also bound all
        # private or shared lotteries over masks throughout this interval?
        witness=None
        for i,j in sorted(support):
            if not all_paths[i] or all_paths[j]:
                continue
            if all(max((t.denominator-t.numerator)*x+t.numerator*y
                       for x,y in zip(values[j],values[i],strict=True))==at(data[m],t) for t in endpoints):
                witness=[i,j]
                break
        claims.append(witness)
    return claims


def certify(paths,price,masses,result,wide):
    good=[a in ("independent","sizes") and (b<=32 if wide else b==32) for a,_,b in paths]
    positive=[i for i,x in enumerate(good) if x]
    negative=[i for i,x in enumerate(good) if not x]
    values=price["values"]
    computed=[line(positive,negative,v) for v in zip(*values,strict=True)]
    check(computed==result["lines"] and list(map(threshold,computed))==result["thresholds"])
    witness=verify(result["hull"],computed,values,good)
    fixed=price["fixed"][255]
    check(fixed==Q(result["deduction"]))
    cap=price["flow"]
    upper=[max(0,x)*p[1] for x,p in zip(cap,masses,strict=True)]
    check(line(positive,negative,upper)==result["oracle"])
    for i,name in enumerate(("independent","sizes")):
        cases=[k for k,(a,_,b) in enumerate(paths) if a==name and b>=32]
        same=min(masses[j][1] for j in cases)
        slope=line([j for j in cases if good[j]],[j for j in cases if not good[j]],cap)
        check([same*slope[0],same*slope[1],*slope[2:]]==result["pairs"][i])
    for label,record in result["examples"].items():
        p=Q(int(label),100)
        unit=G*64*p.denominator
        best,index=point(computed,p)
        check(index==record["mask"] and best//unit==record["worst"])
        check([at(computed[k],p)//unit for k in FROZEN]==record["controls"])
        for key,group in (("oracle",[result["oracle"]]),("identical",result["pairs"])):
            top=max(0,min(at(v,p) for v in group)-fixed*p.denominator)
            check(top>=best and -(-top//unit)==record[key])
    return dict(segments=len(witness),matched=sum(z is not None for z in witness),pairs=witness)


def run(name):
    raw=(HERE/(name+".json")).read_bytes()
    record=json.loads(raw)
    paths,bills,mass=table(name,record)
    result={key:{label:certify(paths,cost,mass,record["results"][key][label],label=="early")
                 for label in ("cut32","early")} for key,cost in bills.items()}
    return dict(source=sha256(raw).hexdigest(),endpoints=520*256*len(RATES),results=result)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
