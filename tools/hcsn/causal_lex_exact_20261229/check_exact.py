"""Unreduced integer checks, measured boundary behaviours, immutable forecasts."""
import sys
from collections import Counter
from fractions import Fraction
from itertools import product
from math import prod,log
from random import Random
from exact import (Q,MAX,HERE,PIN,GAIN,Kernel,reference,nll,forecast,frame,decode,check,
                   argparse,struct,sha256,json,Path)
sys.path.insert(0,str(HERE.parent/'causal_lexical_20261229'))
import runtime as old
import numpy as np


def reject(f,*args):
    try:
        f(*args)
    except ValueError:
        return
    raise AssertionError('expected ValueError')


def expanded(mass,rows):
    """Direct sum over contribution paths, not the HIA limb or Python recurrence."""
    gains=[g for g,c,n in rows]
    factors=[g+n for g,c,n in rows]
    num=mass*prod(gains)
    for j,(g,c,n) in enumerate(rows):
        num+=Q*prod(factors[:j])*c*prod(gains[j+1:])
    return num,Q*prod(factors)


def integer_cases(op):
    checked=0
    max_size=0
    fused=sha256()
    def run(m,levels):
        nonlocal checked,max_size
        x=op(m,levels)
        check(x==reference(m,levels)==expanded(m,levels),'unreduced integers')
        num,den=x
        check(0<num<den<2**109,'range')
        fused.update(num.to_bytes(14,'little')+den.to_bytes(14,'little'))
        checked+=1
        max_size=max(max_size,den.bit_length())
    for mass in (1,2**28-1,2**28,2**28+1,MAX-1,MAX):
        for k in range(6):
            run(mass,[(1,0,0)]*k)
            run(mass,[(1,0,4096)]*k)
            run(mass,[(256,4096,4096)]*k)
            run(mass,[(256,0,0)]*k)
    for pattern in product([(256,4096,4096),(1,0,4096),(1,0,0),(256,1,1)],repeat=5):
        run(MAX,pattern)
        run(1,pattern)
    for n in range(4097):
        run(1+((n*123456789)%MAX),[(1+n%256,n//2,n)]*5)
    rng=Random(74314)
    for _ in range(10000):
        k=rng.randrange(6)
        rows=[]
        for i in range(k):
            n=rng.randrange(4097)
            rows.append((rng.randint(1,256),rng.randint(0,n),n))
        run(rng.randint(1,MAX),rows)
    top=op(MAX,[(256,4096,4096)]*5)
    check(top[1]==Q*4352**5,'maximum denominator')
    tiny=op(MAX,[(1,4096,4096)]*5)
    check(tiny[1]-tiny[0]==255 and tiny[0]/tiny[1]==1. and nll(*tiny)>0,'log complement')
    return dict(cases=checked,bit_peak=max_size,maximum=[str(x) for x in top],
                near_one_nll=nll(*tiny),digest=fused.hexdigest())


def negatives(op):
    base=(3,2,7)
    invalid=[]
    for m in (0,MAX+1,Q,2**64-1):
        invalid.append((m,[base]*5))
    for j in range(5):
        for bad in ((0,2,7),(257,2,7),(2**64-1,2,7),(1,8,7),(1,1,0),
                    (1,0,4097),(256,4097,4097),(1,2**64-1,2**64-1)):
            rows=[base]*5
            rows[j]=bad
            invalid.append((MAX,rows))
    for m,rows in invalid:
        payload=struct.pack('<16Q',m,*[x for row in rows for x in row])
        rc,answer=op.raw(payload)
        check(rc==1 and answer==b'?'*64,'invalid native response')
    host=invalid+[(False,[]),(-1,[]),(1.,[]),(1,[(1,True,1)]),(2,[(1,.5,1)]),
                  (1,[(1,-1,1)]),(1,[(1,0,-1)]),(1,[(1,1)]),(1,[base]*6)]
    for args in host:
        reject(op,*args)
        reject(reference,*args)
    reject(decode,struct.pack('<8Q',1<<28,0,0,0,0,1<<20,0,0))
    reject(decode,bytes(64))
    reject(nll,0,Q)
    return dict(native=len(invalid),python_per_entry=len(host),decoder_and_log=3)


def grouping(op):
    rng=Random(59148)
    cases=0
    h=old.Head()
    for trial in range(128):
        # A strict, normalized CDF, including highly imbalanced rows.
        u=np.array(sorted(rng.sample(range(1,Q),255))+[Q],dtype='<u8')
        ctx=rng.randbytes(1+trial%5)
        for _ in range(8):
            h.learned(ctx,rng.randrange(256))
        snap=forecast(h,u,ctx)
        nums,den=snap.all(op)
        check(sum(nums)==den,'normalization')
        y=rng.randrange(256)
        before=snap.target(y,op)
        h.learned(ctx,y)
        check(snap.target(y,op)==before and forecast(h,u,ctx).target(y,op)!=before,'snapshot isolation')
        for value in range(256):
            levels=tuple((g,row[value],n) for g,row,n in snap.levels)
            check((nums[value],den)==expanded(snap.masses[value],levels),'target')
        cases+=256
    reject(forecast,h,np.zeros(256,dtype='<u8'),b'b')
    reject(forecast,h,u,b'')
    reject(snap.target,256,op)
    reject(snap.target,False,op)
    return dict(classes=cases,normalized=cases//256,snapshots=cases//256,invalid=4)


def extremes(folder,op):
    original=json.loads((HERE.parent/'causal_lex_audit_20261229/readout.json').read_bytes())
    rounded=old.Kernel()
    report={}
    for size in old.SIZES:
        f,table=old.load_table(folder,size)
        sample=original['tables'][size]['rare']
        h=old.Head()
        h.support(bytes(4092))
        for j in range(1,5):
            h.learned(bytes(j),0)
        ctx=bytes(5)
        row=table[int(f.encode(ctx)[-1])]
        frozen=forecast(h,row,ctx)
        y=sample['target']
        counts=[(g,x[y],n) for g,x,n in frozen.levels]
        check(counts==list(zip(GAIN,[0]*5,sample['counts'])),'history')
        num,den=frozen.target(y,op)
        nums,common=frozen.all(op)
        check((num,den)==expanded(frozen.masses[y],counts)==(nums[y],common),'direct')
        p=Fraction(frozen.masses[y],Q)
        for g,c,n in counts:
            p=(g*p+c)/(g+n)
        check(Fraction(num,den)==p,'rational')
        quantized=int(old.mass(h.emit(row,ctx,rounded))[y])
        check(quantized==1,'prior contrast')
        exact_loss=nll(num,den)
        ideal=sample['ideal_units']/Q
        gap=abs(exact_loss+log(ideal))
        check(gap<1.56e-7,'prior')
        report[size]=dict(byte=y,prior=frozen.masses[y],num=str(num),den=str(den),
                          units=num*Q/den,q48_loss=log(Q),exact_loss=exact_loss,
                          q48_log_error=abs(log(Q)+log(ideal)),remaining_log_error=gap)
    return report


def run(folder):
    k=Kernel()
    result=dict(source=PIN,native=k.identity,integers=integer_cases(k),invalid=negatives(k),
                distributions=grouping(k),rare=extremes(folder,k))
    result['calls']=k.calls
    return result


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('tables',type=Path)
    args.add_argument('--out',type=Path)
    opts=args.parse_args()
    data=run(opts.tables)
    if opts.out:
        with opts.out.open('x') as f:
            json.dump(data,f,indent=2)
    else:
        check(data==json.loads((HERE/'checks.json').read_bytes()),'report')
    print(data)
