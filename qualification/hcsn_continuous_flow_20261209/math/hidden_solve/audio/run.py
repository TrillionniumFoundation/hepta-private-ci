"""Direct final-label hidden fitting across disjoint recorded speakers. CPU 0 only."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import csv,gzip,hashlib,io,itertools,json,sys,tempfile,zipfile
import numpy as np
from scipy.special import expit,logit
from scipy.spatial.distance import pdist,cdist
from threadpoolctl import threadpool_info
from ..run import digest,make_targets,normal,directions,GAIN,CENTER
from ..deploy import Lean
from ..table import approximate,library
from ..deep.run import append,slopes,products,proj,compose,ODD,EVEN,cast32,mx
from ..stack.run import train
here=Path(__file__).resolve().parent
base=here.parent.parent
def sha(b):return hashlib.sha256(b).hexdigest()
def data(path,pin):
    x=[];y=[];group=[]
    with zipfile.ZipFile(path) as z:
        def payload(part):
            b=z.read(part)
            assert sha(b)==pin['inputs'][part]
            return b
        rows=list(csv.DictReader(io.StringIO(gzip.decompress(payload('audio_sources.tsv.gz')).decode()),delimiter='\t'))
        assert {r['corpus'] for r in rows}=={'AudioMNIST'} and len(rows)==960
        for name in ('pcm_sha256','wav_sha256','file'):
            assert len({r[name] for r in rows})==960
        speakers=set()
        for i,part in enumerate(('new_cal','new_dev')):
            rec=[row['file'] for row in rows if row['split']==part]
            assert len(rec)==480
            vals=np.load(io.BytesIO(payload('audio/'+part+'.npz')),allow_pickle=False)
            r=vals['record']
            assert rec==r.tolist()
            X,Y,s=vals['x'],vals['y'],vals['speaker']
            assert X.shape==(480,6,16) and X.dtype==np.float32 and np.isfinite(X).all()
            assert Y.tolist()==[int(q.split('_')[0]) for q in rec]
            assert s.tolist()==[q.split('_')[1] for q in rec]
            assert not speakers.intersection(s)
            speakers.update(s)
            unique,g=np.unique(s,return_inverse=True)
            assert len(unique)==4 and np.all(np.bincount(g*10+Y,minlength=40)==12)
            x.append(X.astype(float))
            y.append(Y.astype(int))
            group.append(g+4*i)
    return np.concatenate(x),np.concatenate(y),np.concatenate(group)

def quadratic(X,Y):
    n=len(X)
    gram=(X@X.T)**2
    dual=np.linalg.solve(gram+.001*n*np.eye(n),Y)
    forms=np.array([X.T@(u[:,None]*X) for u in dual.T])
    forms=(forms+forms.transpose(0,2,1))*.5
    eig,basis=np.linalg.eigh(forms)
    for v,h in zip(eig,basis):
        ix=np.argsort(-abs(v),kind='stable')
        v[:]=v[ix]
        h[:]=h[:,ix]
        h*=np.sign(h[np.argmax(abs(h),axis=0),np.arange(len(v))])
    scores=gram@dual
    kkt=mx(scores+.001*n*dual-Y)
    direct=np.stack([((X@h)**2)@v for h,v in zip(basis,eig)],axis=1)
    error=mx(scores-direct)
    assert max(kkt,error)<1e-8
    return basis,dual,dict(normal=kkt,eigen_expansion=error)

def analyze(X,Q,Y,fold,cell,H,V,apply):
    # No held-out label or speaker information enters this function.
    n=len(X)
    m,s=X.mean(0),X.std(0)
    assert s.min()>1e-12
    X=append((X-m)/s)
    Q=append((Q-m)/s)
    qdual,coeff,check=quadratic(X,Y)
    perm=np.random.default_rng(20261210+fold).permutation(n)
    shuffled,_,_=quadratic(X,Y[perm])
    pred={}
    geom={}
    def record(name,score):
        assert np.isfinite(score).all()
        v=apply(score,V)
        assert np.array_equal(v.argmax(1),score.argmax(1))
        pred[name]=v.argmax(1)
    W,grad=normal(X,Y)
    record('linear',Q@W)
    record('quadratic',(Q@X.T)**2@coeff)
    width=float(np.median(pdist(X,'sqeuclidean')))
    assert width>0
    radial=lambda a:np.exp(-cdist(a,X,'sqeuclidean')/(2*width))
    U=np.linalg.solve(radial(X)+.001*n*np.eye(n),Y)
    record('rbf',radial(Q)@U)
    summary=dict(dual=check,width_squared=width,linear_gradient=grad,arms=geom)
    for rank,style,B in [(9,'hx',qdual),(9,'sigmoid',qdual),(17,'hx',qdual),
                         (17,'sigmoid',qdual),(9,'permuted',shuffled)]:
        name=style+'_'+str(rank)
        P=1.5*directions(B,rank)
        if style=='sigmoid':
            fo,fe=3/16,-3/32
            def activation(u):return expit(logit(CENTER)+u)-CENTER
        else:
            a0=cell.physical_logit(CENTER,GAIN)
            fo,fe=slopes(cell)
            def activation(u):return apply(a0+u,H)
        def first(x):
            p=x@P
            return activation(np.c_[p,-p])
        layers,geometry=train(first(X),Y)
        weight=hashlib.sha256()
        weight.update(P.tobytes())
        for t in layers:
            for z in t.values():weight.update(np.asarray(z).tobytes())
        info=dict(parameter_hash=weight.hexdigest(),objectives=[g['objective'] for g in geometry],
            parameter_counts=[g['W'].size+P.size+sum(l['P'].size for l in layers[1:k+1]) for k,g in enumerate(layers)],
            max_grad=max(g['stationarity'] for g in geometry),checks=[])
        geom[name]=info
        for k,L in enumerate(layers):
            mu,sd=L['mu'],L['sd']
            if k==0:
                h=first(Q)
                ideal=(h-mu)/sd
                z=(cast32(h)-mu)/sd
            else:
                ideal=np.c_[ideal,(products(ideal@L['P'])-mu)/sd]
                so,se=np.array([ODD,EVEN])/L['radii']
                u=np.c_[so*z,se*proj(z@L['P'])]
                plus=cast32(activation(u))
                minus=cast32(activation(-u))
                d=z.shape[1]
                old=(plus[:,:d]-minus[:,:d])/(2*so*fo)
                new=compose((plus[:,d:]+minus[:,d:])/(se**2*fe))
                z=np.c_[old,(new-mu)/sd]
            tag=name+'_'+str(k+1)
            scores=append(z)@L['W']
            ref=append(ideal)@L['W']
            record(tag,scores)
            info['checks'].append(dict(teacher_flip=int((ref.argmax(1)!=pred[tag]).sum()),peak_diff=mx(ref-scores)))
        record(name+'_carry',append(z[:,:2*P.shape[1]])@layers[0]['W'])
    return pred,summary

def metrics(pred,Y,groups):
    groups=np.unique(groups,return_inverse=True)[1]
    out={}
    def f1(w):
        C=np.bincount(10*Y+w,minlength=100).reshape(10,10)
        return float(np.mean(2*C.diagonal()/(C.sum(0)+C.sum(1))))
    for name,w in pred.items():
        out[name]=dict(correct=int((Y==w).sum()),f1=f1(w),
            group_correct=[int(((Y==w)&(groups==g)).sum()) for g in range(4)],
            winner_hash=sha(w.astype('uint8').tobytes()))
    pairs={}
    for model in ['hx_9_1','sigmoid_9_4','quadratic','rbf','linear','permuted_9_4']:
        u=pred['hx_9_4']
        v=pred[model]
        diff=np.array(out['hx_9_4']['group_correct'])-np.array(out[model]['group_correct'])
        counts=[abs(np.dot(diff,g)) for g in itertools.product((-1,1),repeat=4)]
        pairs[model]=dict(by_speaker_delta=diff.tolist(),wins=int(((u==Y)&(v!=Y)).sum()),
            losses=int(((u!=Y)&(v==Y)).sum()),two_sided=float(np.mean(np.array(counts)>=abs(diff.sum()))))
    return dict(models=out,primary_against=pairs)

def run(path,folder):
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    pin=here/'SOURCE_MANIFEST.json'
    details=json.loads(pin.read_bytes())
    for file,h in details['files'].items():assert digest(base/file)==h,file
    x,y,group=data(path,details)
    cell=Lean()
    apply=library(folder)
    H,V,_=approximate(cell)
    target=np.array([cell.physical_logit(expit(s),GAIN) for s in (-1.,1.)])
    result=dict(source=digest(pin),split=dict(cal=480,dev=480,speakers_per_split=4,
                rows_per_speaker=120,per_digit_per_speaker=12,speaker_overlap=0,
                unique_manifest_pcm=960,unique_manifest_file=960,unique_manifest_wave=960),sets={})
    for method,a in [('flat',x),('centered',x-x.mean(1,keepdims=True))]:
        Z=a.reshape(len(x),-1)
        obj=dict(folds={})
        result['sets'][method]=obj
        joined={}
        for j in range(5):
            fit=(group<4)&(group!=j-1)
            query=(group>=4) if j==0 else group==j-1
            assert not set(group[fit]).intersection(group[query])
            Y=make_targets(y[fit],target)
            pred,info=analyze(Z[fit],Z[query],Y,j,cell,H,V,apply)
            obj['folds'][str(j)]=info
            if j==0:obj['dev']=metrics(pred,y[query],group[query])
            else:
                for name,p in pred.items():
                    if name not in joined:joined[name]=np.full(480,-1,dtype=int)
                    joined[name][query[:480]]=p
            print(method,j,'finished',flush=True)
        assert all(np.min(p)>=0 for p in joined.values())
        obj['cal_loso']=metrics(joined,y[:480],group[:480])
    return result
if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    with tempfile.TemporaryDirectory(dir=here) as tmp:result=run(Path(sys.argv[1]),Path(tmp))
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

