"""One fixed F64 neural-head trajectory; train-role inputs only."""
import argparse,copy,gzip,json,math,sys,time,traceback
from pathlib import Path
import numpy as np
from support import Inputs,canonical,head,profile,read_protocol,sha,write_json

def scores(torch,theta,H):
    out=H@theta.T;p=1/(1+torch.exp(-torch.clamp(out[:,3],-700,700)))
    return torch.cat([torch.zeros((len(H),1),dtype=torch.float64),out[:,:3],(1-2*p)[:,None],(2*p-1)[:,None]],dim=1)

def get_design(data,protocol):
    parent=data.json('train/parent.json.gz');ref=data.json('train/reference.json.gz')
    rep=data.npz('train/representations.npz');groups=data.json('train/groups.json')
    H0,mask=rep['hidden49'],rep['masks'];n=protocol['states']
    if H0.shape!=(n,49) or mask.shape!=(n,6) or len(groups)!=protocol['groups']:raise ValueError('design extent')
    if not np.isfinite(H0).all() or not np.all(H0[:,-1]==1):raise ValueError('hidden/bias domain')
    pw=np.asarray(parent['network']['w1']);rw=np.asarray(ref['network']['w1'])
    if not np.all(rw[:,3]==0) or not np.array_equal(np.delete(pw,3,axis=1),np.delete(rw,3,axis=1)):raise ValueError('common W1 edit')
    if parent['network']['b1']!=ref['network']['b1']:raise ValueError('b1 mismatch')
    H=[];rows=[];seen=np.zeros(n,dtype=np.int64)
    for gi,g in enumerate(groups):
        members=g['members'];seen[members]+=1;h=H0[members[0]];m=mask[members[0]]
        if not np.array_equal(H0[members],np.broadcast_to(h,(len(members),49))):raise ValueError('hidden group')
        if not np.array_equal(mask[members],np.broadcast_to(m,(len(members),6))):raise ValueError('mask group')
        safe=set(g['safe']);w=g['witness'];legal=np.flatnonzero(m).tolist()
        if w not in safe or not safe<=set(legal):raise ValueError('witness')
        H.append(h)
        for u in legal:
            if u not in safe:rows.append((gi,w,u,2.**-20 if u<w else 0.))
    if not np.all(seen==1) or len(rows)!=protocol['comparisons']:raise ValueError('partition/count')
    return parent,ref,np.asarray(H),rows

def derivative_check(torch,theta,H):
    X=H[[0,1,2,31,127,1023,8191]]
    weights=torch.tensor([.13,-.21,.34,-.55,.89,-1.44],dtype=torch.float64)
    def fn(t):return (scores(torch,t,X)*weights).sum()
    grad=torch.autograd.grad(fn(theta),theta)[0].detach();checks=[]
    for k in range(6):
        d=torch.cos(torch.arange(196,dtype=torch.float64)+k).reshape(4,49);d/=torch.linalg.vector_norm(d)
        with torch.no_grad():num=float((fn(theta+1e-6*d)-fn(theta-1e-6*d))/(2e-6))
        target=float((grad*d).sum());err=abs(num-target)
        if err>1e-7*(1+abs(target)):raise ValueError('autograd directional mismatch')
        checks.append({'direction':k,'central_difference':num,'autograd':target,'absolute_error':err})
    with torch.no_grad():actual=scores(torch,theta,H).numpy()
    out=H.numpy()@theta.detach().numpy().T;p=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    expected=np.c_[np.zeros(len(H)),out[:,:3],1-2*p,2*p-1];error=float(np.max(np.abs(actual-expected)))
    if error>2e-12:raise ValueError('Torch vs cached NumPy head mismatch')
    return {'checks':checks,'torch_numpy_max_abs_error':error,'probe_torch_forward_calls':14,'probe_numpy_head_forward_calls':1,'probe_backward_calls':1,'Actor_calls':0}

def region_clip(torch,theta,reference,parent,H):
    with torch.no_grad():
        v=theta-reference;start=reference-parent
        amount=float(torch.max(torch.abs(H@v[3])));alpha=1. if amount<=1 else 1/amount
        vv=float((v*v).sum());sv=float((start*v).sum());ss=float((start*start).sum())
        if ss>=16:raise ValueError('reference outside head ball')
        if vv:alpha=min(alpha,(-sv+math.sqrt(sv*sv+vv*(16-ss)))/vv)
        alpha=min(1.,max(0.,alpha))
        if alpha<1:theta.copy_(reference+(alpha*(1-2.**-40))*v)
        return alpha

