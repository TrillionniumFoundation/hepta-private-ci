"""One protected LP edit and two same-capacity gradient baselines."""
from pathlib import Path
import gzip, hashlib, json, os, struct, time, traceback, zipfile
ROOT=Path(__file__).resolve().parent

def need(ok,msg):
    if not ok:raise ValueError(msg)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def jb(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def file_pin(path):
    h=hashlib.sha256();n=0
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b);n+=len(b)
    return {'bytes':n,'sha256':h.hexdigest()}
def save(path,raw):
    with path.open('xb') as f:f.write(raw)
    return {'path':str(path),**pin(raw)}

def design(p,np):
    cases=json.loads(Path(p['index']).read_bytes())['cases']
    flags=Path(p['flags']).read_bytes();scan=json.loads(Path(p['scan_result']).read_bytes())
    selected=scan['selected_target'];start=0;rows=[];bounds=[];target=None
    previous={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in json.loads(Path(p['previous_outputs']).read_bytes())}
    with zipfile.ZipFile(p['e6_archive']) as archive:
        for c in cases:
            n=c['states'];folder=str(c['ordinal']).zfill(3)+'_'+c['case_id']
            path=Path(p['previous_bulk'])/folder/'X85.f64le.gz';raw=path.read_bytes()
            need(pin(raw)==previous[str(path)],'bound X85')
            raw=gzip.decompress(raw);xs=np.frombuffer(raw,dtype='<f8').reshape(n,85)
            parentraw=archive.read(c['e6_forward_entry']);need(pin(parentraw)==c['e6_forward_pin'],'bound forward')
            forward=np.frombuffer(parentraw,dtype='<f8').reshape(n,50)
            actions=archive.read(c['e6_actions_entry']);need(pin(actions)==c['e6_actions_pin'],'bound actions')
            for i in range(n):
                gap=float(forward[i,actions[i]])-float(forward[i,1])
                if flags[start+i]&4:
                    rows.append(np.r_[xs[i],1.]);bounds.append(gap-p['margin'])
                if start+i==selected['global_row']:
                    need(hashlib.sha256(raw[i*680:(i+1)*680]).hexdigest()==selected['x85_sha256'],'selected X85 identity')
                    need(gap==selected['Q_gap'],'selected original Q gap')
                    target=np.r_[xs[i],1.];lower=gap+p['margin']
            start+=n
    need(start==76984 and len(rows)==22545 and target is not None,'complete fixed design')
    return np.asarray(rows),np.asarray(bounds),target,lower

