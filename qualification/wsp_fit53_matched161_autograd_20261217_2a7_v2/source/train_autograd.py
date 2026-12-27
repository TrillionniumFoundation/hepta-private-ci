"""One fixed 2048-step genuine-autograd head fit; narrow round-local inputs."""
from pathlib import Path
import argparse,io,json,math,os,sys,time,traceback
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from train_io import RoundInputs,protocol,save,sha
from environment_profile import collect

ROOT=Path(__file__).resolve().parents[1]
RHO=(1.,10.,100.,1000.,10000.,100000.,1000000.,1000000.)

def save_npz(path,**values):
    b=io.BytesIO();np.savez_compressed(b,**values);raw=b.getvalue()
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'bytes':len(raw),'sha256':sha(raw)}

def scores(torch,theta,H):
    z=H@theta.T
    p=1/(1+torch.exp(-torch.clamp(z[:,3],-700.,700.)))
    return torch.cat((torch.zeros_like(p[:,None]),z[:,:3],(1-2*p)[:,None],(2*p-1)[:,None]),dim=1)

def design(data,limits):
    r=data.npz('R_HEAD.npz');x=data.npz('REPRESENTATIONS.npz');g=data.json('GROUPS.json')
    if set(r)!={'head'} or set(x)!={'hidden49','masks'}:raise ValueError('narrow numeric training schema')
    R=np.asarray(r['head'],np.float64);H=np.asarray(x['hidden49'],np.float64);m=np.asarray(x['masks'],bool)
    if R.shape!=(4,49) or not np.isfinite(R).all():raise ValueError('finite 196 R head')
    if not 0<len(H)<=limits['accumulated_states_per_arm'] or H.shape!=(len(H),49) or m.shape!=(len(H),6):raise ValueError('selected training shape')
    if not np.isfinite(H).all() or np.any(np.abs(H)>1) or not np.all(H[:,-1]==1):raise ValueError('fixed bounded H49')
    seen=np.zeros(len(H),int);representatives=[];rows=[]
    if not 0<len(g['choices'])<=limits['groups_per_problem']:raise ValueError('group cap')
    for gi,c in enumerate(g['choices']):
        ids=list(map(int,c['members']));safe=set(map(int,c['safe']));w=int(c['witness'])
        if c['group']!=gi or not ids or len(set(ids))!=len(ids) or any(i<0 or i>=len(H) for i in ids):raise ValueError('group identity')
        seen[ids]+=1;h=H[ids[0]];mask=m[ids[0]];legal=np.flatnonzero(mask).astype(int).tolist()
        if any(H[i].tobytes()!=h.tobytes() or m[i].tobytes()!=mask.tobytes() for i in ids):raise ValueError('exact representation alias')
        if not safe or w not in safe or not safe<=set(legal):raise ValueError('safe witness')
        representatives.append(h.copy())
        rows.extend((gi,w,u) for u in legal if u not in safe)
    if not np.all(seen==1) or len(rows)!=g['comparison_constraints'] or not 0<len(rows)<=limits['comparison_constraints']:raise ValueError('complete finite comparisons')
    if len(rows)+2*len(representatives)+1>limits['total_constraints']:raise ValueError('constraint cap')
    return R,np.asarray(representatives,np.float64),np.asarray(rows,np.int64)

