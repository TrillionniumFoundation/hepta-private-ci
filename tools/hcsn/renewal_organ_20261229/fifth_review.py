"""Recheck the four released aggregate counts by brute-force inversion.
No identity, labelled or unlabelled record, or prediction is used."""
from math import comb
from hashlib import sha256
from pathlib import Path
import sys,json
def check(v):
    if not v:raise ValueError('certificate')
def run(p):
    raw=p.read_bytes()
    m=json.loads(raw)
    d=m['decision']
    a=0
    bad=0
    result=[]
    for N,c in zip((768,384,192,192),d['cells'],strict=True):
        n,e=c['n'],c['e']
        u=N-n
        den=comb(N,n)
        # Equivalent order of drawing defects rather than calibration IDs.
        def keep(T):
            num=sum(comb(n,i)*comb(u,T-i)for i in range(e+1))
            return 80*num>comb(N,T)
        flags=[keep(t)for t in range(e,e+u+1)]
        r=sum(flags)-1
        check(all(f==(i<=r)for i,f in enumerate(flags))and r==c['R'])
        check(den==int(c['witness']['denominator'])and c['u']==u and c['size']==N)
        yes=u>0 and 20*r<=u
        check(yes==c['accept'])
        if yes:
            a+=u
            bad+=r
        result.append([N,n,e,u,r,yes])
    check(sum(v[1]for v in result)==768 and a==d['accepted_count']==m['entries'])
    check(bad==d['accepted_error_upper'] and 20*bad<=a)
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),input=sha256(raw).hexdigest(),
                cells=result,all_candidates=sum(t[3]+1 for t in result),entries=a,upper=bad)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
