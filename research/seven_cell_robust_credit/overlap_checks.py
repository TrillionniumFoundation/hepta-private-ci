"""Independent exact DP over shared outcomes and rounding comparisons against unrounded products."""
from fractions import Fraction
import json
from math import comb,isqrt
from pathlib import Path
import random
import sys
from overlap import BAD,GRID,LOCK,Q,WORD,Overlap,Program,lower_root
from sense_prepare import HERE,check,digest


def stopping(n,rule):
    # After each block both observations have matured. Each block is +/-512 twice, unit=2048.
    active = {0:1}
    hit = 0
    for h in range(1,n+1):
        nxt = {}
        hit *= 2
        for old,count in active.items():
            for w in (old,old+1):
                x = 5**w*3**(h-w)
                cross = x*x>=20*(16**h) if rule=="naive" else x>=40*(4**h)
                if cross:
                    hit += count
                else:
                    nxt[w] = nxt.get(w,0)+count
        active = nxt
        check(hit+sum(active.values())==1<<h,"mass")
    final = 0
    for w in range(n+1):
        x = Fraction(5,4)**w*Fraction(3,4)**(n-w)
        if (x*x>=20 if rule=="naive" else x>=40):
            final += comb(n,w)
    check(final<=hit,"at least terminal")
    return dict(blocks=n,at_end=final,ever=hit,paths=1<<n)


def reference(m,q,x):
    n = m*(q+x)//q
    e = 0
    while n<WORD:
        n *= 2
        e -= 1
    while n>=WORD*2:
        n //= 2
        e += 1
    return n*4+e+2


def verify(program):
    cases = 0
    for x in range(-1088,1089):
        for q in (*Q,2049,65535):
            for m in (WORD,WORD+1,WORD*3//2,2*WORD-2,2*WORD-1):
                check(program.step(m,q,x+1088)==reference(m,q,x),"edge")
                cases += 1
    bad = [(WORD-1,2048,0),(WORD*2,2048,0),(WORD,2047,1),
           (WORD,65537,1),(WORD,65536,2177),(BAD,BAD,BAD)]
    for inputs in bad:
        check(program.step(*inputs)==BAD,"invalid parameters")
    seed = random.Random(27061)
    root_cases = 0
    for e in range(-120,201):
        for m in (WORD,2*WORD-1,seed.randrange(WORD,2*WORD)):
            cap = seed.randrange(1,1<<39)
            exact = isqrt(int(Fraction(m*GRID**2,WORD)*Fraction(2)**e))
            check(lower_root(m,e,cap)==min(cap,exact),"root")
            root_cases += 1
    # Exact products for long runs. Check all cells at regularly spaced prefixes and at the end.
    traces = {}
    for name,values in [
        ("losses",[-1088]*2000),("wins",[1088]*2000),
        ("reversal",[1088]*1000+[-1088]*1000),
        ("ties",[0]*2000),("noise",[seed.randrange(-1088,1089) for _ in range(2000)])
    ]:
        account = Overlap(program,40)
        products = [1]*len(Q)
        for i,d in enumerate(values,1):
            account.update(d)
            for k,q in enumerate(Q):
                products[k] *= q+d
            if i%100:
                continue
            total = 0
            for (m,e),q,p in zip(account.cells,Q,products,strict=True):
                exact = Fraction(p,q**i)
                estimate = Fraction(m,WORD)*Fraction(2)**e
                check(exact*(1-Fraction(5*i,WORD))<=estimate<=exact,"rounding interval")
                total += isqrt(int(GRID**2*exact))
            check(account.score<=min(account.line,total),"never round up")
        traces[name] = account.result()
    experiments = {rule:stopping(64,rule) for rule in ("naive","interleaved")}
    check(experiments["naive"]["ever"]*20>2**64>experiments["interleaved"]["ever"]*20,"error level")
    return dict(code=digest(Path(__file__)),library=digest(HERE/"overlap.py"),kernel=LOCK,
                shared=experiments,traces=traces,steps=cases,roots=root_cases,rejected=len(bad))


if __name__=="__main__":
    api = Program(Path(sys.argv[1]))
    try:
        print(json.dumps(verify(api),indent=2,sort_keys=True))
    finally:
        api.close()
