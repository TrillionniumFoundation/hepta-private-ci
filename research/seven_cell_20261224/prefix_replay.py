"""Reconstruct the ten actions and all actual pread bytes without calling the native libraries."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from math import isqrt
from pathlib import Path
from struct import iter_unpack,pack
import sys

from cohort_fit import panel,TARGETS
from cohort_score import PIN
from lag_data import TRAIN,SIZE
from lag_native import NA,P
from lag_predict import L
from prefix_session import ARMS,PLAN
from room_data import check,digest,encode
from site_data import read,HERE

B=P**2


def locate(v,i):
    a=v[i-1] if i else NA
    x=v[i]
    region=27 if x==NA else bisect_right(L,x)
    if x==NA or a==NA:
        direction=3
    elif (x>=75000)!=(x+(x-a)>=75000):
        direction=2
    elif (x>=75000 and x<a) or (x<75000 and x>a):
        direction=1
    else:
        direction=0
    return region*4+direction,(i//3)%8


def table(v):
    data=[[0,0] for _ in range(896)]
    for j in range(1,TRAIN):
        y=v[j]
        if y!=NA:
            g,h=locate(v,j-1)
            cell=data[8*g+h]
            cell[0]+=1
            cell[1]+=int(y>=75000)
    return data


def words(data):
    return b"".join(pack("<HH",n,s) for n,s in data)


class Replay:
    def __init__(self):
        self.trace=sha256()
        self.guard=sha256()
        self.calls=Counter()
        self.count=0

    def shrink(self,item,p):
        n,s=item
        value=(2*P*s+64*p+n+32)//(2*n+64)
        self.trace.update(b"lag_shrink"+pack("<QQQ",s*65536+n,p,value))
        self.calls["lag_shrink"]+=1
        return value

    def add(self,item,y):
        n,s=item
        kt=((2*s+1)*P+n+1)//(2*n+2)
        old=s*65536+n
        item[0]+=1
        item[1]+=y
        updated=(kt<<32)+item[1]*65536+item[0]
        self.trace.update(b"niche_word"+pack("<QQQ",old,1+y,updated))
        self.calls["niche_word"]+=1

    def project(self,p,q,score_balance,read_balance):
        lo=P-isqrt((P-p)**2+score_balance)
        hi=isqrt(p*p+score_balance)
        if not read_balance:
            if p>=P//2:
                lo=max(lo,P//2)
            else:
                hi=min(hi,P//2-1)
        z=min(hi,max(lo,q))
        check(lo<=z<=hi and max(z*z-p*p,(P-z)**2-(P-p)**2)<=score_balance,"interval")
        self.guard.update(pack("<5Q",p,q,min(score_balance,B),int(read_balance>0),z))
        self.count+=1
        return z


def region_total(data):
    result=[]
    for j in range(0,896,8):
        result.append([sum(t[k] for t in data[j:j+8]) for k in (0,1)])
    return result


def replay(test,v,source,originals,outside,raw,expected):
    trace=sha256()
    cells=[r.copy() for r in originals]
    merged=region_total(cells)
    errs=[0]*10
    costs=[0]*10
    gain=[0]*10
    harm=[0]*10
    n=positive=0
    margins=[[B,2],[B,2]]
    blocked=[[0]*6 for _ in range(2)]
    first_loss=[None,None]
    prefixes=sha256()
    for j,(fixed,trial) in enumerate(zip(iter_unpack("<10I",source),iter_unpack("<10I10B10B",raw),strict=True)):
        i=j+TRAIN
        g,h=locate(v,i)
        z=g*8+h
        b,a,parent,joint=[fixed[u] for u in (4,0,5,6)]
        prior=test.shrink(outside[z],a)
        static=test.shrink(originals[z],prior)
        online=test.shrink(cells[z],prior)
        local=test.shrink(cells[z],b)
        pooled=test.shrink(merged[g],a)
        output=[b,a,parent,joint,static,online,local,pooled]
        for k in range(2):
            available=[B+errs[0]-errs[k+8],2+costs[0]-costs[k+8]]
            change=(online>=P//2)!=(b>=P//2)
            candidate=online if not k or change else b
            x=test.project(b,candidate,*available) if not k or change else b
            row=blocked[k]
            row[0]+=int(candidate!=x)
            row[1]+=int((candidate>=P//2)!=(x>=P//2))
            row[2]+=int(available[1]==0)
            row[3]+=int(available[1]==0 and change)
            row[4]+=int(change and (x>=P//2)!=(b>=P//2))
            row[5]+=int(available[0]==0)
            output.append(x)
        check(tuple(output)==trial[:10],"all issued probabilities")
        label=v[i+1]
        y=2 if label==NA else int(label>=75000)
        check(trial[10:20]==(y,)*10,"actual observed outcomes")
        n+=int(y!=2)
        positive+=int(y==1)
        for t,p in enumerate(output):
            side=int(p>=P//2)
            count=1+int(side!=y)
            check(trial[20+t]==count,"physical read count")
            trace.update(pack("<QII",j,side,int(side==y)))
            if count==2:
                trace.update(pack("<QII",j,1-side,int(y!=2)))
            errs[t]+=(p-P*y)**2 if y!=2 else 0
            costs[t]+=count
            gain[t]+=int(count==1 and trial[28]==2)
            harm[t]+=int(count==2 and trial[28]==1)
        if y!=2:
            test.add(cells[z],y)
            test.add(merged[g],y)
        for k in range(2):
            loss=B+errs[0]-errs[k+8]
            reads=2+costs[0]-costs[k+8]
            check(loss>=0 and reads>=0,"pathwise budget")
            if reads==0 and first_loss[k] is None:
                first_loss[k]=j+1
            if first_loss[k] is not None:
                check(reads==0,"read absorption")
            margins[k]=[min(loss,margins[k][0]),min(reads,margins[k][1])]
            prefixes.update(pack("<QQ",loss,reads))
    final=[[B+errs[0]-errs[k],2+costs[0]-costs[k]] for k in (8,9)]
    check(j+1==SIZE-1-TRAIN and
          expected==dict(answers=digest(raw),reads=sum(costs),trace=trace.hexdigest(),final=final),
          "retained read identity")
    return dict(known=n,positive=positive,squared=errs,reads=costs,better_than_main=gain,
                worse_than_main=harm,minimum=margins,restrictions=blocked,
                first_no_read_credit=first_loss,balances=prefixes.hexdigest())


def run(source,prepared,trial):
    ledger=read(trial/"ledger.json")
    check(digest(encode(ledger))=="21acf3e38a0c7676bd3085068eec2b09e770288c5b18af110fed151a27706e19" and
          tuple(ledger["arms"])==ARMS and ledger["protocol"]==PLAN,"retained run")
    freeze=read(HERE/"cohort_freeze.json")
    check(digest(encode(freeze))==PIN and freeze==read(prepared/"cohort_freeze.json"),"base lock")
    inputs=panel(source)
    names=sorted(inputs)
    check(len(names)==12,"all stations")
    test=Replay()
    tasks={}
    for k in TARGETS:
        dest=trial/k
        task=ledger["records"][k]
        tables={n:table(inputs[n][k]) for n in names}
        rows={}
        for name in names:
            local=tables[name]
            donors=[v for n,v in tables.items() if n!=name]
            totals=[[sum(r[j] for r in group) for j in (0,1)] for group in zip(*donors,strict=True)]
            check(words(local)==(dest/(name+".send")).read_bytes() and
                  digest(words(local))==task["sent"][name] and
                  words(totals)==(dest/(name+".receive")).read_bytes(),"eleven donor packet")
            base=(prepared/k/(name+".bin")).read_bytes()
            check(digest(base)==freeze["records"][k]["records"][name]["forecast"],"cohort source")
            rows[name]=replay(test,inputs[name][k],base,local,totals,
                              (dest/(name+".records")).read_bytes(),task["stations"][name])
        tasks[k]=rows
    check(ledger["arithmetic"]==dict(calls=dict(test.calls),rejected={},trace=test.trace.hexdigest()) and
          ledger["guard"]==dict(calls=test.count,rejected=0,trace=test.guard.hexdigest()),"all native calls")
    return dict(plan=PLAN,source=digest(source.read_bytes()),original=digest(encode(ledger)),
                arithmetic=ledger["arithmetic"],guard=ledger["guard"],arms=ARMS,tasks=tasks)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
