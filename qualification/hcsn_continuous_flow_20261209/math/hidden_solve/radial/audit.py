"""Independent bisection replay on the compact and full supervised Gaussian models."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import json,sys,hashlib,zipfile,io,numpy as np
from ..audit import read,sha,peak,setup
here=Path(__file__).resolve().parent

def run(path):
    pin=read(here/'SOURCE_MANIFEST.json')
    results=read(here/'RESULT.json')
    assert sha(here/'SOURCE_MANIFEST.json')==results['manifest']
    for filename,expected in pin['files'].items():assert sha(here.parent.parent/filename)==expected
    with zipfile.ZipFile(path) as z:
        def load(f):
            raw=z.read(f)
            assert hashlib.sha256(raw).hexdigest()==pin['inputs'][f]
            return np.load(io.BytesIO(raw),allow_pickle=False)
        c=load('audio/new_cal.npz')
        d=load('audio/new_dev.npz')
        assert not set(c['speaker']).intersection(d['speaker'])
        x=np.vstack((c['x'],d['x'])).astype(float)
        y=np.r_[c['y'],d['y']]
        g=np.r_[np.unique(c['speaker'],return_inverse=True)[1],np.unique(d['speaker'],return_inverse=True)[1]+4]
    bisect,params=setup()
    export=dict(source=sha(here/'RESULT.json'),script=sha(Path(__file__)),roots=0,residual=0.,models={})
    def physical(u,out=False):
        v,p,r=bisect(u,(.25,.25))
        export['roots']+=u.size
        export['residual']=max(export['residual'],r)
        return p if out else v.astype(float)
    f0=physical(np.array([[-1000.]]))[0,0]
    h=results['tail_derivative']
    t=results['tau']
    probe=np.array([[1.e-5,2.e-5]])
    q=physical(np.log(probe/(1-probe)))[0]
    deriv=(4*q[0]-q[1]-3*f0)/(2e-5)
    export['derivative_error']=abs(float(h-deriv))
    assert export['derivative_error']<1e-6 and abs(results['low']-f0)<1e-10
    first=read(here.parent/'deep/RESULT.json')['calibration']['first']
    target=np.asarray(params['targets'])
    def project(X,labels,g,spec):
        d=X.shape[1]
        means=np.vstack([X[labels==l].mean(0) for l in range(10)])
        if spec=='identity':return np.eye(d)
        if spec=='fisher':
            w=np.cov(X-means[labels],rowvar=False,bias=True)
            return np.linalg.solve(w+np.trace(w)*np.eye(d)/d,(means-X.mean(0)).T)
        diff=np.vstack([X[(labels==l)&(g==j)].mean(0)-means[l] for l in range(10) for j in np.unique(g)])
        a=np.trace(diff@diff.T)/(10*(len(np.unique(g))-1))
        _,s,V=np.linalg.svd(diff/np.sqrt(a),full_matrices=False)
        return np.eye(d)+V.T@np.diag(1/np.sqrt(1+s*s)-1)@V
    def D2(X,C):
        return np.maximum(0,(X**2).sum(1)[:,None]+(C**2).sum(1)[None,:]-2*X@C.T)
    for rep,B in [('flat',x),('centered',x-x.mean(1,keepdims=True))]:
        for spec in ['identity','fisher','attenuate']:
            name={'identity':'identity_all','fisher':'fisher_class','attenuate':'attenuate_speaker_class'}[spec]
            values=np.full(960,-1,int)
            metric=dict(max_score_error=0.,max_kernel_error=0.)
            for fold in (4,0,1,2,3):
                f=(g<4)&(g!=fold)
                q=(g>=4) if fold==4 else g==fold
                V=B.reshape(960,96)
                Z=(V-V[f].mean(0))/V[f].std(0)
                U=project(Z[f],y[f],g[f],spec)
                A=Z[f]@U
                X=Z[q]@U
                if spec=='identity':C=A
                elif spec=='fisher':C=np.vstack([A[y[f]==j].mean(0) for j in range(10)])
                else:C=np.vstack([A[(g[f]==k)&(y[f]==j)].mean(0) for k in np.unique(g[f]) for j in range(10)])
                bw=2*np.median(D2(A,A)[np.triu_indices(len(A),1)])
                K=np.exp(-D2(A,C)/bw)
                G=np.exp(-D2(C,C)/bw)
                T=np.where(y[f,None]==np.arange(10),target[1],target[0])
                if spec=='identity':
                    W=np.linalg.solve(K+.001*len(T)*np.eye(len(K)),T)
                else:
                    # A separate whitened least-squares solve in the kernel span.
                    R=np.linalg.cholesky(G)
                    k=np.linalg.solve(R,K.T).T
                    H=np.linalg.solve(k.T@k+.001*len(T)*np.eye(len(C)),k.T@T)
                    W=np.linalg.solve(R.T,H)
                radius=max(1.,peak(A))
                so=(3e-7/12.)**(1/3)/radius
                se=(24e-7/110.)**.25/radius
                delta=np.column_stack((so*X,-so*X,se*X,-se*X))
                a,b,m,n=np.hsplit(physical(params['center_a']+delta).astype('f4').astype(float),4)
                u=(a-b)/(2*so*first)
                v=(m+n)/(se*se*params['curvature'])
                dist=(v.sum(1)[:,None]+np.diag(C@C.T)[None,:]-2*u@C.T)/bw
                a,b=np.hsplit((physical(np.column_stack((np.log(t/2)-dist,np.log(t)-dist)))-f0).astype('f4').astype(float),2)
                radial=(4*a-b)/(h*t)
                exact=np.exp(-D2(X,C)/bw)
                metric['max_score_error']=max(metric['max_score_error'],peak(radial@W-exact@W))
                metric['max_kernel_error']=max(metric['max_kernel_error'],peak(radial-exact))
                values[q]=physical(radial@W,True).argmax(1)
            for k,s in enumerate(['cal_loso','dev']):
                pred=values[g//4==k]
                expected=results['sets'][rep][name][s]['hx']
                metric[s]=dict(correct=int((pred==y[g//4==k]).sum()),
                    winners_agree=hashlib.sha256(pred.astype('u1').tobytes()).hexdigest()==expected['winner_hash'])
            export['models'][rep+'_'+name]=metric
            print(rep,name,metric,flush=True)
    return export

if __name__=='__main__':
    r=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(r,f,indent=2)

