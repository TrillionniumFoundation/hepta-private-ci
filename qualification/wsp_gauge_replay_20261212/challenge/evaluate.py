"""Review fixed parameter-only plans on two evaluation panels after the proposals are committed."""
import sys,os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ[key]='1'
from pathlib import Path as P
import json,hashlib,csv
import numpy as np
D=P(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'lit_extension'))
from transfer import parts,gate,hsh,save_csv
from public_repair import images,score
def dg(p):return hashlib.sha256(p.read_bytes()).hexdigest()
BASE=D
def evaluate():
    fresh='--new' in sys.argv
    D=BASE/'new' if fresh else BASE
    key=json.loads((D/'key.json').read_text())
    fixed=D/'plan'/'decisions.json'
    proposals=json.loads(fixed.read_text())
    assert set(proposals)==set(key)
    root=BASE.parent/'lit_data'
    trained=BASE/'new_models' if fresh else BASE.parent/'lit_fresh'
    refs={r['case']:r['model_hash']for r in json.loads((D/'selected.json' if fresh else BASE.parent/'lit_extension/results/selected.json').read_text())['rows']}
    responses=[];audit=[]
    for ds in ('mnist','fashion'):
        x,y,_,test,_,val=parts(root,ds)
        xx,yy=images(root/ds,'t10k')
        for id,secret in key.items():
            case=secret['case']
            if not case.startswith(ds+'_'):continue
            original=trained/(case+'.npz')
            f=np.load(original)
            assert hsh([f[k]for k in ('a','b','source','bias')])==refs[case]
            file=D/'open'/(id+'.npz')
            assert dg(file)==secret['sha']
            g=np.load(file)
            A,b,w,c=[g[k]for k in ('A','b','W','c')]
            q=proposals[id];row=q['row']
            assert type(row)==int and -1<=row<10
            def edit():
                W=w.copy();B=c.copy()
                if row>=0:
                    assert len(q['W'])==32
                    W[row]=q['W'];B[row]=q['c']
                else:assert q['W']==[] and q['c'] is None
                assert np.isfinite(W).all() and np.isfinite(B).all()
                return W,B
            W,B=edit();o=secret['cols'];anonym=np.argsort(o);truth=secret['target']
            audit.append(dict(id=id,case=case,target=truth,row=row,l2=float(np.linalg.norm(W-w)),bias=float(np.linalg.norm(B-c))))
            # First menu gets no feedback. The separate validation arm may reject this one proposal.
            arm={'model':(w,c),'agent':(W,B),'row_only':(W,c),'bias_only':(w,B)}
            for data_name,u,v in [('validate',x[val],y[val]),('internal',x[test],y[test]),('official',xx,yy)]:
                u=u.astype(float)/255.
                h=np.maximum(0.,u@A.T+b)
                orig=np.maximum(0.,u@f['a'].T+f['b'])
                base=h@w.T+c
                assert abs(base-(orig@f['source'].T+f['bias'])[:,o]).max()<1.e-10
                ans={k:score(v,a.argmax(1)==anonym[v]) for k,a in ((k,h@r.T+d)for k,(r,d)in arm.items())}
                if data_name=='validate':
                    ok=gate(ans['model'],ans['agent'])
                    continue
                for n in ('protected','adam128','adam1000'):
                    ans[n]=score(v,(orig@f[n].T+f['bias']).argmax(1)==v)
                ans['agent_validated']=ans['agent'] if ok else ans['model']
                for name,res in ans.items():
                    baseline=ans['model'];gain=(res-baseline)*100
                    responses.append(dict(panel=data_name,case=case,arm=name,deficient=int(truth>=0),row=row,target=truth,
                        accepted_if_validated=int(ok),ba=res.mean()*100,gain=gain.mean(),max_drop=max(0.,-gain.min()),
                        target_change=gain[o[truth]] if truth>=0 else '',pass_gate=int(gate(baseline,res))))
            assert dg(file)==secret['sha']
    out=D/'results';out.mkdir(exist_ok=True)
    save_csv(out/'models.csv',responses);save_csv(out/'decisions.csv',audit)
    summary=[]
    for k in ('internal','official'):
        for method in sorted(set(a['arm']for a in responses)):
            m=[r for r in responses if r['arm']==method and r['panel']==k]
            d=[r for r in m if r['deficient']];e=[r for r in m if not r['deficient']]
            assert len(d)==15 and len(e)==6
            summary.append(dict(panel=k,arm=method,deficient_ba=np.mean([r['ba']for r in d]),deficient_gain=np.mean([r['gain']for r in d]),passed=sum(r['pass_gate'] for r in d),worst_drop=max(r['max_drop']for r in d),
                                mean_healthy_gain=np.mean([r['gain']for r in e]),worst_healthy_drop=max(r['max_drop']for r in e)))
    save_csv(out/'summary.csv',summary)
    print('agent',sum(a['row']==a['target']>=0 for a in audit),'correct',sum(a['target']==-1 and a['row']>=0 for a in audit),'healthy flags')
    print('digests',dg(fixed),dg(D/'key.json'),dg(P(__file__)))
if __name__=='__main__':evaluate()
