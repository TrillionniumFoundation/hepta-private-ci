"""One fixed-BP4 Q147 projection and one original-Actor design161 evaluation.

All data are immutable, already-exposed design artifacts. No model training,
new worlds, selection on fresh128, live mutation, or second solver invocation.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse,ast,copy,gzip,hashlib,io,json,os,resource,signal,sys,time,traceback
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from scipy.optimize import minimize
from tensor_io import decode_f32,encode_f32,physical_template
from original import definitions
from environment_profile import collect
from fixed_value_core import prepare_law,verify_baseline,evaluate
from rigorous_tanh import tangent_interval

SM=F(1,2**14);DM=F(1,2**15);RESERVE=F(1,2**32)
LAWS=('independent','learned')
ROOT=Path(__file__).resolve().parents[1]
BOOT=time.monotonic()
COST={'solver_calls':0,'target_backward_calls':0,'candidate_actor_calls':0,
      'new_worlds':0,'entropy':0,'fresh128_reads':0,'A3_reads':0}

def need(v,s):
    if not v:raise ValueError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):
    if isinstance(x,F):return {'exact':[hex(x.numerator),hex(x.denominator)],'value':float(x)}
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    raise TypeError(type(x))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=enc).encode()
def save(name,obj):
    raw=canonical(obj)+b'\n'
    if str(name).endswith('.gz'):raw=gzip.compress(raw,mtime=0)
    return write(name,raw)
def write(name,raw):
    p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}
def arrays(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def save_arrays(name,**kw):
    b=io.BytesIO();np.savez_compressed(b,**kw);return write(name,b.getvalue())
def fr(x):return F(float(x))
def dot(a,b):return sum((fr(x)*fr(y) for x,y in zip(a,b)),F(0))
def dot_delta(h,a,b):return sum((fr(x)*(fr(y)-fr(z)) for x,y,z in zip(h,a,b)),F(0))
def norm2(a,b):return sum(((fr(x)-fr(y))**2 for x,y in zip(np.ravel(a),np.ravel(b))),F(0))
def head(net):return np.c_[np.asarray(net['w2'],np.float64),np.asarray(net['b2'],np.float64)]
def eq(a,b):
    a=np.asarray(a,np.float64);b=np.asarray(b,np.float64)
    return a.shape==b.shape and a.tobytes()==b.tobytes()

class Reader:
    def __init__(self,p):
        self.root=Path(p['data_root']).resolve();self.ledger=[];self.role='preflight'
        raw=Path(p['science_manifest_path']).read_bytes()
        need(sha(raw)==p['science_manifest_sha256'],'master scientific manifest')
        rr=json.loads(raw)['files'];self.rows={r['path']:r for r in rr}
        need(len(self.rows)==len(rr),'unique manifest files')
    def raw(self,name):
        rel=Path(name);path=self.root/rel
        need(name in self.rows and not rel.is_absolute() and '..' not in rel.parts,'pinned relative input')
        need(path.resolve().is_relative_to(self.root) and not path.is_symlink(),'contained regular input')
        a=path.stat();raw=path.read_bytes();b=path.stat();r=self.rows[name]
        need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'stable input')
        need((len(raw),sha(raw))==(r['bytes'],r['sha256']),'input digest '+name)
        self.ledger.append({**r,'role':self.role});return raw
    def obj(self,name):
        raw=self.raw(name);return json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw)
    def arr(self,name):return arrays(self.raw(name))

def actor_factory(reader):
    pins=reader.obj('inputs/original_sources/ORIGINAL_SOURCE_PINS.json');raw={}
    for name in ('legacy_task.py','joint_task.py','joint_deploy.py'):
        raw[name]=reader.raw('inputs/original_sources/'+name)
        need((len(raw[name]),sha(raw[name]))==(pins[name]['bytes'],pins[name]['sha256']),'original Actor closure')
    old=definitions(raw['legacy_task.py'],('public_features',),{'np':np},'pinned/legacy_task.py')['public_features']
    pub=definitions(raw['joint_task.py'],('public_features',),{'np':np,'legacy_public_features':old},'pinned/joint_task.py')['public_features']
    tree=ast.parse(raw['joint_deploy.py'].decode())
    nodes=[n for n in tree.body if getattr(n,'name',None) in ('prior_mass','NumpyPolicy') or isinstance(n,ast.Assign)]
    cl=next(n for n in nodes if isinstance(n,ast.ClassDef))
    pred=next(n for n in cl.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
    need(sum(isinstance(n,ast.MatMult) for n in ast.walk(pred))==2,'original two MatMult nodes unchanged')
    ns={'np':np,'public_features':pub};exec(compile(ast.Module(body=nodes,type_ignores=[]),'pinned/joint_deploy.py','exec'),ns)
    return ns['NumpyPolicy']

def prepare(reader,p):
    d='output/candidate_04/'
    manifest=reader.obj(d+'TRAIN_INPUT_MANIFEST.json')
    need({x['path'] for x in manifest['files']}=={'R_HEAD.npz','REPRESENTATIONS.npz','GROUPS.json'},'same narrow round inputs')
    raw={}
    for item in manifest['files']:
        raw[item['path']]=reader.raw(d+'train_inputs/'+item['path'])
        need((len(raw[item['path']]),sha(raw[item['path']]))==(item['bytes'],item['sha256']),'round input pin')
    rr=arrays(raw['R_HEAD.npz']);x=arrays(raw['REPRESENTATIONS.npz']);groups=json.loads(raw['GROUPS.json'])
    need(set(rr)=={'head'} and set(x)=={'hidden49','masks'},'narrow input schema')
    R=rr['head'];H=x['hidden49'];masks=x['masks'];payload=reader.obj(d+'STATE_CONSTRAINTS.private.json.gz')
    need(R.shape==(4,49) and R.dtype==np.float64,'R196')
    need(H.shape==(272,49) and H.dtype==np.float64 and np.isfinite(H).all() and np.all(np.abs(H)<=1) and np.all(H[:,-1]==1),'H272x49')
    need(masks.shape==(272,6) and masks.dtype==bool,'masks')
    need(groups['choices']==payload['choices'] and groups['comparison_constraints']==payload['comparison_constraints']==981,'same fixed comparisons')
    need(len(payload['ids'])==len(set(payload['ids']))==272 and len(groups['choices'])==272 and payload['total_constraints']==1526,'same1526')
    rb=reader.raw('inputs/models/robust_f32.safetensors');bb=reader.raw(d+'CANDIDATE_FROZEN.safetensors')
    need(sha(rb)==p['R_sha256'] and sha(bb)==p['BP4_sha256'],'model pins')
    rn=decode_f32(rb);bn=decode_f32(bb);B=head(bn)
    need(eq(head(rn),R),'R input matches exact complete stored model')
    need(eq(rn['w1'],bn['w1']) and eq(rn['b1'],bn['b1']),'same body')
    write('output/FALLBACK_BP4.safetensors',bb)
    save('output/DEFAULT_SELECTION.json',{'selection':'BP4','sha256':sha(bb),'live_mutation':False})
    index=reader.obj('SANITIZED_WORLD_INDEX.json');need(index['world_count']==161 and index['states']==71433,'frozen161')
    states={s['global_state']:s for s in payload['states']};selected_q=np.empty((272,6));Ht=np.empty_like(H)
    world_index={r['key']:r for r in index['worlds']}
    cache={};seen=[];rows=[]
    for gi,g in enumerate(groups['choices']):
        need(g['group']==gi and g['members'],'group identity');i=g['members'][0];h=H[i];mask=masks[i]
        need(g['global_members']==[payload['ids'][j] for j in g['members']],'global/local mapping')
        for j in g['members']:
            seen.append(j);need(eq(H[j],h) and np.array_equal(masks[j],mask),'same exact hidden/mask alias')
        need(g['key_sha256']==sha(h.tobytes()+mask.tobytes()),'group key')
        safe=set(g['safe']);w=g['witness'];legal=np.flatnonzero(mask).tolist()
        need(w in safe and safe<=set(legal),'fixed safe witness')
        for j in g['members']:
            s=states[payload['ids'][j]];key=s['world'];local=s['state']
            need(key in world_index and 0<=local<world_index[key]['states'] and world_index[key]['offset']+local==payload['ids'][j],'fixed selected world/state identity')
            if key not in cache:
                cache[key]=(reader.arr(d+'replay/'+key+'.npz'),reader.arr('output/migration/'+key+'.npz'))
            saved,migration=cache[key];selected_q[j]=saved['q'][local];Ht[j]=migration['target_hidden49'][local]
        rows.extend((i,w,u) for u in legal if u not in safe)
    need(sorted(seen)==list(range(272)) and len(rows)==981,'complete disjoint fixed rows')
    need(np.isfinite(Ht).all() and np.all(np.abs(Ht)<=1) and np.all(Ht[:,-1]==1),'saved current-platform hidden49')
    intervals=[tangent_interval(dot(h,B[3])) for h in H]
    COST['rigorous_fixed_B_tanh_intervals']=len(intervals)
    save('output/FIXED_B_TANH_INTERVALS.json',{'intervals':intervals,'function':'tanh(z/2)','source':'pinned rigorous_tanh rational Taylor enclosures','fixed_B':'deployed F32 BP4'})
    A=np.zeros((len(rows),147));const=[];const_hi=[];actor_const=[];sparse=[]
    for k,(i,w,u) in enumerate(rows):
        c=F(0);beta=0
        for sign,action in ((1,w),(-1,u)):
            if action in (1,2,3):A[k,(action-1)*49:action*49]+=sign*H[i]
            else:
                c+=sign*fr(selected_q[i,action])
                beta+=sign*({0:0,4:-1,5:1}[action])
        lo,hi=intervals[i]['t_lo'],intervals[i]['t_hi']
        const.append(beta*(lo if beta>=0 else hi));const_hi.append(beta*(hi if beta>=0 else lo));actor_const.append(c)
        sparse.append([(j,fr(v)) for j,v in enumerate(A[k]) if v])
    margins=[sum((v*fr(B[:3].ravel()[j]) for j,v in sp),c) for sp,c in zip(sparse,const)]
    original_margins=[fr(selected_q[i,w])-fr(selected_q[i,u]) for i,w,u in rows]
    trust=max(abs(dot_delta(H[g['members'][0]],B[3],R[3])) for g in groups['choices'])
    need(min(margins)>=SM+RESERVE and min(original_margins)>=SM and norm2(B,R)<=16 and trust<=1,'BP4 feasible unchanged SM plus explicit reserve')
    save('output/PRE_SOLVER.json',{'states':272,'groups':272,'score_comparisons':981,'trust_constraints':544,'radius_constraints':1,'total_constraints':1526,
        'fixed_B_role':'actual deployed F32 BP4 words lifted exactly to F64; not precast BP4 theta',
        'stored_H_BP4_min_margin_rigorous_lower_bound':min(margins),'saved_original_Actor_BP4_min_margin':min(original_margins),
        'original_SM':SM,'solver_numerical_reserve':RESERVE,'deployed_DM':DM,
        'BP4_total_head_squared_norm':norm2(B,R),'BP4_Q147_squared_norm':norm2(B[:3],R[:3]),'fixed_B49_squared_norm':norm2(B[3],R[3]),'fixed_B_trust':trust,
        'H_migration_max_exact_difference':max(abs(fr(a)-fr(b)) for a,b in zip(H.ravel(),Ht.ravel())),
        'training_cost_inherited':'B49 and warm start inherited from historical BP4 training; this does not replace or erase that cost',
        'terminal_constants':'rigorous rational lower/upper enclosures of tanh(exact source-H dot deployed-B / 2); saved Actor terminal words used only for deployment-error checks'})
    return R,B,H,Ht,masks,groups,payload,selected_q,rows,A,sparse,const,const_hi,actor_const,rn,bn,index

def solve_once(R,B,A,sparse,const,const_hi,p):
    qref=R[:3].ravel();q0=B[:3].ravel();b=np.asarray([float(SM+RESERVE-c) for c in const])
    active=np.flatnonzero(np.any(A!=0,axis=1));fixed=np.flatnonzero(~np.any(A!=0,axis=1))
    need(all(const[k]>=SM+RESERVE for k in fixed),'constant terminal comparisons')
    matrix=A[active];rhs=b[active];t0=time.monotonic();counter={'iterations':0}
    def f(q):d=q-qref;return .5*float(d@d)
    def jac(q):return q-qref
    def con(q):return matrix@q-rhs
    def cjac(q):return matrix
    def cb(q):
        counter['iterations']+=1
        with (ROOT/'output/SOLVER_TRACE.jsonl').open('ab') as stream:
            stream.write(canonical({'iteration':counter['iterations'],'objective':f(q),'minimum_constraint':float(con(q).min()),'wall_seconds':time.monotonic()-t0})+b'\n')
    def timeout(signum,frame):raise TimeoutError('single solve wall limit')
    before=signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,p['limits']['solver_wall_seconds'])
    COST['solver_calls']+=1;need(COST['solver_calls']==1,'one solver call')
    save('output/SOLVER_STARTED.json',{'solver_calls':1,'method':'SLSQP','maxiter':p['solver']['maxiter'],'ftol':p['solver']['ftol'],
        'warm_start':'stored F32 BP4 Q147','jacobian':'explicit quadratic/linear; no target-network derivative',
        'radius_treatment':'projection subproblem; complete exact radius gate retained and checked afterward'})
    try:r=minimize(f,q0,jac=jac,method='SLSQP',constraints=[{'type':'ineq','fun':con,'jac':cjac}],callback=cb,
                   options={'maxiter':p['solver']['maxiter'],'ftol':p['solver']['ftol'],'disp':False})
    finally:signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,before)
    q=np.asarray(r.x,np.float64);lam=np.asarray(getattr(r,'multipliers',np.empty(0)),np.float64)
    save_arrays('output/SOLVER_OUTPUT.npz',Q=q.reshape(3,49),multipliers=lam,active_rows=active)
    save('output/SOLVER_RESULT.json',{'success':bool(r.success),'status':int(r.status),'message':str(r.message),'iterations':int(r.nit),
        'function_evaluations':int(r.nfev),'jacobian_evaluations':int(r.njev),'wall_seconds':time.monotonic()-t0,'solver_calls':1,
        'numerical_objective':f(q),'minimum_numerical_constraint':float(con(q).min()),'multipliers_count':len(lam)})
    need(q.shape==(147,) and np.isfinite(q).all(),'finite raw solver endpoint')
    certificate={'scope':'weak-duality bound for an outer relaxation of original SM and exact fixed deployed BP4 B, using rigorous terminal upper enclosures; not global NDU or unfrozen network optimum',
                 'candidate_Q_objective':norm2(q,qref)/2,'solver_success':bool(r.success),
                 'candidate_not_yet_certified_primal_feasible':True}
    if len(lam)==len(active) and np.isfinite(lam).all():
        l=[max(F(0),fr(v)) for v in lam];vec=[F(0)]*147;lb=F(0)
        for v,k in zip(l,active):
            bx=SM-const_hi[k]-sum((a*fr(qref[j]) for j,a in sparse[k]),F(0));lb+=v*bx
            for j,a in sparse[k]:vec[j]+=v*a
        lb-=sum((v*v for v in vec),F(0))/2
        certificate.update({'lower_bound_Q_objective':lb,'candidate_objective_minus_lower_bound':norm2(q,qref)/2-lb,
            'dual_nonnegative':True,'negative_multiplier_clipping_is_verification_not_another_solve':True})
    else:certificate['dual_bound_available']=False
    save('output/DUAL_BOUND_EXACT.json',certificate)
    return q.reshape(3,49),bool(r.success),certificate

def verify_rounding(Q,R,B,H,Ht,rows,sparse,const,actor_const,payload,groups):
    Q32=Q.astype('<f4').astype(np.float64);before=Q.ravel();after=Q32.ravel();checks=[]
    gamma=F(100,2**53-100);tiny=F(100,2**1074)/(1-F(100,2**53))
    for k,(i,w,u) in enumerate(rows):
        m=sum((a*fr(before[j]) for j,a in sparse[k]),const[k])
        mf=sum((a*fr(after[j]) for j,a in sparse[k]),const[k])
        e=F(0);dotbound=F(0)
        for action in (w,u):
            if action not in (1,2,3):continue
            a=action-1
            e+=sum((abs(fr(h)) * abs(fr(y)-fr(x))+abs(fr(ht)-fr(h))*abs(fr(y)) for h,ht,x,y in zip(H[i],Ht[i],Q[a],Q32[a])),F(0))
            dotbound+=gamma*sum((abs(fr(h)*fr(y)) for h,y in zip(Ht[i],Q32[a])),F(0))+tiny
        terminal_error=max(F(0),const[k]-actor_const[k])
        checks.append({'row':k,'global_state':payload['ids'][i],'witness':w,'unsafe':u,'continuous_stored_H_margin_lower_bound':m,
            'F32_stored_H_margin_lower_bound':mf,'parameter_rounding_plus_hidden_migration_bound':e,'F64_linear_dot_bound':dotbound,
            'terminal_real_enclosure_to_saved_Actor_word_bound':terminal_error,
            'certified_current_platform_linear_margin_lower_bound':m-e-dotbound-terminal_error,
            'continuous_SM_pass':m>=SM,'F32_stored_H_SM_pass':mf>=SM,'F32_stored_H_DM_pass':mf>=DM,
            'certified_DM_pass':m-e-dotbound-terminal_error>=DM})
    theta=np.vstack((Q,B[3]));theta32=np.vstack((Q32,B[3]));trust=max(abs(dot_delta(H[g['members'][0]],B[3],R[3])) for g in groups['choices'])
    result={'all_original_SM_pass':all(c['continuous_SM_pass'] for c in checks),
        'all_F32_stored_H_SM_pass':all(c['F32_stored_H_SM_pass'] for c in checks),
        'all_F32_stored_H_DM_pass':all(c['F32_stored_H_DM_pass'] for c in checks),'all_rounding_bounds_DM_pass':all(c['certified_DM_pass'] for c in checks),
        'continuous_radius_pass':norm2(theta,R)<=16,'F32_radius_pass':norm2(theta32,R)<=16,'all_544_fixed_B_trust_pass':trust<=1,
        'continuous_total_head_objective':norm2(theta,R)/2,'F32_total_head_objective':norm2(theta32,R)/2,
        'BP4_total_head_objective':norm2(B,R)/2,'strict_F32_norm_improvement':norm2(theta32,R)<norm2(B,R),
        'maximum_actual_parameter_rounding_error':max(abs(fr(x)-fr(y)) for x,y in zip(before,after)),
        'scope':'exact rational stored-word calculations and rigorous tanh intervals; linear F64 dot bound uses gamma100 plus underflow allowance. Current-platform H is pinned prior migration. Deployment explicitly includes the terminal interval-to-saved-Actor difference; full Actor bit-equality is an independent gate.',
        'rows':checks}
    result['all_1526_deployment_constraints_pass']=result['all_F32_stored_H_DM_pass'] and result['F32_radius_pass'] and result['all_544_fixed_B_trust_pass']
    save('output/ROUNDING_AND_PRIMAL_EXACT.json',result);return Q32,result

def decode_saved_values(obj):
    table=[F(int(v[0],16),int(v[1],16)) for v in obj['table']]
    need(set(obj['indices'])==set(LAWS),'two saved BP4 laws')
    return {law:[table[int(i)] for i in obj['indices'][law]] for law in LAWS}

def full_replay(reader,model,index,payload,p):
    Actor=actor_factory(reader);actor=Actor(model);world_reports=[];selected={};selected_masks={}
    selected_ids=set(payload['ids']);nstate=0;root_pass=True;floor_pass=True;fixed_pass=True
    sums={stratum:{law:{'worlds':0,'better':0,'equal':0,'worse':0,'sum_root_delta_BP4':F(0),'sum_root_delta_parent':F(0),'sum_root_delta_R':F(0),'negative_states_BP4':0} for law in LAWS} for stratum in ('old33','new128')}
    for item in index['worlds']:
        need(time.monotonic()-BOOT<p['limits']['worker_wall_seconds'],'total worker wall')
        key=item['key'];world=reader.obj('inputs/worlds/'+key+'/WORLD.private.json.gz');n=len(world['states'])
        need(n==item['states'] and nstate==item['offset'] and world['root']==item['root'],'full world scope')
        identity=sha(canonical({k:world[k] for k in ('public','states','masks','root','raw_laws')}))
        need(identity==item['state_mask_law_identity'],'frozen state/mask/law identity')
        old=reader.arr('output/candidate_04/replay/'+key+'.npz');migration=reader.arr('output/migration/'+key+'.npz')
        bv=decode_saved_values(reader.obj('output/candidate_04/replay/'+key+'.values.private.json.gz'))
        baseline=reader.obj('inputs/worlds/'+key+'/VALUES.private.json.gz')
        masks=np.asarray(world['masks'],bool);q=np.empty((n,6));belief=np.empty(n);logit=np.empty(n)
        for i,state in enumerate(world['states']):
            need(COST['candidate_actor_calls']<71433,'exact Actor budget');pred=actor.predict(world['public'],state);COST['candidate_actor_calls']+=1
            q[i]=pred['q'];belief[i]=pred['belief'];logit[i]=pred['logit']
            need(eq(pred['mass'],migration['mass'][i]) and eq(pred['bank'],migration['bank'][i]),'body physical outputs unchanged')
            need(eq(q[i,[0,4,5]],old['q'][i,[0,4,5]]) and eq(belief[i],old['belief'][i]) and eq(logit[i],old['logit'][i]),'fixed B terminal behavior bit equality')
            if nstate+i in selected_ids:
                selected[nstate+i]=q[i].copy();selected_masks[nstate+i]=masks[i].copy()
        need(np.isfinite(q).all(),'finite actual original Actor outputs')
        actions=np.where(masks,q,-np.inf).argmax(1).astype(np.uint8)
        need(np.array_equal(np.where(masks,old['q'],-np.inf).argmax(1),old['actions']),'saved BP4 legal first argmax')
        report={'world':key,'stratum':item['stratum'],'states':n,'action_changes_from_BP4':int(np.sum(actions!=old['actions'])),'laws':{}}
        saved_values={}
        for lawname in LAWS:
            law=prepare_law(world['raw_laws'][lawname],world['states'],world['masks'],COST)
            verify_baseline(law,old['actions'].astype(int).tolist(),bv[lawname],COST)
            v=evaluate(law,actions.astype(int).tolist(),COST,322,142866);saved_values[lawname]=[str(x) for x in v]
            parent=list(map(F,baseline[lawname]['parent']));r=list(map(F,baseline[lawname]['robust_f32']));root=world['root']
            ds=[a-b for a,b in zip(v,bv[lawname])];d=ds[root];fl=max(parent[root],r[root]);floor_pass &= v[root]>=fl;root_pass &= d>=0
            row={'root_value':v[root],'BP4_root_value':bv[lawname][root],'root_delta_BP4':d,'root_delta_parent':v[root]-parent[root],
                 'root_delta_R':v[root]-r[root],'original_floor_delta':v[root]-fl,'states_below_BP4':sum(x<0 for x in ds),'minimum_state_delta_BP4':min(ds)}
            report['laws'][lawname]=row;s=sums[item['stratum']][lawname];s['worlds']+=1;s['better']+=d>0;s['equal']+=d==0;s['worse']+=d<0
            for nm in ('BP4','parent','R'):s['sum_root_delta_'+nm]+=row['root_delta_'+nm]
            s['negative_states_BP4']+=row['states_below_BP4']
        save_arrays('output/replay/'+key+'.npz',q=q,belief=belief,logit=logit,actions=actions)
        save('output/replay/'+key+'.values.private.json.gz',saved_values)
        world_reports.append(report);nstate+=n
        with (ROOT/'output/EVALUATION_PROGRESS.jsonl').open('ab') as f:f.write(canonical({'worlds':len(world_reports),'states':nstate,'wall_seconds':time.monotonic()-BOOT})+b'\n')
    need(nstate==71433 and len(world_reports)==161 and set(selected)==selected_ids,'full161 completed')
    states={s['global_state']:s for s in payload['states']};actual=[]
    for g in payload['choices']:
        for global_id in g['global_members']:
            q=selected[global_id];safe=set(g['safe']);state=states[global_id]
            legal=np.flatnonzero(selected_masks[global_id]).astype(int).tolist()
            need(legal==[int(x['action']) for x in state['advantages']],'frozen advantages legal list equals actual graph mask')
            winner=min(legal,key=lambda k:(-float(q[k]),k));fixed_pass &= winner in safe
            for u in legal:
                if u not in safe:actual.append(fr(q[g['witness']])-fr(q[u]))
    need(len(actual)==981,'same actual981 comparisons')
    for bylaw in sums.values():
        for s in bylaw.values():
            for nm in ('BP4','parent','R'):s['mean_root_delta_'+nm]=s.pop('sum_root_delta_'+nm)/s['worlds']
    result={'all_161x2_roots_not_worse_than_BP4':bool(root_pass),'all_original_parent_R_root_floors_pass':bool(floor_pass),
        'actual_selected_minimum_margin':min(actual),'actual_selected_DM_pass':min(actual)>=DM and bool(fixed_pass),
        'all_fixed_B_terminal_outputs_bit_equal':True,'complete_worlds':161,'complete_states':71433,'strata':sums,'worlds':world_reports,
        'scope':'original Python Actor, F32 storage lifted to F64 arithmetic; exact normalized stored-law finite DAG; exposed161 design only; no native HIA Actor claim'}
    save('output/FULL_ACTOR_FINITE_GRAPH_RESULT.json',result);return result

def main(protocol_path,expected):
    raw=Path(protocol_path).read_bytes();need(sha(raw)==expected,'protocol hash');p=json.loads(raw)
    need(str(ROOT)==p['execution_root'],'execution root')
    for name,pin in p['source_pins'].items():need(sha((ROOT/name).read_bytes())==pin,'source identity '+name)
    (ROOT/'output').mkdir(exist_ok=False);reader=Reader(p);report={};started=time.monotonic()
    try:
        profile=collect(False);need(profile==reader.obj('NUMERIC_PROFILE_FROZEN.json')['actor'],'same exact original Actor numeric profile')
        save('output/NUMERIC_PROFILE.json',profile);reader.role='fixed_161_solver_inputs'
        R,B,H,Ht,masks,groups,payload,savedq,rows,A,sparse,const,const_hi,actor_const,rn,bn,index=prepare(reader,p)
        Q,success,dual=solve_once(R,B,A,sparse,const,const_hi,p)
        Q32,cert=verify_rounding(Q,R,B,H,Ht,rows,sparse,const,actor_const,payload,groups)
        feasible=cert['all_original_SM_pass'] and cert['continuous_radius_pass'] and cert['all_544_fixed_B_trust_pass']
        optimality={'continuous_original_SM_primal_certified':bool(feasible),'scope':'conditional fixed-B problem only; reserve/enclosure gap is retained'}
        if feasible:
            ub=norm2(Q,R[:3])/2;optimality['valid_continuous_Q_upper_bound']=ub
            if 'lower_bound_Q_objective' in dual:
                lb=dual['lower_bound_Q_objective'];need(ub>=lb,'weak duality consistency')
                optimality.update({'valid_Q_lower_bound':lb,'certified_Q_optimality_gap':ub-lb,
                    'valid_complete_head_upper_bound':ub+norm2(B[3],R[3])/2,'valid_complete_head_lower_bound':lb+norm2(B[3],R[3])/2})
        optimality['F32_original_SM_primal_certified']=cert['all_F32_stored_H_SM_pass'] and cert['F32_radius_pass'] and cert['all_544_fixed_B_trust_pass']
        save('output/CONDITIONAL_OPTIMALITY_CERTIFICATE.json',optimality)
        template=reader.obj('inputs/parent_template.private.json.gz');model=copy.deepcopy(template);model['network']=copy.deepcopy(bn)
        model['network']['w2'][:3]=Q32[:,:48].tolist();model['network']['b2'][:3]=Q32[:,48].tolist()
        blob,mapping=encode_f32(model);candidate=write('output/CANDIDATE_FROZEN.safetensors',blob)
        decoded=decode_f32(blob);need(eq(head(decoded)[3],B[3]) and eq(decoded['w1'],rn['w1']) and eq(decoded['b1'],rn['b1']),'F32 fixed B and body')
        model['network']=decoded;save('output/CANDIDATE_FREEZE.json',{**candidate,'mapping':mapping,'Actor_calls_before_freeze':COST['candidate_actor_calls'],
            'fixed_B_sha256':sha(B[3].astype('<f4').tobytes()),'physical_template_sha256':sha(canonical(physical_template(model)))})
        reader.role='post_freeze_original_Actor_and_exact_finite_graph'
        quality=full_replay(reader,model,index,payload,p)
        geometry=all(cert[k] for k in ('all_original_SM_pass','all_rounding_bounds_DM_pass','all_1526_deployment_constraints_pass','continuous_radius_pass','strict_F32_norm_improvement'))
        adopted=bool(success and geometry and quality['actual_selected_DM_pass'] and quality['all_161x2_roots_not_worse_than_BP4'] and quality['all_original_parent_R_root_floors_pass'])
        need(collect(False)==profile,'numeric profile unchanged')
        report={'status':'COMPLETE_ONE_SOLVE_ONE_FULL_REPLAY','selected':'conditional_Q147' if adopted else 'BP4',
            'candidate_sha256':candidate['sha256'],'selected_sha256':candidate['sha256'] if adopted else p['BP4_sha256'],
            'solver_success':success,'geometry_gate':bool(geometry),'root_quality_gate':quality['all_161x2_roots_not_worse_than_BP4'],
            'original_floor_gate':quality['all_original_parent_R_root_floors_pass'],'actual_DM_gate':quality['actual_selected_DM_pass'],
            'live_model_mutated':False,'automatic_fallback_to_pinned_BP4':not adopted,'no_second_solver_or_candidate':True,
            'not_a_generalization_or_global_NDU_optimum_claim':True}
        code=0
    except BaseException as e:
        report={'status':'FAILED_FALLBACK_BP4','selected':'BP4','selected_sha256':p['BP4_sha256'],'error':repr(e),'traceback':traceback.format_exc(),
                'live_model_mutated':False,'no_retry_under_this_protocol':True};code=1
    report.update({'cost':COST,'wall_seconds':time.monotonic()-started,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'protocol_sha256':expected})
    save('output/READ_LEDGER.json',{'files':reader.ledger});save('output/RESULT.json',report)
    files=[{'path':str(f.relative_to(ROOT)),'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())} for f in sorted((ROOT/'output').rglob('*')) if f.is_file()]
    save('OUTPUT_MANIFEST.json',{'files':files});print(json.dumps(report,default=enc,sort_keys=True),flush=True);return code

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);args=ap.parse_args()
    raise SystemExit(main(args.protocol,args.protocol_sha256))