def gradient_fit(name,H,b,x,lower,p,np,minimize):
    started=time.monotonic();cpu=time.process_time();counts={'updates':0,'gradient_calls':0,'gradient_rows':0}
    rng=np.random.default_rng(p['training_seed']);u=rng.normal(0.,.001,86);u[-1]=.05
    initial=u.copy();first=np.zeros(86);second=np.zeros(86);trace=[]
    mode='relu' if name=='bp_relu' else 'linear'
    lam=p['l2_lambda'];n=len(H);order=rng.permutation(n);cursor=0
    def fg(w,HH=H,bb=b):
        need(time.monotonic()-started<p['per_method_wall_cap_seconds'],'gradient method wall cap')
        z=HH@w;zt=float(x@w)
        if mode=='relu':
            prediction=np.maximum(z,0.);target_prediction=max(zt,0.)
            derivative=(z>0).astype(float);target_derivative=float(zt>0)
        else:prediction=z;target_prediction=zt;derivative=1.;target_derivative=1.
        e=np.maximum(prediction-bb,0.);et=max(lower-target_prediction,0.)
        loss=float(e@e/len(HH)+et*et+.5*lam*(w@w))
        grad=2*(HH.T@(e*derivative))/len(HH)-2*et*target_derivative*x+lam*w
        counts['gradient_calls']+=1;counts['gradient_rows']+=len(HH)+1
        return loss,grad
    for step in range(1,p['adam_steps']+1):
        if cursor>=n:order=rng.permutation(n);cursor=0
        batch=order[cursor:cursor+p['batch_size']];cursor+=len(batch)
        loss,g=fg(u,H[batch],b[batch]);first=.9*first+.1*g;second=.999*second+.001*g*g
        u-=p['learning_rate']*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
        counts['updates']+=1
        if step%1000==0:trace.append({'step':step,'full_loss':fg(u)[0]})
    opt=minimize(fg,u,jac=True,method='L-BFGS-B',options={'maxiter':p['lbfgs_maxiter'],'ftol':1e-15,'gtol':1e-12,'maxls':40})
    u=np.asarray(opt.x,dtype=np.float64);final_loss,grad=fg(u)
    return u,{'method':name,'mode':mode,'initial_u_sha256':hashlib.sha256(initial.astype('<f8').tobytes()).hexdigest(),
              'adam_trace':trace,'optimizer_success':bool(opt.success),'optimizer_status':int(opt.status),
              'optimizer_message':str(opt.message),'lbfgs_iterations':int(opt.nit),'final_loss':final_loss,
              'gradient_inf_norm':float(np.max(np.abs(grad))),**counts,
              'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu}

def main():
    wall,cpu=time.monotonic(),time.process_time()
    raw=(ROOT/'FIT_PROTOCOL.json').read_bytes();p=json.loads(raw)
    out=Path(p['output']);out.mkdir(parents=True,exist_ok=False)
    result={'completed':False,'protocol':pin(raw),'arms':{},'development_only':True,'fresh_generated':0}
    try:
        for path,identity in p['inputs'].items():need(file_pin(path)==identity,'input pin '+path)
        import numpy as np
        import scipy
        from scipy.optimize import linprog,minimize
        H,b,x,lower=design(p,np)
        need(H.shape==(22545,86),'frozen harm matrix')
        result['design']={'harm_rows':len(H),'target_rows':1,'trainable_parameters':86,'stored_parameter_words':87,
                          'alpha_fixed':1,'H_f64_sha256':hashlib.sha256(H.astype('<f8').tobytes()).hexdigest(),
                          'bounds_f64_sha256':hashlib.sha256(b.astype('<f8').tobytes()).hexdigest(),
                          'target_lower':lower,'margin':p['margin'],'new_teacher_labels':0,
                          'shared_prior_teacher_value_words':153968}
        result['runtime']={'numpy':np.__version__,'scipy':scipy.__version__,
                           'thread_environment':{k:os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')}}
        for name in p['arms']:
            start=time.monotonic();startcpu=time.process_time()
            try:
                if name=='lp_linf':
                    A=np.zeros((len(H)+173,87));rhs=np.zeros(len(H)+173)
                    A[:len(H),:86]=H;rhs[:len(H)]=b
                    A[len(H),:86]=-x;rhs[len(H)]=-lower
                    A[len(H)+1:len(H)+87,:86]=np.eye(86)
                    A[len(H)+87:,:86]=-np.eye(86)
                    A[len(H)+1:,86]=-1.
                    objective=np.zeros(87);objective[-1]=1.
                    opt=linprog(objective,A_ub=A,b_ub=rhs,bounds=[(None,None)]*86+[(0.,None)],method='highs-ds',
                                options={'time_limit':p['per_method_wall_cap_seconds'],'presolve':True,
                                         'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
                    info={'method':name,'optimizer_calls':1,'optimizer_success':bool(opt.success),'status':int(opt.status),
                          'message':str(opt.message),'iterations':int(opt.nit),
                          'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-startcpu}
                    if not opt.success:
                        result['arms'][name]=info;save(out/(name+'_RESULT.json'),jb(info));continue
                    u=np.asarray(opt.x[:86],dtype=np.float64);info['minimum_linf_objective']=float(opt.fun)
                    info['max_linear_constraint_residual']=float(np.max(A@opt.x-rhs))
                    del A,rhs
                else:u,info=gradient_fit(name,H,b,x,lower,p,np,minimize)
                need(u.shape==(86,) and np.isfinite(u).all(),'finite86 candidate')
                z=H@u;zt=float(x@u)
                info.update(direction_linf=float(np.max(np.abs(u))),direction_l2=float(np.linalg.norm(u)),
                            harm_preactivation_constraints_violated=int(np.sum(z>b)),
                            maximum_harm_preactivation_violation=float(np.max(z-b)),
                            target_preactivation=zt,target_margin_residual=zt-lower,
                            actual_relu_target_gain=max(zt,0.),alpha=1.,
                            scope='Construction diagnostics only. Scalar gate actions and exact DP must qualify independently.')
                params=u.astype('<f8').tobytes()+struct.pack('<d',1.)
                info['parameters']=save(out/(name+'_PARAMETERS.f64le'),params)
                info['result']=save(out/(name+'_RESULT.json'),jb(info))
                result['arms'][name]=info
                print(json.dumps({'arm':name,'parameter_sha256':info['parameters']['sha256'],
                                  'target_margin_residual':info['target_margin_residual'],
                                  'harm_constraint_violations':info['harm_preactivation_constraints_violated']}),flush=True)
            except BaseException as e:
                info={'method':name,'completed':False,'error':{'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()},
                      'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-startcpu}
                result['arms'][name]=info;save(out/(name+'_FAILURE.json'),jb(info))
        result['completed']=True
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    result.update(wall_seconds=time.monotonic()-wall,cpu_seconds=time.process_time()-cpu)
    identity=save(out/'RESULT.json',jb(result))
    print(json.dumps({'completed':result['completed'],'result':identity,'arms':{k:{q:v.get(q) for q in ('optimizer_success','target_margin_residual','harm_preactivation_constraints_violated','wall_seconds')} for k,v in result['arms'].items()}}),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
