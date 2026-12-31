"""Deterministic manufactured counterexamples, exhaustive bank checks, no panel inputs."""
from pathlib import Path
import hashlib
import json
import math
import random
import struct
import sys
from fractions import Fraction as F
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_symbolic import Solver,image
from quantity_symbolic.field import Bank,LAST,BIN,BASE,START,SIZE,NBITS
from quantity_symbolic.exact import X,Y,A,O,parse,univar,unique_ratio,real_count,remove,deriv,Outside


def expanded(payload):
    b=Bank(payload)
    rows=[]
    upper=[]
    for geometric in (False,True):
        for prefix in (False,True):
            for n in range(1,LAST+1):
                p=b.entry(geometric,prefix,n)
                expected=[]
                for j in range(LAST):
                    if geometric:c=int(j<n if prefix else j==n-1)
                    else:c=int(j==0)*(n if prefix else 1)
                    expected.append(c)
                expected.append(0 if geometric else ((n-1)*n//2 if prefix else n-1))
                actual=[p.get((1,j,0),0) for j in range(LAST)]+[p.get((0,1,0),0)]
                assert actual==expected and len(p)==sum(x!=0 for x in expected)
                rows+=expected
    for n in range(BIN+1):
        width=max(1,n)
        for k in range(n+1):
            value=b.get(START[n]+min(k,n-k)*width,width)
            assert value==math.comb(n,k)
            upper.append(value)
    assert sum(w for _,w in b.access)==NBITS
    raw=struct.pack("<"+"h"*len(rows)+"i"*len(upper),*rows,*upper)
    assert len(raw)==35524
    return dict(rows=len(rows),binomial=len(upper),logical_bits=NBITS,payload_bytes=SIZE,
                expanded_bytes=len(raw),expanded_sha256=hashlib.sha256(raw).hexdigest(),
                packed_sha256=hashlib.sha256(payload).hexdigest())


def generated():
    rng=random.Random(9896)
    for n in list(range(1,33))+[63,64,65,71,127,128,129,288,1024,4096]:
        start=rng.randint(-33,33)
        step=rng.randrange(-7,8)
        values=[start+i*step for i in range(n)]
        for goal,y in [(f"b_{n}",values[-1]),(f"S_{n}",sum(values))]:
            yield "arithmetic",fr"等差数列\{{b_n\}},b_1={start},d={step},求{goal}",y
        yield "affine",f"解方程{n}x+({start})={n*step+start}",step
    for r in [2,3,-1,-2,-3,1]:
        for n in [1,2,3,6,12,19]:
            a=rng.randint(1,5)
            vals=[a*r**i for i in range(n)]
            for goal,y in [(f"a_{n}",vals[-1]),(f"S_{n}",sum(vals))]:
                yield "geometric",f"等比数列中,a_1={a},a_2={a*r},求{goal}",y
    for n in range(2,15):
        for k in range(n+1):
            p=rng.randrange(1,6)
            expected=math.comb(n,k)*p**k*(-1)**(n-k)
            yield "expanded",fr"({p}x-y)^{{{n}}}的展开式中x^{{{k}}}y^{{{n-k}}}的系数为",expected
    for m in range(2,10):
        yield "inverse",f"(x+a)^{m}的展开式中x^{m-1}的系数为{m*13},则a=",13
        yield "finite",fr"集合M=\{{0,1,2,3,4,6,8\}},N=\{{x\mid0<x<{m}\}},则M\cap N中元素的个数为",sum(0<v<m for v in [0,1,2,3,4,6,8])
    yield "laurent",r"(3x^4+\frac{2}{x})^5的展开式中常数项是",240
    yield "radical",r"(x+\sqrt{x})^8的展开式中x^6的系数是",70
    yield "ratio",r"等差数列中,a_1\neq0,a_2=2a_1,则\frac{S_5}{S_4}=",F(3,2)
    yield "real",r"集合C=\{(x,y)\mid x^2+y^2=2\},D=\{(x,y)\mid y=x\},则C\cap D中元素的个数为",2
    yield "grid",r"集合M=\{(x,y)\mid x^2+y^2\leqslant 5,x\in Z,y\in Z\},则M中元素的个数为",21
    yield "multiset",r"集合P=\{2,2,4,8\},Q=\{2,4,4,5\},则P\cap Q的子集共有",4
    yield "nonreal",r"解方程(x-13)(x^2+1)=0",13
    yield "repeated",r"解方程(x-17)^4=0",17
    yield "unscaled",r"等差数列中,a_1+a_9=20,则S_9=",90
    for t in (r"\frac{1}{0}","x=x","x=x+1","2x2=4",r"解方程x^2=4",r"解方程x^2+1=0",
              r"解方程x^3=2",r"解方程x/x=1",r"解方程(x-4)^2/(x-4)=0",r"0^0",
              "1/2x=4","1+2/0","1234567890123456789","10^99","(2+3","2+3)","2²",
              "x + 5 = 9, x = 4","4+5 6","等差数列中,a_3=9,求a_1",
              "等差数列中,a_1=8,a_1=9,求a_3","等差数列中,a_1=3,d=1,求a_0",
              "等比数列中,a_1=1,a_3=4,求a_2","等比数列中,a_1=2,a_2=0,求a_5",
              r"等差数列中,a_1=0,d=0,求\frac{S_2}{S_1}",
              r"集合A=\{1,2\},B=\{1,3\},则A\cap B与A的元素个数之和为",
              "袋中有5枚硬币，连续取3枚，概率是多少？",r"未知数列中a_1=5，求a_3",
              "2+3;辅助","1//2","",None,False,["1"],r"\unknown{2}",r"2+3=4",
              r"等差数列中,a_1=5,d=2,求a_99999","("*800+"3"+")"*800):
        yield "reject",t,None


def main():
    assert __debug__
    raw=image()
    report=expanded(raw)
    b=Bank(raw)
    d=Bank()
    for n in range(1,4097):
        for p in (True,False):assert b.entry(False,p,n)==d.entry(False,p,n)
    report["all_arithmetic_extensions"]=8192
    w=Solver(raw)
    formula=Solver()
    counts=Counter()
    for j,(kind,t,expected) in enumerate(generated()):
        actual=w.trace(t)
        assert actual==formula.trace(t),("direct",j,kind)
        target=None if expected is None else str(F(expected))
        assert actual[0]==target,(j,kind,actual,target)
        counts[kind]+=1
    report["tests"]=dict(counts)
    report["n"]=sum(counts.values())
    samples=[("等差数列中,a_1=3,d=2,求a_5",4*37+1),
             ("等比数列中,a_1=2,a_2=6,求a_5",4*37+25),
             ("(x+1)^6的展开式中x^2的系数为",START[6]+12)]
    for task,i in samples:
        original=w.answer(task)
        edited=bytearray(raw)
        edited[i//8]^=1<<(i%8)
        child=Solver(bytes(edited))
        assert original is not None and child.answer(task) not in (original,None)
        assert w.answer(task)==original
        edited[i//8]^=1<<(i%8)
        assert bytes(edited)==raw and Solver(bytes(edited)).answer(task)==original
    for bad in [raw[:-1],raw+b'x',raw[:-1]+b'\xff']:
        try:Solver(bad)
        except Outside:continue
        raise AssertionError
    report.update(atomic_edits_and_rollback=len(samples),invalid_payloads=3)
    return report

if __name__=="__main__":
    print(json.dumps(main(),indent=2,sort_keys=True))
