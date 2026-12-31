"""24-block recurrent delay of 12 complete 28-bit words. All tensors and heads on CPU."""
from pathlib import Path
import sys,json
import numpy as np
import depth_register as r
import depth_delay as l
from depth_register import B,F,H,E,S
from depth_delay import need
def model(root,gain=380,shift=.013,drive=.50756,cal=.7446):
    p,w,_=l.model(root,'mirror')
    for x in w.values():
        x[:]=0
    need(p.config.rms_eps==E and abs(S-p.config.effective_residual_scale)<1e-12,'scale')
    i=np.arange(F)
    b=np.sqrt(F)
    w['input_projection.weight'][i,i]=1/b
    for k in range(12):
        before=i+2*k*F
        aux=before+F
        after=aux+F
        rms=np.sqrt((k+1)/H+E)
        path=f'blocks.{2*k}.'
        for a,sign in enumerate([1,-1]):
            z=i+a*F
            w[path+'drive.weight'][z,before]=sign*2*rms*b
            w[path+'time.bias'][z]=10
            w[path+'out.weight'][aux,z]=sign*B/(3*S*b)
        path=f'blocks.{2*k+1}.'
        # One unit emits 2 sigmoid, its independent peer emits negative one.
        w[path+'gate.weight'][i,aux]=gain*rms*b/B
        w[path+'gate.weight'][i,before]=-gain*rms*b*.26
        w[path+'gate.bias'][i]=gain*shift
        w[path+'drive.bias'][:2*F]=drive
        w[path+'out.weight'][after,i]=2/(S*cal*b)
        w[path+'out.weight'][after,F+i]=-2/(S*cal*b)
    for j,name in enumerate(l.heads):
        a=np.arange(4)
        w['heads.'+name+'.weight'][a,24*F+4*j+a]=b
    return p,w

def run(p,w,words):
    n,t,f=words.shape
    need(f==28 and t>12 and np.all(abs(words)==1),'shape')
    x=np.zeros((n,t,32),dtype='<f4')
    x[:,:,:28]=words
    h=np.concatenate([l.dense_history(w,p.config,x[j:j+4]) for j in range(0,n,4)])
    heads=np.concatenate([h@w['heads.'+name+'.weight'].T+w['heads.'+name+'.bias'] for name in l.heads],axis=2)
    result=[]
    for lag in range(1,13):
        e=np.ones_like(words)
        e[:,lag:]=words[:,:-lag]
        raw=h[:,:,2*F*lag:2*F*lag+F]*np.float32(np.sqrt(F))
        if lag==12:
            need(np.array_equal(heads,raw),'head')
        z=e*raw
        result.append(dict(lag=lag,total=int(words.size),available=int(n*(t-lag)*F),
            wrong=int((z[:,lag:]<=0).sum()),padding_wrong=int((z[:,:lag]<=0).sum()),
            min=float(z.min()),min_available=float(z[:,lag:].min()),max=float(z.max())))
    return np.sign(heads).astype(int),result

def report(root,doc,gain=380):
    np.seterr(over='raise',invalid='raise')
    p,w=model(root,gain=gain)
    pin=l.m.act.digest(w,p)
    data=r.words()
    pred,first=run(p,w,data)
    # Panel of identical visible suffixes with different input words at lag 12.
    a=l.pack(doc['rows'])
    controls=np.ones((len(a),13,28),int)
    controls[:,0]=a
    out,detail=run(p,w,controls)
    matches=sum(x==y[1:] for x,y in zip(l.unpack(out[:,-1]),doc['rows'],strict=True))
    unique=int(len(set(map(tuple,out[:,-1].tolist()))))
    # A full stream. Padding is a fixed value, not an end token.
    z=np.vstack((a,np.ones((12,F),int)))[None]
    y,qa=run(p,w,z)
    recovered=sum(x==q[1:] for x,q in zip(l.unpack(y[0,12:]),doc['rows'],strict=True))
    deleted=[]
    for k in range(24):
        u=w[f'blocks.{k}.out.weight']
        store=u.copy()
        u[:]=0
        try:
            result,c=run(p,w,controls[:4])
            deleted.append([k,int(len(np.unique(result[:,-1],axis=0))),int(np.sum(np.all(result[:,-1]==a[:4],1)))])
        except FloatingPointError as exc:
            deleted.append([k,'domain',str(exc)])
        finally:
            u[:]=store
    need(l.m.act.digest(w,p)==pin,'undo')
    return dict(gain=gain,pin=pin,nonzero=sum(int(np.count_nonzero(v)) for v in w.values()),
      checks=first,identical=detail,sheet=qa,matches=matches,unique=unique,recovered=recovered,
      knockout=deleted,restored=True)

if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),json.load(sys.stdin),int(sys.argv[2]) if len(sys.argv)>2 else 380),sort_keys=True))