def derivative_check(torch,theta,H,cost=None):
    if cost is None:cost={}
    def inc(k,n=1):cost[k]=cost.get(k,0)+n
    ids=sorted(set(min(i,len(H)-1) for i in (0,1,2,31,127,1023,8191)))
    h=H[ids];weights=torch.tensor([.13,-.21,.34,-.55,.89,-1.44],dtype=torch.float64)
    def fn(t):
        inc('probe_head_forward_calls');return (scores(torch,t,h)*weights).sum()
    value=fn(theta);inc('probe_autograd_backward_calls');grad=torch.autograd.grad(value,theta)[0]
    tests=[]
    for i in range(6):
        d=torch.cos(torch.arange(196,dtype=torch.float64)+float(i)).reshape(4,49);d=d/torch.linalg.vector_norm(d)
        analytic=float((grad*d).sum());eps=1e-6
        with torch.no_grad():finite=float((fn(theta+eps*d)-fn(theta-eps*d))/(2*eps))
        error=abs(analytic-finite);bound=1e-7*(1+abs(analytic))
        tests.append({'direction':i,'analytic':analytic,'central_difference':finite,'absolute_error':error,'bound':bound,'pass':error<=bound})
    with torch.no_grad():
        inc('probe_head_forward_calls');actual=scores(torch,theta,H).detach().cpu().numpy()
    inc('probe_numpy_forward_calls');z=H.detach().cpu().numpy()@theta.detach().cpu().numpy().T
    p=1/(1+np.exp(-np.clip(z[:,3],-700.,700.)))
    reference=np.column_stack((np.zeros(len(z)),z[:,:3],1-2*p,2*p-1))
    discrepancy=float(np.max(np.abs(actual-reference)))
    result={'directions':tests,'torch_numpy_max_absolute_difference':discrepancy,'torch_numpy_bound':2e-12,
        'pass':all(r['pass'] for r in tests) and discrepancy<=2e-12,
        'scope':'fixed head-score expression only; original Actor is an independent final gate'}
    if not result['pass']:raise ValueError('fixed derivative or score qualification failed: '+json.dumps(result,sort_keys=True))
    return result

def clip_ray(torch,theta,R,H):
    with torch.no_grad():
        v=theta-R;amount=float(torch.max(torch.abs(H@v[3])));norm=float(torch.linalg.vector_norm(v))
        alpha=1.
        if amount>1:alpha=min(alpha,1/amount)
        if norm>4:alpha=min(alpha,4/norm)
        if alpha<1:theta.copy_(R+(alpha*(1-2**-40))*v)
    return alpha

