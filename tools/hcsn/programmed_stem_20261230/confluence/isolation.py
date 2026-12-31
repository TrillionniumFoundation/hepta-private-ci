"""A conditional bound in real arithmetic with stored F32 values treated as reals."""
from pathlib import Path
import sys,json,math,tempfile
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from forward import D,h,L,W,C,S,ETA,sources,read
def bound(store,path,m):
    t=read(store,path,m)
    norm=math.sqrt(12/W+1e-6)
    worst=-1e6;rho=0.;l1=0.;peak=0.;unread=0
    # Cover all signs on seven code coordinates and all *other* legal or illegal five-bit tags.
    for i in range(L):
        k=f'blocks.{i}.'
        a=t[k+'out.weight'].astype('f8')
        assert not a[:32].any() and not t[k+'out.bias'].any()
        rows=abs(a).sum(1)
        l1=max(l1,rows[S].max())
        rho=max(rho,np.linalg.norm(rows))
        unread+=np.count_nonzero(a[60:])
        w=t[k+'gate.weight'].astype('f8')
        b=t[k+'gate.bias'].astype('f8')
        assert np.count_nonzero(w)==np.count_nonzero(w[:,12:17])+np.count_nonzero(w[:,20:27])==12*W
        tags=np.array([[1 if (j>>u)&1 else -1 for u in range(5)] for j in range(32) if j!=i],float)
        high=(w[:,12:17]@tags.T).max(1)+abs(w[:,20:27]).sum(1)
        peak=max(peak,float((abs(w).sum(1)/norm).max()))
        worst=max(worst,float((np.maximum(high,0)/norm+b).max()))
    # Round all constants outward with spare margins. Conditional on the standard [0,1] invariant.
    assert worst < -23.14 and l1<3.16 and rho<15 and peak<105
    cap=math.exp(-23.14)
    scale=3.75/math.sqrt(L)
    off=L*3.16*cap*scale/ETA
    leakage=L*15*cap*scale
    shift=105*leakage**2/24
    return dict(conditional='exact real arithmetic on the decoded F32 values, b and a in [0,1]',
        score_off_upper=off,wrong_gate_logit=worst,wrong_gate_upper=cap,guarded_norm=leakage,
        layer_l1_max=float(l1),row_sum_l2_peak=float(rho),normalized_affine_peak=peak,
        on_gate_preactivation_drift=shift,tail_nonzero=int(unread))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as temp:
        _,store=sources(work/'base',Path(temp))
        values={name:bound(store,work/'confluence'/name,json.loads((D/file).read_bytes()))
            for name,file in [('parent','BUILT.json'),('child','CHILD.json')]}
    print(json.dumps(values,sort_keys=True,indent=1))
