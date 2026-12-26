"""Exhaust the bounded return domain and test valid prefixes, fork refusal and causal stage ordering."""
import json
from pathlib import Path
import sys
import tempfile
from collections import Counter
from sense_prepare import HERE
from signed_learn import (BAD,BIAS,UNIT,Learner,Training,anchor,check,digest,
                          exchange,path_at,persist,pin,record)


def attempt(stats,kind,fn,*args):
    try:
        fn(*args)
    except (ValueError,FileExistsError):
        stats[kind]+=1
        return
    raise ValueError("missed "+kind)


def scan(api):
    counts=Counter()
    for value in range(-1088,961):
        raw=(value*UNIT)&BAD
        check(api.use("signed_reply",raw,3)==1088+value,"amount")
        counts["amount"]+=1
        for neighbor in ((raw-1)&BAD,(raw+1)&BAD):
            attempt(counts,"unaligned",api.use,"signed_reply",neighbor,3)
        if value:
            attempt(counts,"unpaid",api.use,"signed_reply",raw,0)
    check(api.use("signed_reply",0,0)==1088,"free")
    for bad in (1,2,4,BAD):
        attempt(counts,"route",api.use,"signed_reply",0,bad)
    for value in (-1089,961,2**41,-2**41):
        attempt(counts,"charge",api.use,"signed_reply",value*UNIT&BAD,3)
    for step in range(17):
        for m in range(16 if step>=4 else 1):
            size=min(max(0,step-4),4) if m else 0
            for v in range(-1088*size,960*size+1):
                word=api.use("signed_next",step,m,BIAS+v)
                chosen=m if step>=8 and v>0 else 0
                if step<4:
                    order=1
                elif step<8:
                    order=(m>>((step+1)%4))&1
                elif step<16:
                    order=(chosen>>((step+2)%4))&1
                else:
                    order=2
                check(word==chosen*4+order,"policy")
                counts["grid"]+=1
            for u in [BIAS-1088*size-1,BIAS+960*size+1]:
                attempt(counts,"clock_price",api.use,"signed_next",step,m,u&BAD)
    for triple in ((17,0,BIAS),(BAD,0,BIAS),(3,1,BIAS),(4,16,BIAS),(7,0,BIAS+1)):
        attempt(counts,"wrong_clock",api.use,"signed_next",*triple)
    return counts


def replay(api,a,b,c):
    model=Training(api,3)
    path=[]
    for j,net in enumerate(a+b+c):
        path.append(model.route)
        model.advance(record(3,j,model.route,UNIT*(net if model.route==3 else 0),pin(model.chain)))
    return path,model


def causal(api):
    pos=[1]*4
    neg=[-1]*4
    earlier,first=replay(api,pos,pos,pos+pos)
    changed,new=replay(api,neg,pos,pos+pos)
    check(earlier[:4]==changed[:4] and earlier[4:8]!=changed[4:8],"A changes B")
    veto,denied=replay(api,pos,neg,neg+neg)
    check(veto[:8]==earlier[:8] and veto[8:]!=earlier[8:] and not denied.version,"B changes C")
    equal,tied=replay(api,pos,[1,0,-1,0],pos+neg)
    check(equal==veto and tied.score==BIAS and not tied.version,"equal veto")
    other,last=replay(api,pos,pos,neg+neg)
    check(earlier==other and last.version==first.version and last.chain!=first.chain,"frozen C")
    check(new.mask==0 and first.mask==15,"proposal")
    return dict(A=True,B=True,C_frozen=True,nontrivial_tie=True)


def faults(api):
    checks=Counter()
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)
        h=pin(anchor(30))
        for n in range(16):
            old=exchange(api,d,30,n,h,"read",b"")
            row=record(30,n,old["route"],2*UNIT,h)
            for j in (0,1,5,6,7,15,len(row)-1):
                broken=bytearray(row)
                broken[j]^=1
                attempt(checks,"field",exchange,api,d,30,n,h,"append",bytes(broken))
            check(old==exchange(api,d,30,n,h,"read",b""),"invalid cannot advance")
            state=exchange(api,d,30,n,h,"append",row)
            checkpoint=path_at(d,n+1)
            saved=checkpoint.read_bytes()
            # A lost acknowledgment leaves the previous witness behind the journal.
            attempt(checks,"lost_ack",exchange,api,d,30,n,h,"append",row)
            attempt(checks,"immutable",persist,checkpoint,b"")
            head=state["head"]
            attempt(checks,"duplicate",exchange,api,d,30,n+1,head,"append",row)
            attempt(checks,"old_head",exchange,api,d,30,n+1,h,"read",b"")
            attempt(checks,"wrong_subject",exchange,api,d,31,n+1,head,"read",b"")
            check(checkpoint.read_bytes()==saved,"append only")
            for cut in range(len(saved)):
                attempt(checks,"torn",Training(api,30).restore,saved[:cut],n+1,head)
            for j in range(len(saved)):
                bad=bytearray(saved)
                bad[j]^=1
                attempt(checks,"changed",Training(api,30).restore,bytes(bad),n+1,head)
            checkpoint.unlink()
            attempt(checks,"missing",exchange,api,d,30,n+1,head,"read",b"")
            persist(checkpoint,saved)
            check(state==exchange(api,d,30,n+1,head,"read",b""),"restored")
            h=head
            checks["matched"]+=1
        check(state["route"] is None,"complete")
    return dict(checks)


if __name__=="__main__":
    api=Learner(*map(Path,sys.argv[1:]))
    try:
        print(json.dumps(dict(calls=scan(api),stages=causal(api),faults=faults(api),
                              source=digest(Path(__file__)),core=digest(HERE/"signed_learn.py")),
                         sort_keys=True,indent=2))
    finally:
        api.close()
