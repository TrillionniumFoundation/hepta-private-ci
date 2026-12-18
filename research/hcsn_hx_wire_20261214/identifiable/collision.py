"""Exhibit distinct upper recurrences with the same finite terminal boundary transcript."""
import warnings
from scipy.optimize import OptimizeWarning,linprog
from codec import Codec
from recover import (np,arc,ROOT,HERE,DOMAINS,Options,recover,train,threadpool_limits,
                     maxabs,mismatch,layers,pass_layer,key,sha256,Path,argparse,json)


def endpoints(v,previous,t):
    # Outer open endpoints may lie beyond the achievable range.
    l=previous+.65*np.tanh(t-.684)
    u=previous+.65*np.tanh(t+.684)
    active=(v>l)&(v<u)
    result=np.where(v<=l,-np.inf,np.inf)
    result[active]=np.arctanh((np.arctanh((v[active]-previous[active])/.65)-t[active])/.684)
    return result


def obtain(p,raw,opt,mode):
    meter=Codec(p,mode,opt)
    readings=[]
    def observe(layer,domain,x,sl):
        value=meter.measure(layer,domain,x,sl)
        readings.append((layer,domain,x,value))
        return value
    estimate,_=recover(raw,observe,opt)
    return estimate,readings


def maximize(a,lo,hi,objective):
    # Offset bounds, expressed in preactivation space.
    matrix=np.vstack((a,-a))
    rhs=np.r_[hi,-lo]
    active=np.isfinite(rhs)
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',category=OptimizeWarning,message='Unrecognized options detected.*')
        result=linprog(-objective,A_ub=matrix[active],b_ub=rhs[active],
                       bounds=(-.5,.5),method='highs',
                       options={'threads':1,'primal_feasibility_tolerance':1.e-10})
    if not result.success:
        raise ValueError(result.message)
    return result.x


def alternative(p,raw,opt,mode):
    estimate,readings=obtain(p,raw,opt,mode)
    original=layers(p)
    rows=[(k,x,v) for layer,k,x,v in readings if layer=='top' and x.shape[1]==2]
    full=np.concatenate([pass_layer(original[k],x) for k,x,_ in rows])
    decoded=np.concatenate([v for _,_,v in rows])
    if mode=='predictive':
        reconstructed=np.concatenate([pass_layer(estimate[k],x) for k,x,_ in rows])
        _,_,c,_=key(reconstructed,2,estimate['top'])
        radius=.5*.65*(np.tanh(c+.684)-np.tanh(c-.684))+.015
    else:
        radius=1.
    a,previous,t,b=key(full,2,original['top'])
    z=a@p['w']+b
    physical=previous+.65*np.tanh(t+.684*np.tanh(z))
    halfstep=.5*radius/127.
    clearance=halfstep-np.abs(decoded-physical)
    if clearance.min()<=0.:
        raise ValueError('A terminal measurement is clipped or exactly on a bin edge')
    # Shrink each slab towards the true feasible point, retaining 20% of its slack.
    lower=endpoints(.8*(decoded-halfstep)+.2*physical,previous,t)-z
    upper=endpoints(.8*(decoded+halfstep)+.2*physical,previous,t)-z
    signed=np.linalg.svd(a,full_matrices=False)[2][-1]
    delta=np.zeros_like(p['w'])
    for col in range(16):
        low,high=lower[:,col],upper[:,col]
        candidates=[maximize(a,low,high,k*signed) for k in (-1.,1.)]
        delta[:,col]=max(candidates,key=np.linalg.norm)
    other=dict(p,w=p['w']+delta)
    est,again=obtain(other,raw,opt,mode)
    assert len(readings)==len(again)
    n=0
    for (l,k,x,b),(l2,k2,x2,b2) in zip(readings,again):
        assert (l,k)==(l2,k2) and x.tobytes()==x2.tobytes() and b.tobytes()==b2.tobytes()
        n+=b.size
    m=mismatch(p,layers(other))
    m.update(w_relative=float(np.linalg.norm(delta)/np.linalg.norm(p['w'])),
             parameter_max=maxabs(delta),transcript_scalars=n,
             min_normalized_clearance=float(clearance.min()),replay_bitwise=True)
    return other,m


def execute(audio):
    opt=Options(repeat=4,bits=8,solver='moment')
    sets={k:arc.load_data(k,audio) for k in DOMAINS}
    p,_=train(sets,13)
    raw={k:sets[k][0][0] for k in DOMAINS}
    candidates={mode:alternative(p,raw,opt,mode) for mode in ('fixed','predictive')}
    report={}
    for mode,(other,rec) in candidates.items():
        for k in DOMAINS:
            x=sets[k][2][0]
            base=arc.network(p,k,x,'arc')[0]
            alt=arc.network(other,k,x,'arc')[0]
            rec[k]=dict(flips=int((base.argmax(1)!=alt.argmax(1)).sum()),
                        score_max=maxabs(base-alt))
        report[mode]=rec
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=ap.parse_args()
    with threadpool_limits(1):
        r=execute(args.audio)
        r.update(code=sha256(Path(__file__).read_bytes()).hexdigest(),
                 source=sha256((HERE/'codec.py').read_bytes()).hexdigest())
        print(json.dumps(r,allow_nan=False,indent=1))