def train(p,d,data,out,cost):
    import torch
    torch.set_num_threads(1)
    if torch.get_num_interop_threads()!=1:torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64);torch.use_deterministic_algorithms(True)
    profile=collect(True);frozen=json.loads((ROOT/'NUMERIC_PROFILE_FROZEN.json').read_bytes())['trainer']
    if profile!=frozen:raise ValueError('frozen trainer numerical profile mismatch')
    save(out/'ENVIRONMENT_ACTUAL.json',profile)
    R0,H0,rows0=design(data,p['limits']);R=torch.tensor(R0,dtype=torch.float64);H=torch.tensor(H0,dtype=torch.float64)
    rows=torch.tensor(rows0,dtype=torch.long);theta=torch.nn.Parameter(R.clone());lam=torch.zeros(len(rows),dtype=torch.float64)
    save(out/'DIRECTIONAL_DERIVATIVE_CHECK.json',derivative_check(torch,theta,H,cost))
    optimizer=torch.optim.Adam([theta],lr=.001,betas=(.9,.999),eps=1e-8,weight_decay=0)
    start=time.monotonic();step=0;last_alpha=1.
    def constraints():
        cost['training_head_forward_calls']=cost.get('training_head_forward_calls',0)+1
        q=scores(torch,theta,H)
        return 2**-14-q[rows[:,0],rows[:,1]]+q[rows[:,0],rows[:,2]]
    def objective(c,rho):
        return .5*torch.sum((theta-R)**2)+(torch.sum(torch.relu(lam+rho*c)**2-lam**2)/(2*rho))
    with (out/'TRACE.jsonl').open('xb') as log:
        def record(rho):
            with torch.no_grad():
                c=constraints();delta=theta-R
                row={'step':step,'rho':rho,'objective_half_squared_norm_from_R':float(.5*torch.sum(delta**2)),
                     'head_l2_from_R':float(torch.linalg.vector_norm(delta)),
                     'maximum_positive_constraint_violation':float(torch.max(torch.relu(c))),
                     'positive_constraints':int(torch.sum(c>0)),
                     'augmented_lagrangian':float(objective(c,rho)),
                     'selected_group_maximum_belief_trust':float(torch.max(torch.abs(H@delta[3]))),
                     'last_ray_alpha':last_alpha,'elapsed_seconds':time.monotonic()-start}
            raw=json.dumps(row,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
            log.write(raw);log.flush();os.fsync(log.fileno())
        record(RHO[0]);save_npz(out/'HEAD_STEP_0000.npz',theta=theta.detach().cpu().numpy())
        try:
            for rho in RHO:
                for _ in range(256):
                    optimizer.zero_grad(set_to_none=True);c=constraints();loss=objective(c,rho)
                    if not bool(torch.isfinite(loss)):raise ValueError('nonfinite objective')
                    cost['training_backward_calls']=cost.get('training_backward_calls',0)+1
                    loss.backward()
                    if theta.grad is None or not bool(torch.isfinite(theta.grad).all()):raise ValueError('nonfinite gradient')
                    optimizer.step();last_alpha=clip_ray(torch,theta,R,H)
                    if not bool(torch.isfinite(theta).all()):raise ValueError('nonfinite endpoint')
                    step+=1;cost['completed_optimizer_steps']=step
                    if step%64==0:record(rho)
                    if step in (256,2048):save_npz(out/('HEAD_STEP_'+str(step).zfill(4)+'.npz'),theta=theta.detach().cpu().numpy())
                with torch.no_grad():lam=torch.relu(lam+rho*constraints())
            if step!=2048:raise ValueError('fixed endpoint missing')
            raw=theta.detach().cpu().numpy().copy();pin=save_npz(out/'CANDIDATE_HEAD_FROZEN.npz',theta=raw)
            save(out/'CANDIDATE_HEAD_FREEZE.json',{**pin,'path':'CANDIDATE_HEAD_FROZEN.npz','endpoint_step':2048,
                'shape':[4,49],'storage':'F64','role':'complete fixed raw BP endpoint before original Actor or compiler evaluation',
                'explicit_random_draws':0,'Actor_calls':0,'solver_calls':0,'old_QP_inputs_read':False,'A3_read':False})
            if collect(True)!=profile:raise ValueError('trainer profile changed')
            return {'status':'completed','steps':step,'cost':cost.copy(),'wall_seconds':time.monotonic()-start,
                'fixed_endpoint':pin,'objective':'minimum head change from initial robust R subject to fixed semantic score comparisons'}
        except BaseException as e:
            save_npz(out/'FAILED_PARTIAL_ENDPOINT.npz',theta=theta.detach().cpu().numpy().copy())
            return {'status':'failed','steps':step,'cost':cost.copy(),'wall_seconds':time.monotonic()-start,
                'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'partial_not_selected':True}

def main(expected,directory,manifest):
    p=protocol(ROOT,expected);d=Path(directory).resolve()
    if d.parent!=ROOT/'output' or d.name not in {'candidate_'+str(i).zfill(2) for i in range(1,5)}:raise ValueError('round directory identity')
    out=d/'train';out.mkdir(exist_ok=False);data=RoundInputs(d,manifest)
    cost={'training_backward_calls':0,'completed_optimizer_steps':0,'training_head_forward_calls':0,
          'probe_autograd_backward_calls':0,'probe_head_forward_calls':0,'probe_numpy_forward_calls':0,
          'Actor_calls':0,'solver_calls':0,'explicit_random_draws':0}
    try:result=train(p,d,data,out,cost)
    except BaseException as e:result={'status':'failed_before_or_during_training','cost':cost.copy(),
        'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'partial_not_selected':True}
    save(out/'READ_LEDGER.json',{'files':data.ledger,'source_checksum_reads_are_not_semantic_model_reads':True,
        'all_semantic_model_and_design_reads_allowlisted':True,'OS_sandbox_claim':False})
    save(out/'RESULT.json',result);print(json.dumps({'status':result['status'],'cost':cost},sort_keys=True),flush=True)
    return 0 if result['status']=='completed' else 1

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--protocol-sha256',required=True);a.add_argument('--directory',required=True);a.add_argument('--manifest-sha256',required=True)
    x=a.parse_args();sys.exit(main(x.protocol_sha256,x.directory,x.manifest_sha256))
