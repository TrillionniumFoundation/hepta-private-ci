"""Independent full-catalog readout, inclusion-exclusion over emitted contexts and exact waiting time."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..student_teacher_crossfield import support as source

HERE=Path(__file__).parent
check=source.check
LABELS=("equipment","library")
IDENTITY=(1,2,4,4)
WORDS=(8,9,4,4)


def reflag(matrix,code):
    # Derive every modified column from the original matrix itself.
    pre,post,plural=[bool(code&(1<<q)) for q in range(3)]
    x=matrix.copy()
    x[:,:,1:4]=np.array([pre,post,plural])
    multiple=(x[:,:,9]>1)
    x[:,:,14]=plural&multiple
    x[:,:,15]=(not plural)&multiple
    x[:,:,18]=pre&multiple
    x[:,:,19]=post&multiple
    status=(pre&(x[:,:3,25]>0))|(post&(x[:,:3,30]>0))
    inside=np.array([[(mask>>i)&1 for i in range(3)] for mask in source.alt.ORDER])
    for col,test in ((40,status),(70,status&(x[:,:3,45]>0)),(75,status&(x[:,:3,55]>0))):
        hit=test@inside.T
        entire=hit==x[:,:,9]
        outside=test.sum(axis=1)[:,None]>hit
        x[:,:,col:col+5]=np.stack([hit,entire,outside,multiple&entire,(~outside)&(hit>0)],axis=2)
    return x


def readings(n,heads,gate):
    raw=defaultdict(lambda:np.zeros(8,np.int64))
    for k,word,_,_,count in source.recover(n):
        if k==0:
            raw[word]+=count
    x=np.array([list(word) for word in raw],np.int64).reshape(-1,7,85)
    masses=np.array(list(raw.values()))
    pending=x[:,0,1]
    # The paired-ID equipment request and the two library holds use "both".
    both=(x[:,0,16]==2) if n==4 else ((pending==1)&(x[:,0,16]==0))
    pattern=pending+2*x[:,0,2]+4*x[:,0,3]*(1+both)
    totals={}
    for flags in range(8):
        current=reflag(x,flags)
        rank=current@heads.T
        scores=np.stack([rank[:,:,0],*[sum(rank[:,:,j+1] for j in range(3) if k&(1<<j))
                                             for k in range(1,8)]],axis=1)
        paths=scores.argmax(axis=2)
        codes=(current[:,0,16]>0)+2*current[:,0,3]
        which=gate[codes]
        preference=current[:,:3,[20,40,45,60]]@np.array([8,4,2,1])
        chosen=preference.argmax(axis=1)
        if flags&4:
            combination=(preference==preference.max(axis=1,keepdims=True))@np.array([1,2,4])
            chosen=np.array([0,0,1,3,2,4,5,6])[combination]
        indices=np.arange(len(x))
        arms=np.stack([chosen,paths[indices,which],paths[:,0],paths[:,7]],axis=1)
        hits=masses[indices[:,None],arms]
        for tag in set(pattern):
            totals[int(tag),flags]=hits[pattern==tag].sum(axis=0).tolist()
    return totals


def predict(bank,meaning):
    out=[0]*4
    for k,n in bank:
        if n:
            continue
        union=0
        for j,f in enumerate(meaning):
            if k&(1<<j):
                union|=f
        out=[x+y for x,y in zip(out,bank[k,union],strict=True)]
    return out


def events(kind):
    # The observer can recognize the lexical neighborhood, not the task id.
    # Index 2 means "all", 3 means "both", 0/1 are the two possible status commands.
    free={0,1}
    one={2:{2}}
    pair={3:{3}}
    unambiguous={1:{1},2:{2}}
    hold={0:{0},3:{3}}
    amb_a={0:free,2:{2}}
    amb_b={1:free,2:{2}}
    if kind=="library":
        return [10,15,5,5,2,3],[{},one,unambiguous,hold,amb_a,amb_b]
    return [3,1,2,1,1],[{},pair,one,amb_a,amb_b]


def worlds(seen,contexts):
    match=[]
    for perm in permutations(range(4)):
        if all(perm[k] in valid for i,row in enumerate(contexts) if (seen>>i)&1 for k,valid in row.items()):
            match.append(perm)
    labels=[]
    for vec in zip(*match,strict=True):
        possible=set(IDENTITY[v] for v in vec)
        labels.append(possible.pop() if len(possible)==1 else 0)
    return len(match),tuple(labels)


def audit(kind,candidate,bank,mass):
    events_by_weight,clues=events(kind)
    phases=len(clues)
    check(candidate["visible_events"]==phases and candidate["permutations"]==24)
    sets=range(1<<phases)
    basis=[worlds(seen,clues) for seen in sets]
    for key,row in candidate["curve"].items():
        n=int(key)
        # Mobius inversion recovers the event types seen at least once after n draws.
        coeff=[sum(v for k,v in enumerate(events_by_weight) if (m>>k)&1)**n for m in sets]
        for j in range(phases):
            for m in sets:
                if (m>>j)&1:
                    coeff[m]-=coeff[m^(1<<j)]
        denom=sum(events_by_weight)**n
        check(sum(coeff)==denom and min(coeff)>=0)
        chances=defaultdict(int)
        grades=defaultdict(lambda:[0]*4)
        registered=[0]*4
        for count,(maps,roles) in zip(coeff,basis,strict=True):
            if not count:
                continue
            chances["remaining_maps"]+=maps*count
            chances["all_roles"]+=int(all(roles))*count
            chances["both_verbs"]+=int(1 in roles and 2 in roles)*count
            for i,r in enumerate(roles):
                registered[i]+=int(r!=0)*count
            for recipe,v in dict(register=roles,quantity=(0,0,4,4),unseen=(0,0,0,0),
                                 shared=(*roles[:2],4,4),inverted=(roles[1],roles[0],4,4)).items():
                grade=grades[recipe]
                for i,correct in enumerate(predict(bank,v)):
                    grade[i]+=count*correct
        check(row["probabilities"]=={k:str(F(v,denom)) for k,v in chances.items()})
        check(row["scores"]=={k:[str(F(v,denom*mass)) for v in values] for k,values in grades.items()})
        # Average bytes and extremal assignments are checked without enumerating emission histories.
        lengths=[4+sum(F(r*(1+d),denom) for r,d in zip(registered,widths,strict=True))
                 for widths in permutations(WORDS)]
        check(row["bytes"]==list(map(str,(min(lengths),sum(lengths)/24,max(lengths)))))
        if kind=="library":
            p0,pc,pd=insufficient(n)
            check(F(chances["all_roles"],denom)==1-p0-pc-pd)
            shift=(2*(1-p0)-pc-pd)/24
            check(F(row["scores"]["shared"][0])==F(59,96)+shift)
            check(F(row["scores"]["inverted"][0])==F(59,96)-shift)
        else:
            check(chances["both_verbs"]==0)


def insufficient(n):
    return F(3,4)**n,F(3,8)**n-F(1,4)**n,F(33,40)**n-F(7,10)**n


def threshold(level):
    k=0
    while sum(insufficient(k))>1-level:
        k+=1
    check(k>0 and sum(insufficient(k-1))>1-level)
    return dict(n=k,previous=str(1-sum(insufficient(k-1))),reached=str(1-sum(insufficient(k))))


def run():
    cpu=process_time_ns()
    wall=perf_counter_ns()
    source_data=(HERE/"results.json").read_bytes()
    data=json.loads(source_data)
    for k,v in data["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==v)
    model=json.loads((HERE.parent/"student_teacher_crossmix"/"models.json").read_bytes())["models"]["012"]
    tables={label:readings(n,np.array(model["full"],np.int64),np.array(model["route"]))
            for label,n in zip(LABELS,(4,5),strict=True)}
    checks=0
    for test in data["registered"].values():
        for case in test:
            meaning=[0 if i is None else IDENTITY[i] for i in case["mapping"]]
            for s in LABELS:
                check(case["hits"][s]==predict(tables[s],meaning))
                checks+=1
    for kind,description in data["transfer"].items():
        target=description["target"]
        audit(kind,description,tables[target],data["services"][target]["mass"])
    waiting=F(4)+F(8,5)-F(4,3)+F(40,7)-F(10,3)
    result=dict(source=sha256(source_data).hexdigest(),registered_checks=checks,waiting=str(waiting),
                thresholds={str(i):threshold(F(i,100)) for i in (50,90,95,99)})
    return result,dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])


if __name__=="__main__":
    check(len(sys.argv)==2)
    report,statistics=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(statistics,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
