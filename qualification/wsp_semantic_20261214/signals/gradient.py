"""Full-parameter gradient controls and exact one-right stochastic-policy utility."""
import os,sys,io,json,time,base64,zlib
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import numpy as np
import torch
from run import SOURCE,sha,target,policy,choose_action,summarize,G
from kernel import kernel

NAMES=['calendar_liquidity','native24','path65','dense_event65']
REP='0e6eb92ea6da2e691e72df316f99b350f83a7f0d09c92a182e9f615754d6522a'
torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.set_default_dtype(torch.float64)
torch.use_deterministic_algorithms(True)

class Net(torch.nn.Module):
    def __init__(self,n,mean):
        super().__init__();self.layers=torch.nn.Sequential(torch.nn.Linear(n,32),torch.nn.Tanh(),
            torch.nn.Linear(32,32),torch.nn.Tanh(),torch.nn.Linear(32,2))
        with torch.no_grad():self.layers[-1].bias.copy_(torch.atanh(mean.clamp(-3.9,3.9)/4)*4)
    def forward(self,x):return 4*torch.tanh(self.layers(x)/4)

def expected_utility(logit,rewards,present):
    zero=torch.zeros_like(logit[...,:1]);prob=torch.softmax(torch.cat([zero,logit/.5],dim=-1),dim=-1)
    forced=torch.zeros_like(prob);forced[...,0]=1
    prob=torch.where(present[...,None],prob,forced)
    survival=torch.cumprod(torch.cat([torch.ones_like(prob[:,:1,0]),prob[:,:-1,0]],dim=1),dim=1)
    discount=G**torch.arange(4)
    value=(survival*discount*(prob[...,1:]*rewards).sum(-1)).sum(-1)
    return value,prob,survival

def gradient_check():
    torch.manual_seed(181215)
    x=torch.randn(3,4,2,requires_grad=True);y=torch.randn(3,4,2);present=torch.tensor([[1,1,1,1],[0,1,0,1],[0,0,0,0]],dtype=torch.bool)
    value,prob,survival=expected_utility(x,y,present)
    explicit=torch.zeros(3)
    for h in range(3):
        for j in range(4):
            prefix=torch.ones(())
            for k in range(j):prefix=prefix*prob[h,k,0]
            for a in range(2):explicit[h]=explicit[h]+G**j*prefix*prob[h,j,a+1]*y[h,j,a]
    assert torch.max(torch.abs(explicit-value)).item()<1.e-12
    mass=(survival*(1-prob[...,0])).sum(1)+torch.prod(prob[...,0],dim=1)
    assert torch.max(torch.abs(mass-1)).item()<1.e-12
    value.sum().backward();g=x.grad.detach().numpy();worst=0.
    xx=x.detach().numpy()
    for i in range(xx.size):
        a=xx.copy();b=xx.copy();a.flat[i]+=1.e-5;b.flat[i]-=1.e-5
        va=expected_utility(torch.tensor(a),y,present)[0].sum().item()
        vb=expected_utility(torch.tensor(b),y,present)[0].sum().item()
        worst=max(worst,abs((va-vb)/2.e-5-g.flat[i]))
    assert worst<1.e-8
    return dict(enumeration_error=float(torch.max(torch.abs(explicit-value))),gradient_max_error=worst,parameters=xx.size)

def continuation(q,present,train,weights):
    q=q.reshape(len(present),4,2);values=np.zeros((int(train.sum()),4))
    for j in range(3,-1,-1):
        wait=G*(weights[j][train]@values[:,j+1])if j<3 else np.zeros(len(values))
        values[:,j]=np.maximum(wait,np.where(present[train,j],q[train,j].max(1),-np.inf))
    w=np.zeros((len(q),4))
    for j in range(3):w[:,j]=G*(weights[j]@values[:,j+1])
    return (q-w[...,None]).reshape(-1,2)