def train(root,protocol,out,data):
    began=time.monotonic()
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64);torch.use_deterministic_algorithms(True)
    write_json(out/'ENVIRONMENT.json',profile(torch))
    parent,reference,Hn,rows=get_design(data,protocol)
    H=torch.from_numpy(Hn);pt=torch.tensor(head(parent));rt=torch.tensor(head(reference))
    theta=torch.nn.Parameter(rt.clone());rows=np.asarray(rows)
    gi=torch.tensor(rows[:,0],dtype=torch.long);wi=torch.tensor(rows[:,1],dtype=torch.long);ui=torch.tensor(rows[:,2],dtype=torch.long)
    margins=torch.tensor(rows[:,3],dtype=torch.float64)
    def constraint(t):
        nonlocal forward_calls
        forward_calls+=1
        q=scores(torch,t,H);return margins-q[gi,wi]+q[gi,ui]
    if len(gi)!=19943:raise ValueError('comparison budget mismatch')
    write_json(out/'DERIVATIVE_CHECK.json',derivative_check(torch,theta,H))
    opt=torch.optim.Adam([theta],lr=protocol['learning_rate'],betas=(.9,.999),eps=1e-8,weight_decay=0)
    multipliers=torch.zeros(len(gi),dtype=torch.float64)
    step=0;clipped=0;gradient_calls=0;forward_calls=0;stage_updates=0
    log=(out/'TRAIN_TRACE.jsonl').open('x')
    def record(rho,alpha):
        with torch.no_grad():
            c=constraint(theta);obj=float(.5*((theta-pt)**2).sum());norm=float(torch.linalg.vector_norm(theta-pt));trust=float(torch.abs(H@(theta-rt)[3]).max())
            loss=obj+float((torch.clamp(multipliers+rho*c,min=0)**2-multipliers**2).sum()/(2*rho))
        row={'step':step,'rho':rho,'objective':obj,'head_norm':norm,'max_positive_violation':max(0.,float(c.max())),
             'augmented_lagrangian':loss,'positive_comparisons':int((c>0).sum()),'trust_max_abs_logit':trust,'last_ray_alpha':alpha,'wall_seconds':time.monotonic()-began}
        log.write(json.dumps(row,sort_keys=True)+'\n');log.flush()
        if step in (0,256,2048):np.savez_compressed(out/f'THETA_STEP_{step:04d}.npz',theta=theta.detach().numpy())
    record(protocol['rho_schedule'][0],1.)
    try:
        for rho in protocol['rho_schedule']:
            for inner in range(protocol['inner_steps']):
                opt.zero_grad(set_to_none=True);c=constraint(theta)
                positive=torch.clamp(multipliers+rho*c,min=0)
                loss=.5*((theta-pt)**2).sum()+((positive**2-multipliers**2).sum()/(2*rho))
                if not bool(torch.isfinite(loss)):raise ValueError('nonfinite training loss')
                loss.backward();gradient_calls+=1
                if not bool(torch.isfinite(theta.grad).all()):raise ValueError('nonfinite gradient')
                opt.step();alpha=region_clip(torch,theta,rt,pt,H);clipped+=int(alpha<1);step+=1
                if not bool(torch.isfinite(theta).all()):raise ValueError('nonfinite parameters')
                if step%64==0:record(rho,alpha)
            with torch.no_grad():multipliers.copy_(torch.clamp(multipliers+rho*constraint(theta),min=0))
            stage_updates+=1
    finally:log.close()
    if step!=2048 or gradient_calls!=2048:raise ValueError('incomplete frozen endpoint')
    candidate=copy.deepcopy(reference);a=theta.detach().numpy()
    candidate['network']['w2']=a[:,:48].tolist();candidate['network']['b2']=a[:,48].tolist()
    payload=gzip.compress(canonical(candidate),mtime=0)
    with (out/'CANDIDATE_FROZEN_PRIVATE.json.gz').open('xb') as f:f.write(payload)
    reloaded=json.loads(gzip.decompress(payload));np.testing.assert_array_equal(head(reloaded),a)
    freeze={'sha256':sha(payload),'bytes':len(payload),'endpoint':step,'actor_calls_before_freeze':0,
            'new_worlds':0,'new_randomness':0,'evaluation_inputs_read':0,'utc_epoch_ns':time.time_ns()}
    write_json(out/'CANDIDATE_FREEZE.json',freeze)
    return {'status':'completed','endpoint':step,'training_backward_calls':gradient_calls,
            'training_and_log_head_forward_calls':forward_calls,'multiplier_updates':stage_updates,
            'ray_clipped_steps':clipped,'candidate_freeze':freeze,'wall_seconds':time.monotonic()-began,
            'claim':'F64 neural-head autograd on original nonlinear score constraints; no convex-QCQP optimum claim'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--protocol-sha256',required=True);args=ap.parse_args()
    root=Path(args.root).resolve();protocol=read_protocol(root,args.protocol_sha256);out=root/'output/train';out.mkdir(parents=True,exist_ok=False)
    data=Inputs(root,{'train'})
    try:result=train(root,protocol,out,data)
    except BaseException as exc:result={'status':'failed','error':repr(exc),'traceback':traceback.format_exc()}
    if any(r['role']!='train' for r in data.ledger):raise AssertionError('evaluation leakage')
    write_json(out/'READ_LEDGER.json',data.ledger);write_json(out/'RESULT.json',result)
    print(json.dumps({'status':result['status'],'result_sha256':sha((out/'RESULT.json').read_bytes())}),flush=True)
    return 0 if result['status']=='completed' else 1

if __name__=='__main__':sys.exit(main())
