"""Directly derive each role lookup from offered labels and their first-use contexts."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from struct import pack
from time import perf_counter_ns,process_time_ns
import json
import sys

from .commit import elapsed
from .native import inventory,native,executable
from .orders import draws,seed_for
from .routes import CASES,HERE,SIZES,encode,valid


def counterfactual(groups,ids,case,arm,heads,mask):
    # Old frozen heads use only current vote, merged history or merged then role.
    bank=[[],[],[]]
    bought=set()
    weights=defaultdict(Counter)
    charge=current=0
    menu=None
    role_domain={e[0] for b in groups for e in b}
    for ix,g in enumerate(ids):
        left=ids[ix:]
        _,_,col,p,_,mode,t,*_=CASES[case]
        if heads==[-1,-1] or any(len(x)<24 for x in bank):
            for h,lane,_,outcome in groups[g]:
                bank[lane].append((h,outcome,None))
            current+=len(groups[g])
            amount=p*8 if col==7 and heads!=[-1,-1] else 0
            yield left,0,-1,[b""]*len(left),amount
            continue
        if menu is None:
            side=int(arm=="old" and not {"short":ix<=t,"count":current>t,"long":ix>t}[mode])
            menu,bit=divmod(heads[side],12)
            kind=bit//2
            valid(kind in (0,2,4) and (col!=7 or kind==0))
        joint=defaultdict(Counter)
        digits=[]
        for lane,(b,n) in enumerate(zip(bank,SIZES[menu],strict=True)):
            picked=0
            for j in range(n):
                which=(2*j+1)*len(b)//(2*n)
                h,y,origin=b[which]
                charge+=1
                picked+=y
                joint[h][y]+=1
                if (lane,which) not in bought:
                    bought.add((lane,which))
                    weights[(h,)][y]+=1
                    if origin is not None:
                        weights[origin][y]+=1
            digits.append(picked)
        a,b,c=digits
        x,y,_=SIZES[menu]
        z=a+(1+x)*(b+(1+y)*c)
        votes={}
        for h in role_domain:
            key=(h,joint[h][1],joint[h][0])
            dist=joint[h] if kind==0 else weights.get(key,weights[h,] if kind==4 else Counter())
            votes[h]=4*dist[1]>dist[0] if bit%2 else dist[0]==0 and dist[1]>0
        replies=[bytes(votes[h] for h,*_ in groups[u]) for u in left]
        native_answer=((mask[menu][current:current+len(groups[g])]>>bit)&1).astype("uint8")
        valid(native_answer.tobytes()==replies[0])
        current+=len(groups[g])
        for h,lane,_,outcome in groups[g]:
            bank[lane].append((h,outcome,(h,joint[h][1],joint[h][0])))
        yield left,side,z,replies,p*(charge if col==2 else 8)


def events(groups,left,replies):
    for i,(g,y) in enumerate(zip(left,replies,strict=True)):
        if not y.count(1):
            continue
        group=groups[g]
        keys=tuple(x[0] for x in group)
        loc=y.index(1)
        pnl=Counter()
        for (_,_,who,v),action in zip(group,y,strict=True):
            if action:
                pnl[who]+=5*v-1
        k={"history":0,"first":keys[0],"proposal":keys[loc],"prefix":keys[:loc+1],
           "future":keys,"free":i}
        yield k,sum(pnl.values()),sum(v<0 for v in pnl.values()),sum(y)


def archive_tables(case,heads,book):
    value=json.loads((HERE/"adjacent_heads.json").read_bytes())["cases"][case]["packet"]
    raw=bytes.fromhex(value)
    p=8
    masks=[]
    for h in heads:
        span=0
        if h>=0:
            x,y,z=SIZES[h//12]
            span=((x+1)*(y+1)*(z+1)+7)//8
        masks.append(int.from_bytes(raw[p:p+span],"little"))
        p+=span
    sums=Counter()
    exclude=set()
    for side,z,_,_,data in book:
        for k,amount,harm,_ in data:
            if k["free"]==0:
                idx=side,z,k["prefix"]
                sums[idx]+=amount
                if harm:
                    exclude.add(idx)
    chosen={ix for ix,value in sums.items() if value>0}-exclude
    size=12+sum(3+len(key)*2 for _,_,key in chosen) if chosen else 0
    return masks,chosen,len(raw),size


def verify(book,case,model,answer):
    methods=["history","first","proposal","prefix","future","free"]
    if model is not None:
        methods+=["old_Z","old_prefix"]
    _,_,col,cost,scale,*_=CASES[case]
    units={k:([0]*11,[0]*11,[0]*12) for k in methods}
    for side,z,den,bill,data in book:
        avoid={k:{f[k] for f,_,harm,_ in data if harm} for k in methods[:6]}
        for k in methods:
            pay=bill
            if k.startswith("old_") and col==7:
                pay+=cost*(model[2 if k=="old_Z" else 3]-8)
            counts=[0]*11
            actual=[0]*12
            for f,v,h,n in data:
                if k=="old_Z":
                    go=bool((model[0][side]>>z)&1)
                elif k=="old_prefix":
                    go=(side,z,f["prefix"]) in model[1]
                else:
                    go=f[k] not in avoid[k]
                record=[int(go),int(go and v>0),v*go,h*go,int(bool(h) and go),n*go,
                        ((n+v)//5)*go,v*int(not go and not h),
                        v*int(not h and f["prefix"] in avoid["prefix"])]
                for j,val in enumerate(record):
                    counts[j]+=val
                    if f["free"]==0:
                        actual[j]+=val
            counts[9:]=[pay*den,counts[2]*scale-pay*den]
            actual[9:]=[pay,actual[2]*scale-pay,actual[2]*scale-pay*int(den==1)]
            total,weighted,recorded=units[k]
            for j,v in enumerate(counts):
                total[j]+=v
                weighted[j]+=Fraction(v,den)
            for j,v in enumerate(actual):
                recorded[j]+=v
    for k,(a,b,c) in units.items():
        valid(answer[k]==dict(pairs=a,uniform=list(map(str,b)),recorded=c))
    return len(methods)


def run(repo,out):
    binary=out/"remaining_check"
    executable(binary)
    previous=(HERE/"remaining_score.json").read_bytes()
    scores=json.loads(previous)
    bound=(HERE/"remaining_actions.json").read_bytes()
    valid(scores["source"]==sha256(bound).hexdigest())
    receipt=json.loads(bound)
    for k,h in receipt["files"].items():
        valid(sha256((HERE/k).read_bytes()).hexdigest()==h)
    old=json.loads((HERE/"fresh_actions.json").read_bytes())
    checked=Counter()
    for domain,groups in inventory(repo).items():
        cases=[name for name,info in CASES.items() if info[0]==domain]
        archives={(case,k):([],sha256()) for case in cases for k in receipt["entries"][case]}
        seq=draws(len(groups),domain,"fresh",seed_for("fresh"))
        for i,((ids,attempt),record) in enumerate(zip(seq,old["cases"][domain][1],strict=True)):
            stamp,data=native(binary,[groups[j] for j in ids])
            valid(record[:3]==[sha256(bytes(ids)).hexdigest(),attempt,stamp])
            for (case,arm),(records,state) in archives.items():
                heads=receipt["entries"][case][arm][3]
                for rest,side,z,actions,price in counterfactual(groups,ids,case,arm,heads,data["mask"]):
                    state.update(bytes([i,side,len(rest)])+bytes(rest)+pack("<h",z))
                    for y in actions:
                        state.update(pack("<HI",len(y),price)+y)
                    records.append((side,z,len(rest),price,list(events(groups,rest,actions))))
        for (case,arm),(records,state) in archives.items():
            heads=receipt["entries"][case][arm][3]
            n=sum(r[2] for r in records)
            valid([state.hexdigest(),n,len(records),heads]==receipt["entries"][case][arm])
            model=archive_tables(case,heads,records) if arm=="old" else None
            total=verify(records,case,model,scores["cases"][case][arm])
            checked.update(nodes=len(records),pairs=n,tables=total,records=1)
            print(case,arm,flush=True)
    return dict(source=sha256(previous).hexdigest(),checked=checked)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    directory=Path(sys.argv[2])
    result=run(Path(sys.argv[1]),directory)
    for suffix,record in (("",result),("_time",elapsed(start,cpu))):
        with (directory/("remaining_check"+suffix+".json")).open("xb") as f:
            f.write(encode(record))
