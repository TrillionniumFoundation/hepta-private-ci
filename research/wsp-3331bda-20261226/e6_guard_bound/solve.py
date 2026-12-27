"""Invert a fixed mixture of nonnegative tests. The final decisions use integers."""
import json, math, hashlib, sys
from pathlib import Path
from fractions import Fraction
from collections import Counter
N=2048
SCALE=10**14
LEVEL=3600
GRID=range(17)
SOURCES=[f'd_{panel}_{law}.json' for panel in ['plain','stress'] for law in ['guard','learned','independent']]
def pin(raw):return hashlib.sha256(raw).hexdigest()
def integer_test(hist,m):
    if m==0:return True
    assert type(m) is int and m>0
    # D = 2^16 m is common to all mixture terms.
    den=m<<16
    num=0
    target=len(GRID)*LEVEL*den**N
    for j in GRID:
        pieces=[pow(den+((x-m)<<(16-j)),count) for x,count in hist.items()]
        while len(pieces)>1:
            pieces=[a*b for a,b in zip(pieces[::2],pieces[1::2])]+(pieces[-1:] if len(pieces)%2 else [])
        num+=pieces[0]
        if num>=target:return True
    return num>=target
def hint(hist,m):
    vals=[]
    for j in GRID:
        if j==0 and 0 in hist:continue
        vals.append(math.fsum(n*math.log1p(((x-m)/m)*2.**(-j))
            if (j or x*10>m) else n*math.log(x/m) for x,n in hist.items()))
    if not vals:return False
    best=max(vals)
    return best+math.log(math.fsum(math.exp(v-best) for v in vals))>=math.log(LEVEL*len(GRID))
def solve(data):
    assert len(data)==N and all(type(x) is int and x>=0 for x in data)
    hist=Counter(data)
    lo=0
    hi=max(data)+1
    while hi-lo>1:
        m=(hi+lo)//2
        if hint(hist,m):lo=m
        else:hi=m
    # Numerical hints have no power to accept or reject.
    if not integer_test(hist,lo) or integer_test(hist,hi):
        lo,hi=0,max(data)+1
        while hi-lo>1:
            m=(hi+lo)//2
            if integer_test(hist,m):lo=m
            else:hi=m
    assert integer_test(hist,lo) and not integer_test(hist,lo+1)
    return dict(grid=lo,positive=N-hist.get(0,0),total=sum(data),n=N)
def read_rows(raw):
    rows=json.loads(raw)
    assert isinstance(rows,list) and len(rows)==N
    for row in rows:
        assert type(row) is list and len(row)==2
        d,c=row
        assert type(d)==type(c)==int and 0<=d<=6*10**12 and 0<=c<=2*10**12
    return rows
def run(path):
    out={}
    for source in SOURCES:
        raw=(path/source).read_bytes()
        rows=read_rows(raw)
        d=solve([a*100 for a,b in rows])
        c=solve([b*100 for a,b in rows])
        z=solve([a+100*b for a,b in rows])
        best=max(Fraction(z['grid'],SCALE),Fraction(c['grid']*100+d['grid'],100*SCALE))
        out[source]=dict(pin=pin(raw),calls=d,mean=c,joint=z,lower=str(best))
        print(source,float(best),flush=True)
    return dict(scale=SCALE,alpha='1/200',source=pin(Path(__file__).read_bytes()),
        protocol=pin(Path('PROTOCOL.zh.md').read_bytes()),groups=out)
if __name__=='__main__':
    assert __debug__
    result=run(Path(sys.argv[1]))
    with Path('bounds.json').open('x') as f:
        f.write(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
