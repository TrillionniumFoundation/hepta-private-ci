"""Direct history gate. No lookup table or label enters readout."""
from pathlib import Path
import sys,struct,json
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_belief_patch')]
from patch import load,consume,NAMES,compact,model,evidence,prediction,check,np,sha,verify,problem,read
from patch import combine,lift,coefficients,get,data,load_raw
from parts import observations,design
FORM=struct.Struct('<4s8B')
def encode():
    return FORM.pack(b'PST3',16,8,2,32,5,7,4,1)
def votes(x,mass,raw):
    kind,start,tail,k,m,l,h,z,one=FORM.unpack(raw)
    check(kind==b'PST3' and one==1 and start>tail and 0<l<h<m and z>0 and k>0)
    n=x.shape[1]
    s=x.sum(axis=1)
    t=x[:,:-tail].sum(axis=1)
    a=mass[:,0]*k>=one
    b=(l*n<=m*abs(s))&(m*abs(s)<=h*n)
    c=z*abs(t)<=n-tail
    opts={'history':a&b&c,'no_posterior':b&c,'no_prefix':a&b,'no_band':a&c}
    return {k:np.where(r&(n>=start),np.sign(s),0).astype('i1') for k,r in opts.items()}

def build(folder):
    rows,priors,plans=read(folder)
    x=load_raw(rows)
    legacy=consume(load())
    mass=evidence(legacy,x).sum(axis=2)
    settings=encode()
    bank=votes(x,mass,settings)
    out=dict(selector=settings.hex(),readouts={})
    for rep in NAMES:
        p=problem(rows,priors[rep],plans[rep],rep)
        fixed,weights=coefficients(legacy,rep)
        y=lift(p['H'][:,:24],mass,legacy,rep)
        check(np.array_equal(fixed[:,:24],priors[rep]))
        entries={}
        for name,v in bank.items():
            mat,z,old=combine(y,weights,v)
            check(np.array_equal(old,prediction(y,legacy[rep+'_switch'])))
            scales=np.r_[p['rms'][:24],np.sqrt(np.maximum(np.mean(mat[:,24:]**2,axis=0),1e-12))]
            test=verify(rows,fixed,plans[rep],weights,np.zeros(354),mat,scales)
            entries[name]=dict(certificate=test,hits=int((v!=0).sum()),changes=int(((z>0)!=(old>0)).sum()),score=sha(z.tobytes()))
        out['readouts'][rep]=dict(weights=data(weights),cases=entries)
    return out
def open_fields(pin):
    b=(D/'FIELDS.json').read_bytes()
    check(sha(b)==pin)
    f=json.loads(b)
    params=bytes.fromhex(f['selector'])
    bank={k:get(v['weights'],'<f4').reshape(2,28) for k,v in f['readouts'].items()}
    old=json.loads((D.parent/'joint_belief_parts/FIELDS.json').read_bytes())['cases']['hcsn_DMR']['stored']
    new=json.loads((D.parent/'joint_belief_pft/CAPPED.json').read_bytes())['cases']['hcsn']['lock24_trim']['stored']
    check(old['sha']=='30b50c6c27ce0d08457ae0fb30b8c909fc6f4170b03a5c8d4ce7fee150629ed5')
    check(new['sha']=='27aa5e9a777091bcd48b791b3954dceceaad38296a6b9872e3e1c703dd3f249d')
    other={k:get(raw,'<f4').reshape(2,60) for k,raw in [('dmr',old),('trim',new)]}
    return params,bank,other
def infer(x,cells,legacy,models):
    q,w,c=models
    check(x.dtype==np.int8 and x.ndim==2 and 0<x.shape[1]<=128 and np.isin(x,(-1,1)).all())
    m=evidence(legacy,x).sum(axis=2)
    vote=votes(x,m,q)
    res={'majority':x.sum(axis=1).astype(float)}
    features={}
    for rep,u in zip(NAMES,compact(cells,x)):
        h=model.features(u)
        features[rep]=h
        f=lift(h,m,legacy,rep)
        pre=res[rep+'_prior']=prediction(h,legacy[rep+'_prior'])
        pst=res[rep+'_pst2']=prediction(f,legacy[rep+'_switch'])
        for key,v in vote.items():
            if rep=='ewma' and key!='history':continue
            _,z,revert=combine(f,w[rep],v)
            check(np.array_equal(revert,pst))
            res[rep+'_'+key]=z
        if rep=='hcsn':
            B=design(h,observations(x),'DMR')
            for name,a in c.items():res[name]=prediction(B,a)
    return res,features,vote
if __name__=='__main__':print(json.dumps(build(Path(sys.argv[1])),sort_keys=True,indent=1))
