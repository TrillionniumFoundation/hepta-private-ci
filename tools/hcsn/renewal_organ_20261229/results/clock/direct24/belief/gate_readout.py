"""Two-hypothesis belief arbitration. Both the prior and edited readout are immutable."""
import numpy as np
import hashlib,json
from gate_develop import apply, two, m, open_fields, save, sha, need
PIN='5d46efe5ae981e38c4a9892ebd68480f176319ae655de0c16bab1873ebc470d8'
THRESHOLDS=(53/64,39/64,8.,1/8)
def choose(b,prior,edited):
    upper,floor,gain,guard=THRESHOLDS
    high=abs(b[:,0]+b[:,1])-upper
    static=abs(b[:,0])-(floor+gain*abs(edited))
    strong=abs(prior)-guard
    gap=np.maximum(high,np.minimum(static,strong))
    return np.where(gap>0,edited,prior),gap

def checked(path):
    data=path.read_bytes()
    need(sha(data)==PIN,'book')
    return json.loads(data)

def verify(d,base,data,path):
    from budget_search import System,TRAIN
    from single_train import inputs
    import guardwide
    root=open_fields(base)
    x=inputs(data);b=two(x)
    book=checked(path)
    record={}
    for key in ('hcsn','ewma'):
        a=System(data,key)
        idx=a.active(a.pairs[:4])
        fix=idx[~a.protected[idx]]
        need(np.array_equal(root['prior_'+key],a.prior),'parent')
        item=book['runs'][key][-1]
        need(item['selected']==[0,6],'components')
        z=item['witness']
        field=np.array(z['field'],'<f4')
        need(sha(field.tobytes())==z['weight_sha256'],'field')
        pri=np.pad(a.prior,((0,0),(0,2)))
        H=np.column_stack([a.h,b])
        rms=np.r_[a.r,np.sqrt(np.maximum(np.mean(b*b,axis=0),1e-12))]
        require=np.allclose(rms[-2:],z['extension_rms'],rtol=1.e-14,atol=0.)
        need(require,'RMS')
        def recert(v,ix):
            q=guardwide.certify(v,pri,H[ix],a.sign[ix],a.mu[ix],rms,4.)
            need(q['accepted'],'stored check')
            return q
        protect=idx[a.protected[idx]]
        oldguard=recert(pri,protect)
        both=recert(field,idx)
        old,new=apply(root,book,key,a.h,b)
        picked,gap=choose(b,old,new)
        hit=gap>0
        need(hit[fix].all()and (a.sign[idx]*picked[idx]>=a.mu[idx]).all(),'task contract')
        # All choices on protected rows are certified, so only eight repairs need routing.
        d0=abs(old-guardwide.score(pri,H))
        d1=abs(new-guardwide.score(field,H))
        need(max(d0.max(),d1.max())<1.e-12,'summation')
        need(gap[fix].min()>1.e-5,'routing margin')
        record[key]=dict(parent=oldguard,edit=both,retained=int(len(protect)),repaired=int(len(fix)),
            min_repair_gate=float(gap[fix].min()),route_count=int(hit.sum()),
            route=sha(np.packbits(hit).tobytes()),min_signed_excess=float(np.min(a.sign[idx]*picked[idx]-a.mu[idx])),
            hits=int(((picked[a.st]>0)==(a.y[a.st]>0)).sum()),
            max_dot_drift=float(max(d0.max(),d1.max())),prior_identity=bool(np.array_equal(a.prior,pri[:,:24])))
    save(d,'gate_train.json',dict(book=PIN,gate=THRESHOLDS,results=record))
