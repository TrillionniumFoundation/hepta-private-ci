"""Auditable finite-horizon enclosures. Only reads pinned statistical functions."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from exact import first_passage, probability, step

HERE = Path(__file__).resolve().parent
N = (20,24,40,256,1024,4096)
D = (0,2,5,10,20)
UNIT = 1 << 63
PIN = '264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original(repo):
    src = Path(repo)/'scripts/dev_clustered_usefulness.py'
    assert sha(src.read_bytes()) == PIN
    spec = importlib.util.spec_from_file_location('original_stats',src)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    assert m.FIXED_BETS == tuple(F(1,2**i) for i in range(1,8))
    assert m.MIXTURE_ACCOUNTS == 8 and m.MAX_CLUSTERS == 4096
    assert m.MixtureTerms.__dataclass_fields__['minimum_clusters'].default == 20
    cases = 0
    for n in range(4096):
        for k in sorted({0,n//2,(n+1)//2,3*n//4,n}):
            bet = m.predictable_mixture_bet(n,2*k-n)
            assert 1+bet == F(step(n,k,1),1<<(n+1).bit_length())
            assert 1-bet == F(step(n,k,-1),1<<(n+1).bit_length())
            cases += 1
    return cases


def mix(n,row,p,grid):
    # Horner evaluation of sum_k row[k] * p^k * (1-p)^(n-k).
    a,b = p.numerator,p.denominator-p.numerator
    r,power = 0,1
    for z in reversed(row):
        r = r*a+z*power
        power *= b
    x = F(r*pow(b,n+1-len(row)),p.denominator**n)
    return 1-(x*(1<<n)/UNIT if grid else x)


def errors(steps,p):
    # Each omitted fair-coin mass unit is charged at an upper bound on the
    # endpoint likelihood ratio, increasing in the number of positives.
    a,b,d = 2*p.numerator,2*(p.denominator-p.numerator),p.denominator
    prev,num,den,total = 0,1,1,0
    out = {}
    for n,k,err in steps:
        diff = k-prev
        if diff<=0:
            num = num//(a**(-diff))*b**(1-diff)
        else:
            num = num//(b**(diff-1))*a**diff
        prev = k
        den *= d
        total += err*((num+den-1)//den)
        if n in N:
            assert num==a**k*b**(n-k)
            out[n] = F(total,UNIT)
    return out


def parse(sources):
    mass,rows = {},[]
    for lines in sources:
        for line in lines.splitlines():
            if line.startswith(b'E '):
                rows.append(list(map(int,line[2:].split())))
                continue
            n,m,*values = line.split()
            n,m = int(n),int(m)
            assert len(values)<=n+1 and m not in mass.get(n,{})
            mass.setdefault(n,{})[m] = [int(x,16) for x in values]
            assert sum(mass[n][m]) <= (UNIT if m>=3 else 1<<n)
    assert sorted(mass)==list(N) and all(sorted(g)==list(range(5)) for g in mass.values())
    assert len(rows)==4096 and all(r[0]==i for i,r in enumerate(rows,1))
    return mass,rows


def decimal(x,up=False,digits=16):
    k,r = divmod(x.numerator*10**digits,x.denominator)
    a,b = divmod(k+int(up and r>0),10**digits)
    return f'{a}.{b:0{digits}d}'


def bracket(a,b):
    assert 0<=a<=b<=1
    return [decimal(a),decimal(b,True)]


def precise(x):
    return [hex(x.numerator),hex(x.denominator)]


def certify():
    # Lower Taylor sums certify the only exponential constants in the proof.
    for u,bound in [(F(128,25),167),(F(87,5),1<<25)]:
        term = s = F(1)
        for j in range(1,80):
            term = term*u/j
            s += term
        assert s>bound


def results(mass,rows,short):
    certify()
    out = []
    for d in D:
        p = F(100+d,200)
        eps = errors(rows,p)
        for n in N:
            raw = [mix(n,mass[n][i],p,i>=3) for i in range(5)]
            low,high,base,relaxed,strict = raw
            assert 0<=base<=low<=high<=1 and base<=relaxed<=1
            hi = min(high,base+F(167,166)*(relaxed-base),F(1,40) if d==0 else F(1))
            lo = max(low,strict-eps[n]-F((n-1).bit_length()-4,2**25))
            row = dict(steps=n,mean_percent=d,fixed=bracket(base,base),
                       paths=bracket(low,high),combined=bracket(lo,hi),
                       strict_roundoff_upper=decimal(eps[n],True))
            if n<=40:
                truth = probability(short,n,p)
                assert lo<=truth<=hi
                lo = hi = truth
                row['exact_ratio_hex'] = precise(truth)
            row.update(hit=bracket(lo,hi),miss_36=[decimal(1-hi,False,36),decimal(1-lo,True,36)])
            out.append(row)
    return out


def assemble(data,repo):
    short = first_passage()
    second = first_passage(split=18)
    assert short['counts']==second['counts']
    mass,rows = parse(data.values())
    return dict(chain_sha256=PIN,bet_comparisons=original(repo),grid_ratio=[1025,1024],
                raw_sha256={k:sha(b) for k,b in data.items()},
                short_exact=short,short_alternate_visited=second['visited'],
                bounds=results(mass,rows,short))


def build(repo):
    with tempfile.TemporaryDirectory() as td:
        exe = Path(td)/'v2grid'
        subprocess.run(['g++','-O3','-Wall','-std=c++17',str(HERE/'grid.cpp'),
                        '-o',str(exe),'-lgmpxx','-lgmp'],check=True)
        data = {k:subprocess.check_output([str(exe),k]) for k in ('envelope','relaxed','strict')}
        return assemble(data,repo)


if __name__=='__main__':
    print(json.dumps(build(sys.argv[1]),sort_keys=True,indent=2))