def main():
    cfg=json.load(sys.stdin);raw=(Path(cfg['workspace'])/'private.npz').read_bytes();assert sha(raw)==SOURCE
    a=np.load(io.BytesIO(raw),allow_pickle=False);ids=a['ix'];parts=a['part'];day=a['day'];pay=a['pay']
    rb=Path(cfg['representations']).read_bytes();assert sha(rb)==REP
    representations=np.load(io.BytesIO(rb),allow_pickle=False);assert np.array_equal(representations['ix'],ids)
    md=(Path(cfg['cache'])/'merged/merged.json').read_bytes();assert sha(md)=='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
    hp=np.array([d['part']for d in json.loads(md)['days']]);train=hp=='B';H=len(hp)
    B=parts=='B';C=parts=='C';F=parts=='F';masks={'B':B,'C':C,'F':F,'later':F&(day>max(day[C]))}
    present=np.zeros((H,4),bool);present.ravel()[ids]=True
    targets={t:target(pay,t)for t in ['nominal','robust']}
    fulltargets={}
    for t,v in targets.items():
        y=np.full((H*4,2),-4.);y[ids]=v;fulltargets[t]=y.reshape(H,4,2)
    check=gradient_check();records=[];snapshots={};fullx={};transition={};training_seconds=0.
    for name in NAMES:
        x=representations[name];allx=np.zeros((H*4,x.shape[1]));allx[ids]=x
        fullx[name]=allx
        X=torch.tensor(allx.reshape(H,4,-1)[train]);alive=torch.tensor(present[train])
        weights=[kernel(allx.reshape(H,4,-1)[:,j],allx.reshape(H,4,-1)[train,j],present[:,j],present[train,j],'nearest16')for j in range(4)]
        transition[name]=weights
        for cost in ['nominal','robust']:
            Y=torch.tensor(fulltargets[cost][train]);mean=Y[alive].mean(0)
            for objective in ['mse','policy']:
                for lam in [0.,.001,.01]:
                    for seed in [7,23]:
                        torch.manual_seed(seed);model=Net(x.shape[1],mean);opt=torch.optim.Adam(model.parameters(),lr=.003)
                        start=time.perf_counter();parameters=sum(p.numel()for p in model.parameters())
                        for step in range(1,801):
                            opt.zero_grad(set_to_none=True);pred=model(X)
                            if objective=='mse':loss=(pred[alive]-Y[alive]).square().mean()
                            else:loss=-expected_utility(pred,Y,alive)[0].mean()
                            penalty=sum(p.square().sum()for p in model.parameters());total=loss+lam*penalty
                            total.backward();opt.step()
                            assert torch.isfinite(total).item()
                            if step not in [100,300,800]:continue
                            base=f'{name}/{cost}/{objective}/{lam}/{seed}/{step}'
                            snapshots[base]={k:v.detach().clone()for k,v in model.state_dict().items()}
                            q=np.zeros((H*4,2))
                            # Only B/C forward passes until every C choice is frozen.
                            known=np.repeat(hp!='F',4)
                            with torch.no_grad():q[known]=model(torch.tensor(allx[known])).numpy()
                            for mode in (['myopic','nearest16']if objective=='mse'else['policy']):
                                score=continuation(q,present,train,weights)[ids]if mode=='nearest16'else q[ids]
                                rec=dict(name=base+'/'+mode,base=base,representation=name,target=cost,objective=objective,mode=mode,
                                    fit=dict(seconds=time.perf_counter()-start,steps=step,parameters=parameters,
                                             empirical_loss=float(loss.detach()),l2=float(penalty.detach())))
                                rec['C']=summarize(q[ids],targets[cost],C,day)
                                rec['C']['policy']=policy(choose_action(score,ids,C),pay,ids,day,C)
                                records.append(rec)
                        training_seconds+=time.perf_counter()-start
        print('TRAINED',name,round(training_seconds,3),flush=True)
    selected={}
    def utility(rec,cost):
        grid=rec['C']['policy'];return grid[5]['lo']if cost=='nominal'else min(grid[j]['lo']for j in (3,7,11))
    for cost in ['nominal','robust']:
        for objective in ['mse','policy']:
            pool=[r for r in records if r['target']==cost and r['objective']==objective]
            chosen=max(pool,key=lambda r:utility(r,cost))
            selected[cost+'_'+objective+'_utility']=chosen['name']if utility(chosen,cost)>0 else'wait'
        pool=[r for r in records if r['target']==cost and r['objective']=='mse']
        selected[cost+'_mse_pointloss']=min(pool,key=lambda r:r['C']['mse_day'])['name']
    # Deterministic constant controls also preserve one-right causality.
    constant=[];constant_actions={}
    for direction in (1,2):
        for slot in [-1,0,1,2,3]:
            score=np.full((len(ids),2),-1.);score[:,direction-1]=np.where((ids%4==slot)|(slot==-1),1.,-1.)
            name=f'constant/{direction}/{slot}'
            row=dict(name=name,C=dict(policy=policy(choose_action(score,ids,C),pay,ids,day,C)))
            constant.append(row);constant_actions[name]=score
    for cost in ['nominal','robust']:
        choice=max(constant,key=lambda r:utility(r,cost))
        selected[cost+'_constant']=choice['name']if utility(choice,cost)>0 else'wait'
    plan=json.dumps(selected,sort_keys=True)
    selected_scores={};prefix_checks=0
    for key in set(selected.values())-{'wait'}:
        if key.startswith('constant/'):
            row=next(z for z in constant if z['name']==key);score=constant_actions[key];q=score
        else:
            row=next(z for z in records if z['name']==key);name=row['representation'];cost=row['target']
            model=Net(fullx[name].shape[1],torch.zeros(2));model.load_state_dict(snapshots[row['base']])
            with torch.no_grad():q=model(torch.tensor(fullx[name])).numpy()
            score=continuation(q,present,train,transition[name])[ids]if row['mode']=='nearest16'else q[ids]
            q=q[ids]
        for part in ['B','F','later']:
            row[part]=dict(policy=policy(choose_action(score,ids,masks[part]),pay,ids,day,masks[part]))
            if not key.startswith('constant/'):
                row[part].update(summarize(q,targets[row['target']],masks[part],day))
        old=choose_action(score,ids,F)
        for cut in range(4):
            changed=score.copy();changed[ids%4>cut]=1000
            alt=choose_action(changed,ids,F);early=F&(ids%4<=cut)
            assert np.array_equal(old[early],alt[early]);prefix_checks+=1
        selected_scores[key]=score
    assert plan==json.dumps(selected,sort_keys=True)
    output=Path(cfg['output']);output.mkdir(parents=True,exist_ok=False,mode=0o700)
    np.savez(output/'selected_heads.npz',ix=ids,**selected_scores)
    # Actual learned tensors remain private; every selected checkpoint is reviewable.
    torch.save({k:snapshots[k]for k in {r['base']for r in records if r['name']in selected.values()}},output/'selected_weights.pt')
    result=dict(source=SOURCE,representations_sha=REP,gradient_check=check,selected=selected,records=records,
                constants=constant,training_seconds=training_seconds,prefix_checks=prefix_checks,
                fitted_networks=len(snapshots)//3,candidate_count=len(records),torch_version=torch.__version__)
    blob=json.dumps(result,separators=(',',':'),allow_nan=False).encode()
    (output/'results.json').write_bytes(blob)
    print('RESULT',sha(blob),base64.b64encode(zlib.compress(blob,9)).decode())

if __name__=='__main__':main()
