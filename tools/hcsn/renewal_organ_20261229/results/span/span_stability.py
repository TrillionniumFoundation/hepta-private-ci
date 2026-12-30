"""Conservative synchrony certificate without enumerating control times."""
from pathlib import Path
import sys,math,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_no_notice import *
U=F(1,1<<24)
# Per-row disagreement either from a common incoming b or from ready=.5.
B_RADIUS=F(1,100000)
R_RADIUS=F(1,10000)
def matrix(hold,pos,j):
    a=I
    for k in range(5):
        a=after(pos if k==j and k<4 else hold,a)
    return a
def bound(mq,width,layers,mats):
    rows=mq.rows(width,layers)
    k=F(float(np.float32(layers**-.5)))
    w=tuple(F(float(x))*k for x in rows['output'])
    mass=sum(map(abs,w))
    db=mats[4][0]
    assert all(x[0]==db for x in mats)
    def response(a,b):
        d,g,c,t,u=a
        return 6*(d*b+g/2+c-F(3,8))
    lo=hi=0
    for b in (F(0),BOX):
        z=response(mats[4],b)
        constant=z*sum(w)
        left=right=constant
        for i in range(40):
            # Real arithmetic is affine with shared b, independent of earlier dwell duration.
            e=(response(mats[i//10],b)-z)*w[i]-int(mq.COST[i%10])
            left+=min(e,F(0));right+=max(e,F(0))
        lo=min(left,lo);hi=max(right,hi)
    common=max(abs(lo),abs(hi))
    skew=6*(db*B_RADIUS+max(a[1]for a in mats)*R_RADIUS)*mass
    evolution=(6*EPS+8*U)*mass
    reduction=42*U/(1-42*U)*mass*4
    total=common+skew+evolution+reduction
    assert total<F(1,2),tuple(map(float,(common,skew,evolution,reduction)))
    return dict(common=float(common),skew=float(skew),evolution=float(evolution),
                reduction=float(reduction),total=float(total),
                total_exact=str(total),mass=float(mass))
def run(root):
    core,mq=attach(root)
    hold,pos,_,ops=init(core)
    mats=[matrix(hold,pos,j)for j in range(5)]
    common=coeffs(core,ACTUAL)
    d,g,c,a,f=common
    assert min(common)>=0 and c+(d+g)*BOX+3*U<BOX and f+a*BOX+2*U<BOX
    assert abs(a/2+f-F(1,2))+2*U <= (1-a)*R_RADIUS
    ready_invariant=(abs(a/2+f-F(1,2))+2*U)/(1-a)
    readout={w:bound(mq,w,d,mats)for w,d in ((1024,24),(2048,30),(2560,38))}
    # Verify every actual sign-pair drive in this implementation against
    # the two pinned calibrated maps, allowing an inert off-rate coupling.
    seen={}
    for width,layers in ((1024,24),(2048,30),(2560,38)):
        a,_=drive_matrix(mq,width,layers)
        _,pre=histories(mq,a,width)
        for v in np.unique(pre):
            actual=coeffs(core,float(v))
            target=pos if v>0 else hold
            err=max(abs(x-y)for x,y in zip(actual,target))
            assert err<F(1,1<<80)
            seen[str(float(v))]=float(err)
    for x,g,c,y,r in (hold,pos):
        # Includes up to three coefficient perturbations per row, each below 2^-80.
        delta=4*F(1,1<<80)
        assert max(x+g,y)*EPS+3*U+delta<EPS
        assert max(c+(x+g)*BOX,r+y*BOX)+3*U+delta<BOX
    return dict(fields=readout,drives=seen,b_radius=float(B_RADIUS),
                ready_radius=float(R_RADIUS),ready_invariant=float(ready_invariant),
                common=[str(k)for k in common],source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,separators=(',',':')))
