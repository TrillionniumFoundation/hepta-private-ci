"""Secondary numerical checks. Neither model selection nor acceptance depends on them."""
import json,sys
from pathlib import Path
import numpy as np
import rhythm as r
import micro,smallassign,record,corpus,sources
import digit_listener as dl
from waveform import need,pin
from assign import rank


def rebuild(old):
    heads=dl.settings()
    x0=corpus.fetch(old,'trial')
    y=corpus.labels('trial')[1]
    spec=[r.analyse(w)for w in x0]
    main=dl.Listener()
    need(heads['main']['option'][-1]=='s0.005')
    seq=np.stack([r.drive(s,**main.cfg['spec'])for s in spec])
    x=dl.project(seq,main.cfg)
    need(pin(x.astype('<f8').tobytes())==heads['main']['drive'])
    i,j=np.triu_indices(128)
    W=[]
    for c in range(10):
        a=x[y==c]
        m=a.mean(0)
        a=a-m
        # Direct centering and spectral inversion independent of the expanded moments.
        sig,U=np.linalg.eigh(a.T@a/(len(a)*.005))
        need(sig.min()>-1.e-10)
        Q=(U/(1+sig))@U.T
        A=np.eye(128)-Q
        full=np.r_[-m@Q@m,2*Q@m,A[i,j]+np.where(i!=j,A[j,i],0)]
        W.append(full)
    need(np.array_equal(np.rint(8192*np.array(W).T),main.weights))
    sw=dl.small()
    x=smallassign.front(spec,heads['small']['config'])
    need(pin(x.astype('<f8').tobytes())==heads['small']['drive'])
    need(heads['small']['option'][-1]=='lin48.0')
    U,S,Vt=np.linalg.svd(x-x.mean(0),full_matrices=False)
    w=(Vt.T*(S/(S**2+48)))@U.T@(np.eye(10)[y]-.1)
    b=.1-x.mean(0)@w
    packet=smallassign.packet(smallassign.header(**heads['small']['config']),w,b)
    need(packet==dl.payload('small'))
    return (np.array(W).T,w,b)


def features(waves,h):
    spec=[r.analyse(w) for w in waves]
    if isinstance(h,dl.Listener):
        cfg=h.cfg
        seq=np.stack([r.drive(s,**cfg['spec']) for s in spec])
        return dl.project(seq,cfg)
    return smallassign.front(spec,dl.settings()['small']['config'])


def check(waves,params,role):
    W,w,b=params
    main=role=='native'
    h=dl.Listener() if main else dl.small()
    x=features(waves,h)
    need(abs(np.linalg.norm(x,axis=1)-1).max()<1.e-12)
    z,d,active=h.score(waves)
    if main:
        cut,gap=h.cfg['cut'],h.cfg['gap']
        i,j=np.triu_indices(x.shape[1])
        clean=np.column_stack((np.ones(len(x)),x,x[:,i]*x[:,j]))@W
        l1=abs(x).sum(1)
        bound=(1+l1+(1+l1**2)/2)/16384
    else:
        cut,gap=h.cfg[7:9]
        clean=x@w+b
        bound=np.full(len(x),np.max(np.linalg.norm(w-h.cfg[5],axis=0)+abs(b-h.cfg[6])))
    observed=abs(clean-z).max(1)
    need((observed<=bound+1.e-10).all())
    pred,peak,margin=rank(z)
    d0=micro.decision(clean,cut,gap,active)
    safe=bound+1.e-10
    winner=margin>2*safe
    yes=active & (peak-safe>=cut) & (margin-2*safe>gap)
    no=(~active)|(peak+safe<cut)|(margin+2*safe<=gap)
    new=clean.argmax(1)
    need(np.all(pred[winner]==new[winner]))
    need(np.all(d[yes]==d0[yes]) and np.all(d0[no]<0) and np.all(d[no]<0))
    return dict(n=len(x),score_pin=pin(z.astype('<f8').tobytes()),
         calls_answer=int(yes.sum()),calls_unknown=int(no.sum()),
         stable_top=int(winner.sum()),stable_interface=int((yes|no).sum()),
         changed_top=int((pred!=new).sum()),changed_interface=int((d!=d0).sum()),
         max_observed=float(observed.max()),max_bound=float(bound.max()))


def compare(old,held,folder):
    sources.verify()
    waves,_,meta=record.gather(held)
    original=json.loads((folder/'PREDICT.json').read_bytes())
    need(all(original[k]==v for k,v in meta.items()))
    params=rebuild(old)
    report={'main_coefficients':83850,'small_bytes':1152}
    for name,rows in [('clean',waves),('noise',record.noise(waves))]:
        report[name]={}
        for role in ('native','small'):
            result=check(rows,params,role)
            need(result['score_pin']==original['signatures'][name+'_'+role+'__z'])
            report[name][role]=result
    return report


if __name__=='__main__':
    print(json.dumps(compare(*(Path(p)for p in sys.argv[1:])),sort_keys=True,indent=1))
