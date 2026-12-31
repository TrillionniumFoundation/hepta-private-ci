"""Single override of the fast prior. Only signed observations, no parameter hints."""
from pathlib import Path
import sys,struct,json
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_belief_history')]
from history import load,consume,NAMES,compact,model,evidence,prediction,check,np,sha,verify,problem,read
from history import get,data,load_raw,combine,lift,votes as previous
FORM=struct.Struct('<4s10B')
OLD='145fcc857273a7585dbc876a15e8ea75fee8e5acc3358bbdd2bea0d195044fa3'
def encode():
    return FORM.pack(b'PST4',16,24,8,10,32,17,4,6,11,1)
def votes(x,mass,raw):
    kind,first,start,tail,floor,scale,quota,k,r,limit,unit=FORM.unpack(raw)
    check(kind==b'PST4' and 0<tail<first<start and unit==1 and k>0 and 0<quota<scale)
    n=x.shape[1]
    s=x.sum(axis=1)
    h=np.sign(s)
    prefix=abs(x[:,:-tail].sum(axis=1))
    u=h*x[:,-tail:].sum(axis=1)
    q=(n>=start)&(abs(s)>=floor)
    a=mass[:,0]*scale>=quota
    b=(h*x[:,:first].sum(axis=1)>=0)|(h*x[:,:start].sum(axis=1)>=0)
    c=np.maximum(k*prefix-r*u,0)**2<=limit**2*(n-tail)
    d=(k*prefix)**2<=limit**2*(n-tail)
    arms={'guard':a&b&c,'no_static':b&c,'no_start':a&c,'no_late':a&b,'no_tail':a&b&d}
    return {name:np.where(q&mask,h,0).astype('i1') for name,mask in arms.items()}

def apply(h,w,v):
    a=prediction(h,w[:,:24])
    c=float(w[0,25])*2
    m=np.column_stack((h,v,(v!=0)*a/c))
    z=prediction(m,w)
    check(np.array_equal(z[v==0],a[v==0]))
    check(np.allclose(z,np.where(v==0,a,v/4),atol=1e-13,rtol=0.))
    return m,z
def build(folder):
    rows,priors,plans=read(folder)
    x=load_raw(rows)
    legacy=consume(load())
    mass=evidence(legacy,x).sum(axis=2)
    raw=encode()
    out=dict(selector=raw.hex(),readouts={})
    for rep in NAMES:
        p=problem(rows,priors[rep],plans[rep],rep)
        before=np.pad(priors[rep],((0,0),(0,2)))
        c=2.**max(0,int(np.ceil(np.log2(abs(priors[rep][1].astype(float)-priors[rep][0]).sum()))))
        w=before.copy()
        w[:,24]=[-.125,.125];w[:,25]=[c/2,-c/2]
        entries={}
        for key,v in votes(x,mass,raw).items():
            h=p['H'][:,:24]
            m,z=apply(h,w,v)
            rms=np.r_[p['rms'][:24],np.sqrt(np.maximum(np.mean(m[:,24:]**2,axis=0),1e-12))]
            res=verify(rows,before,plans[rep],w,np.zeros(354),m,rms)
            entries[key]=dict(certificate=res,hits=int((v!=0).sum()),score=sha(z.tobytes()))
        out['readouts'][rep]=dict(weights=data(w),cases=entries)
    return out
def open_fields(pin):
    b=(D/'FIELDS.json').read_bytes()
    a=(D.parent/'joint_belief_history'/'FIELDS.json').read_bytes()
    check(sha(a)==OLD and sha(b)==pin)
    def decode(b,n):
        obj=json.loads(b)
        return (bytes.fromhex(obj['selector']),
          {k:get(r['weights'],'<f4').reshape(2,n) for k,r in obj['readouts'].items()})
    return decode(b,26),decode(a,28)
def infer(x,cells,legacy,models):
    check(x.dtype==np.int8 and x.ndim==2 and 0<x.shape[1]<=128 and np.isin(x,[-1,1]).all())
    (q,w),(q0,w0)=models
    mass=evidence(legacy,x).sum(axis=2)
    bank=votes(x,mass,q)
    old=previous(x,mass,q0)['history']
    scores={}
    features={}
    for name,u in zip(NAMES,compact(cells,x)):
        h=features[name]=model.features(u)
        scores[name+'_prior']=prediction(h,legacy[name+'_prior'])
        _,z,pst=combine(lift(h,mass,legacy,name),w0[name],old)
        scores[name+'_pst2']=pst
        scores[name+'_history']=z
        for arm,v in bank.items():
            if name=='ewma' and arm!='guard':continue
            scores[name+'_'+arm]=apply(h,w[name],v)[1]
    return scores,features,bank
if __name__=='__main__':print(json.dumps(build(Path(sys.argv[1])),sort_keys=True,indent=1))
