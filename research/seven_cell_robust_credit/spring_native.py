"""Exact bounded factual probability pairs. No C outcomes are inputs."""
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from spring_apply import setup,use
from spring_choose import CONFIG,NAMES,S,check,fingerprint,read,wire

BAD=(1<<64)-1
HERE=Path(__file__).resolve().parent


def reference(p,x,y,a):
    if not (0<=p<=S and 0<=x<8192 and 0<=y<8192 and 0<=a<=16):
        return BAD
    score=[]
    for packed in (x,y):
        w=16 if packed>=4096 else 4
        b,n=divmod(packed%4096,64)
        if not 0<=b<=n<=56:
            return BAD
        score.append((w*p+b*S)//(w+n))
    return (16-a)*score[0]+a*score[1]


def load(native):
    pin=(HERE/"dayprob.json").read_bytes()
    check(sha256(pin).hexdigest()=="eb09058b5a94aff1f9704af2c01973bae0cf785b4c31f05f945b2ad43059f307")
    check(pin==(native/"manifest.json").read_bytes())
    item=json.loads(pin)["artifacts"]["dayprob"]
    check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
    keep=[]
    op=sealed_load(native/"dayprob.so",item,keep,{"dayprob":4})["dayprob"]
    return keep,op


def qualify(op):
    counts=[0,0]
    def test(*values):
        actual=op(*values)
        wanted=reference(*values)
        check(actual==wanted)
        counts[int(wanted==BAD)]+=1
    box=(0,1,2,56,57,63,64,65,3640,3641,4095,4096,4152,7736,8191,8192,BAD)
    for args in product((0,1,S//2,S-1,S,S+1,BAD),box,box,(0,1,15,16,17,BAD)):
        test(*args)
    for x in range(8192):
        test(31521,x,0,0)
        test(2525,4096,x,16)
    rng=random.Random(1209)
    def pair():
        m=rng.randrange(57)
        return 4096*rng.randrange(2)+64*rng.randrange(m+1)+m
    for _ in range(12000):
        test(rng.randrange(S+1),pair(),pair(),rng.randrange(17))
    return counts


def inputs(week,usable,positive,days,g,h,x,t):
    slot=(t%7)*24+h
    old_t,previous=week[slot]
    week[slot]=(t,x)
    age=t-days[g]
    days[g]=t
    current=old_t==t-7
    a=0 if age>=56 else usable[g]<<age
    b=0 if age>=56 else positive[g]<<age
    usable[g]=(a|current)&((1<<56)-1)
    positive[g]=(b|(current and abs(x-previous)>20))&((1<<56)-1)
    return usable[g],positive[g]


def summarize(bits,spec):
    if spec is None:
        return 0
    width,mass=spec
    mask=(1<<width)-1
    n=(bits[0]&mask).bit_count()
    b=(bits[1]&mask).bit_count()
    return 4096*(mass==16)+64*b+n


def words(table,batch,left,right):
    # Each hour may be absent for arbitrary intervals. Calendar day advances even across outages.
    week=[(-8,0)]*168
    usable,positive,days=[0]*48,[0]*48,[-56]*48
    for stamp,xs in batch:
        t=date.fromisoformat(stamp).toordinal()
        for h,g,x in xs:
            bits=inputs(week,usable,positive,days,g,h,x,t)
            yield table[g],summarize(bits,left),summarize(bits,right)


def compact(table,batch,choice,op):
    l,r,u=choice
    left,right=[CONFIG[NAMES.index(n)] for n in (l,r)]
    return [op(p,x,y,u) for p,x,y in words(table,batch,left,right)]


def fused(table,batch,choice):
    # For the same output denominator, compute both entries with a single traversal.
    l,r,u=choice
    left,right=[CONFIG[NAMES.index(n)] or (0,4) for n in (l,r)]
    mask1,mask2=(1<<left[0])-1,(1<<right[0])-1
    w1,w2=left[1],right[1]
    week=[(-8,0)]*168
    usable,positive,days=[0]*48,[0]*48,[-56]*48
    result=[]
    for stamp,xs in batch:
        t=date.fromisoformat(stamp).toordinal()
        for h,g,x in xs:
            slot=(t%7)*24+h
            old,prior=week[slot]
            week[slot]=(t,x)
            age=min(56,t-days[g])
            days[g]=t
            valid=old==t-7
            m=usable[g]=((usable[g]<<age)|valid)&((1<<56)-1)
            b=positive[g]=((positive[g]<<age)|(valid and abs(x-prior)>20))&((1<<56)-1)
            p=table[g]
            q1=(w1*p+S*(b&mask1).bit_count())//(w1+(m&mask1).bit_count())
            q2=(w2*p+S*(b&mask2).bit_count())//(w2+(m&mask2).bit_count())
            result.append((16-u)*q1+u*q2)
    return result


def synthetic(op):
    rng=random.Random(401)
    table=[rng.randrange(S+1) for _ in range(48)]
    batch=[]
    t=date(2016,2,10)
    for i in range(360):
        t+=timedelta(days=rng.choice((7,14,28,56,57,170)) if i%46==0 else 1)
        inputs=[(h,h+24*(t.weekday()>=5),rng.choice((0,20,21,1000000,rng.randrange(80))))
                for h in range(24) if rng.randrange(8)]
        batch.append((str(t),inputs))
    calls=0
    for i,(l,r) in enumerate(product(NAMES,NAMES)):
        route=(l,r,i%17)
        expected=use(table,batch,{"test":route})["test"]
        check(fused(table,batch,route)==expected==compact(table,batch,route,op))
        calls+=len(expected)
    return calls


def run(history,pre,test,native):
    keep,op=load(native)
    valid,bad=qualify(op)
    fixtures=synthetic(op)
    real=0
    expected=read("spring_score.json")
    scores={}
    for s,_,material in setup(history,pre,test):
        table,xs,layout,_=material
        original=use(table,xs,layout)
        scores[s]={}
        for name,route in layout.items():
            a=compact(table,xs,route,op)
            check(a==original[name]==fused(table,xs,route))
            check(fingerprint(a)==expected["sites"][s]["scores"][name]["hash"])
            scores[s][name]=fingerprint(a)
            real+=len(a)
    return dict(valid=valid,reject=bad,fixtures=fixtures,archived=real,
                total=real+fixtures+valid+bad,outputs=fingerprint(scores),prior=fingerprint(expected))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
