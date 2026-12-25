"""One-unit Call/Put projection: calibration guarantee versus executable utility."""
import sys,io,json,base64,zlib
from pathlib import Path
import numpy as np
import torch
from run import SOURCE,sha,target,policy,choose_action,predict,prepare,FAMILIES,LAM
from state import state
from kernel import kernel,fit
from gradient import Net,continuation

def project(q):return q-np.maximum(q.sum(1),0)[:,None]/2

def audit(q,y,ids,days,parts):
    p=project(q);assert np.max(y.sum(1))<=1.e-12 and np.max(p.sum(1))<=1.e-12
    delta=np.maximum(q.sum(1),0)
    gain=((q-y)**2).sum(1)-((p-y)**2).sum(1)
    exact=delta**2/2-delta*y.sum(1)
    assert abs(gain-exact).max()<2.e-10 and gain.min()>-2.e-10
    result={}
    for part in 'BCF':
        mask=parts==part;before=choose_action(q,ids,mask);after=choose_action(p,ids,mask)
        ties=mask&(delta>0)&(q[:,0]==q[:,1])
        if not ties.any():assert np.array_equal(before,after)
        result[part]=dict(violations=int((delta[mask]>0).sum()),exact_positive_ties=int(ties.sum()),
            mse_before=float(np.mean((q[mask]-y[mask])**2)),mse_after=float(np.mean((p[mask]-y[mask])**2)),
            mse_gain=float(np.mean(gain[mask])/2),action_changes=int((before!=after).sum()),
            action_sha_before=sha(before.tobytes()),action_sha_after=sha(after.tobytes()))
    return result,p

def main():
    cfg=json.load(sys.stdin);raw=(Path(cfg['workspace'])/'private.npz').read_bytes();assert sha(raw)==SOURCE
    a=np.load(io.BytesIO(raw),allow_pickle=False);ids=a['ix'];parts=a['part'];day=a['day'];B=parts=='B'
    targets={c:target(a['pay'],c)for c in ['nominal','robust']}
    groups=state(a['raw'],a['anchor'],ids%4);fits=np.load(Path(cfg['corrected'])/'run/fitted.npz',allow_pickle=False)
    assert np.array_equal(ids,fits['ids'])
    records=[];rawq={}
    for family in FAMILIES:
        design,_=prepare(groups,B,family)
        for j,(x,_)in enumerate(design):assert np.array_equal(x,fits[family+str(j)])
        for cost in ['nominal','robust']:
            for lam in LAM:
                key=f'{family}/{cost}/{lam}';w=[fits[key+'__'+str(j)]for j in range(len(design))]
                q=predict(design,w);result,p=audit(q,targets[cost],ids,day,parts)
                records.append(dict(name=key,target=cost,family=family,audit=result));rawq[key]=(q,p)
    # A C-only demonstration, not an F winner selection.
    example=max(records,key=lambda r:r['audit']['C']['mse_gain'])
    before,after=rawq[example['name']];choice=example['name']
    for part in 'BCF':
        mask=parts==part
        example['audit'][part]['policy_before']=policy(choose_action(before,ids,mask),a['pay'],ids,day,mask)
        example['audit'][part]['policy_after']=policy(choose_action(after,ids,mask),a['pay'],ids,day,mask)
    rb=Path(cfg['representations']).read_bytes();assert sha(rb)=='0e6eb92ea6da2e691e72df316f99b350f83a7f0d09c92a182e9f615754d6522a'
    reps=np.load(io.BytesIO(rb),allow_pickle=False)
    md=(Path(cfg['cache'])/'merged/merged.json').read_bytes();assert sha(md)=='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
    hp=np.array([d['part']for d in json.loads(md)['days']]);H=len(hp);train=hp=='B'
    present=np.zeros((H,4),bool);present.ravel()[ids]=True
    gradient=json.loads((Path(cfg['gradient'])/'results.json').read_bytes())
    weights=torch.load(Path(cfg['gradient'])/'selected_weights.pt',map_location='cpu',weights_only=True)
    nonlinear=[];selected={r['base']:r for r in gradient['records']if r['name']in gradient['selected'].values()and r['objective']=='mse'}
    examples=[(example['name'],'calendar_liquidity'if example['family']=='clock_liquidity'else'path65',example['target'],before,after)]
    for base,rec in selected.items():
        name=rec['representation'];x=np.zeros((H*4,reps[name].shape[1]));x[ids]=reps[name]
        net=Net(x.shape[1],torch.zeros(2));net.load_state_dict(weights[base])
        with torch.no_grad():q=net(torch.tensor(x)).numpy()
        result,p=audit(q[ids],targets[rec['target']],ids,day,parts)
        nonlinear.append(dict(name=base,target=rec['target'],audit=result))
        examples.append((base,name,rec['target'],q[ids],p))
    bellman=[]
    for name,rep,cost,q,p in examples:
        x=np.zeros((H*4,reps[rep].shape[1]));x[ids]=reps[rep];x=x.reshape(H,4,-1)
        k=[kernel(x[:,j],x[train,j],present[:,j],present[train,j],'nearest16')for j in range(4)]
        fullq=np.zeros((H*4,2));fullq[ids]=q;fullp=np.zeros_like(fullq);fullp[ids]=p
        v=continuation(fullq,present,train,k)[ids];z=continuation(fullp,present,train,k)[ids]
        row=dict(name=name,kernel='nearest16',rows={})
        for part in 'BCF':
            mask=parts==part;u=choose_action(v,ids,mask);w=choose_action(z,ids,mask)
            row['rows'][part]=dict(action_changes=int((u!=w).sum()),
                action_sha_before=sha(u.tobytes()),action_sha_after=sha(w.tobytes()),
                policy_before=policy(u,a['pay'],ids,day,mask),policy_after=policy(w,a['pay'],ids,day,mask))
        bellman.append(row)
    counterexample={'credit':-4,'gross':1,'cost':0,'call_increment':1,'put_increment':0,'sum':1}
    result=dict(source=SOURCE,domain='one trade from zero credit: E[clip(plus/minus gross-cost,-4,4)] with identical nonnegative execution cost',
        excluded_domain='already-credited NDU marginal values and continuation action values',
        direct_patch=dict(hidden_weight=[.5,.5],hidden_bias=0,activation='ReLU',residual_output_weight=[-1,-1]),
        c_only_demonstration=choice,records=records,gradient=nonlinear,recomputed_continuation=bellman,
        credit_counterexample=counterexample)
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    blob=json.dumps(result,separators=(',',':'),allow_nan=False).encode();(out/'repair.json').write_bytes(blob)
    print('RESULT',sha(blob),base64.b64encode(zlib.compress(blob,9)).decode())

if __name__=='__main__':main()
