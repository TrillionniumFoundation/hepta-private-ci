"""Same cursor and same field compiler, changing only the frozen terminal sign provider."""
from functools import lru_cache
from pathlib import Path
from contextlib import contextmanager
from fractions import Fraction as F
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r4_verify as check
import r5_direct as d
import r5_live as live

class Ewma:
    def __init__(self,alpha):
        A=F(float(alpha))*r.Q
        assert A.denominator==1 and r.Q//2<A<r.Q*9//10
        self.a=int(A)
    def back(self,w,s):
        k,b=w
        return r.trunc(k*self.a),b+r.trunc(k*(2*s-1)*(r.Q-self.a))
    @staticmethod
    def decide(w):
        k,b=w;t=k+(r.D>>24)
        return (b>t)-(b< -t)
    @lru_cache(1)
    def boxes(self):
        a=[(r.D,0)]
        for j in range(16):a=[self.back(w,s)for s in (0,1)for w in a]
        v=[self.decide(w)for w in a]
        assert all(i==-j for i,j in zip(v,v[::-1]))
        return v,{i:w for i,w in enumerate(a)if not v[i]}

@contextmanager
def swap(sign):
    # Standalone, single-threaded proof path. No code on disk is rewritten.
    original=r.boxes,r.back,r.decide
    try:
        if sign is not None:r.boxes,r.back,r.decide=sign.boxes,sign.back,sign.decide
        yield
    finally:r.boxes,r.back,r.decide=original

def edits(w):
    return {((c,k),(q,z))for c in range(49)for k in range(4)for q in range(17)for z in range(16)
            if (w[2*((4*c+k)*17+q)+(z>>3)]>>(z&7))&1}
def score(a):
    lo,hi=a['old']
    x,y=a['net']
    return dict(**check.score(a),absolute=check.out((lo+x,hi+y)))
def run(alpha):
    FROZEN=live.load();E0=edits(FROZEN)
    EWM=Ewma(alpha) if alpha else None
    with swap(EWM):
        X=[d.cells(r.LAWS[i])for i in d.MODES]
        E,W=d.field(X)
        assert E==edits(W)
        if not alpha:assert (W,E)==(FROZEN,E0)
        results={}
        for j,law in enumerate(r.LAWS):
            if j in d.MODES:
                part=X[d.MODES.index(j)][:3];extra=d.refinements(law)
                def eval_(gate):return r.refined(part,extra,gate)
            else:
                raw=r.certificate(law)
                def eval_(gate):return r.degree(law,raw,gate)
            a,b=eval_(E),eval_(E0)
            results[law[0]]=dict(rewrite=score(a),shared=score(b))
        return dict(alpha=alpha,ambiguous=len(r.boxes()[1]),field_sha256=hashlib.sha256(W).hexdigest(),
                    field_popcount=len(E),bit_changes=len(E0^E),results=results),W
def main():
    # prior_ewma uses only the first boundary EWMA. Its neutral table row is identical.
    alpha=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    records={}
    for name,a in [('ewma',alpha),('hcsn',None)]:
        records[name],W=run(a)
        if a:
            path=HERE/'r5_ewma_weights.json'
            if '--write' in sys.argv:path.open('xb').write(d.field_text(W))
            assert path.read_bytes()==d.field_text(W)
    return records
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
