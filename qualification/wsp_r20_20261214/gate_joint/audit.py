"""Joint exclusion and a constructive counterexample to unguarded hourly exclusion."""
from row import *
def central(c):
    y=c.a.y[c.tst & (c.a.y>=0)]
    counts=np.bincount(y,minlength=7)[2:5].tolist()
    assert counts==[53,75,52] and len(y)==226
    # e <= sum_{k=0}^6 1/k! + (1/7!)/(1-1/8) < 2.72
    from math import factorial
    E=F(272,100)
    assert sum(F(1,factorial(j)) for j in range(7))+F(8,7*factorial(7))<E
    ub=F(1)
    for n in counts:ub*=F(n,6*sum(counts))**n
    assert ub**4*E**(9*len(y))<1
    return counts
def audit(root):
    d,c,z=setup(root)
    counts=central(c)
    b=bands(c,d)
    out={}
    with tempfile.TemporaryDirectory() as tmp:
        lib=library(tmp,True)
        for n in ['parent','source','keep8','keep8_adam_pair','quarter','eighth']:
            row={}
            special=b if n=='parent' else None
            for m,mode in enumerate(POLICIES):
                D,f=prepare(d,z[n],m)
                for w in (40,4):
                    use_guard=w==4 and m==1 and n in ('parent','source')
                    t,s=run(lib,D,f,m,0,w,special,use_guard)
                    assert t[-1]==0
                    row[mode+('_day' if w==40 else '_hour')]=dict(guard=use_guard,nodes=t)
                    print(n,mode,w,t,s[:3] if t[-1] else '',file=sys.stderr,flush=True)
            out[n]=row
    return dict(labels=counts,axes=['visited','parameters_or_NLL','missing','sides','cash','NDU','unresolved'],proof=out)
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(audit(Path(sys.argv[1])),indent=1,allow_nan=False))
