"""One frozen-support exact KKT reconstruction; no new Actor or gradient training."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,importlib.util,io,json,os,resource,struct,sys,time
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,why):
    if not x:raise ValueError(why)
def enc(x):
    if isinstance(x,F):return {'exact':[hex(x.numerator),hex(x.denominator)],'value':float(x)}
    raise TypeError(type(x).__name__)
def exact(x):return F(*(int(v,16) for v in x['exact']))
def save(root,name,obj):
    raw=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False,default=enc)+'\n').encode()
    with (root/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}
def solve(a,b):
    n=len(b);m=[list(row)+[v] for row,v in zip(a,b)]
    for j in range(n):
        pivot=next((i for i in range(j,n) if m[i][j]),None)
        need(pivot is not None,'singular fixed Gram matrix')
        m[j],m[pivot]=m[pivot],m[j];scale=m[j][j];m[j]=[v/scale for v in m[j]]
        for i in range(n):
            if i!=j:
                c=m[i][j];m[i]=[x-c*y for x,y in zip(m[i],m[j])]
    return [m[i][-1] for i in range(n)]
def run(path,digest):
    t=time.monotonic();raw=Path(path).read_bytes();need(sha(raw)==digest,'protocol SHA')
    p=json.loads(raw);root=Path(p['execution_root']);out=root/'output'
    need(p['schema']=='hepta.exact-Q147-fixed-support-KKT.v1','schema')
    need(sha(Path(__file__).read_bytes())==p['worker_sha256'],'worker SHA')
    sources={}
    for name,pin in p['input_pins'].items():
        raw=(root/name).read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'input '+name);sources[name]=raw
    save(out,'STARTED.json',{'pid':os.getpid(),'protocol_sha256':digest,'exact_linear_solves':0})
    import numpy as np
    spec=importlib.util.spec_from_file_location('frozen_inner',root/'inputs/robust_inner.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    with np.load(io.BytesIO(sources['inputs/PROTECTED_INPUTS.private.npz']),allow_pickle=False) as z:data={k:z[k].copy() for k in z.files}
    with np.load(io.BytesIO(sources['inputs/SOLVER_OUTPUT.npz']),allow_pickle=False) as z:oldq=z['Q'].copy();oldlam=z['multipliers'].copy()
    need(oldlam.shape==(3423,) and np.isfinite(oldlam).all() and np.all(oldlam>=0),'saved finite multipliers')
    active=np.flatnonzero(oldlam>0).astype(int).tolist()
    need(active==p['fixed_support']==[966,1732,1909,2658],'single predeclared support')
    inner=mod.FrozenInner(data)
    compiled=json.loads(gzip.decompress(sources['inputs/COMPILED_INNER.json.gz']))
    need(compiled['closure_arrays_sha256']==sha(sources['inputs/PROTECTED_INPUTS.private.npz']),'compiled closure identity')
    need([exact(x) for x in compiled['delta_rhs']]==inner.rhs,'all exact original rhs, never floating solver rhs')
    need(list(map(mod.fr,compiled['inward_F32_lower']))==inner.lower_exact and list(map(mod.fr,compiled['inward_F32_upper']))==inner.upper_exact,'original boxes')
    rows=[]
    for k in active:
        row=[F(0)]*147
        for j,v in inner.rows[k]:row[j]+=v
        rows.append(row)
    gram=[[sum((x*y for x,y in zip(a,b)),F(0)) for b in rows] for a in rows]
    rhs=[inner.rhs[k] for k in active]
    save(out,'RATIONAL_SOLVE_STARTED.json',{'exact_linear_solves':1,'dimension':4,'active_rows':active})
    lam=solve(gram,rhs)
    need(all(sum((gram[i][j]*lam[j] for j in range(4)),F(0))==rhs[i] for i in range(4)),'exact linear residual')
    delta=[sum((lam[i]*rows[i][j] for i in range(4)),F(0)) for j in range(147)]
    q=[b+d for b,d in zip(inner.b,delta)]
    residuals=inner.exact_residuals(q);primal=inner.check_exact(q)
    stationarity=all(q[j]-inner.b[j]==sum((lam[i]*rows[i][j] for i in range(4)),F(0)) for j in range(147))
    complementary=all(lam[i]*residuals[active[i]]==0 for i in range(4))
    dual=sum((x*y for x,y in zip(lam,rhs)),F(0))-sum((d*d for d in delta),F(0))/2
    objective=sum((d*d for d in delta),F(0))/2
    kkt=primal['feasible'] and all(x>=0 for x in lam) and stationarity and complementary and objective==dual
    solution=save(out,'EXACT_SOLUTION.private.json',{'active_rows':active,'Gram':gram,'rhs':rhs,'lambda':lam,'Q147':q,'provenance':'new rational reconstruction; original F64 endpoint unchanged'})
    stored=np.asarray([mod.nearest_f32_exact(x) for x in q],dtype='<f4')
    need(all(int(stored.view('<u4')[i])==0 for i,x in enumerate(q) if x==0),'exact rational zero stored as +0')
    raw=sources['inputs/CANDIDATE_FROZEN.safetensors'];n=struct.unpack('<Q',raw[:8])[0];h=json.loads(raw[8:8+n]);body=raw[8+n:]
    need(len(raw)==17592 and sha(raw)==p['expected_stored_candidate_sha256'],'prior complete candidate')
    def tensor(name,shape):
        e=h[name];lo,hi=e['data_offsets'];need(e['dtype']=='F32' and e['shape']==shape,'tensor shape')
        a=np.frombuffer(body[lo:hi],dtype='<f4');need(a.size==int(np.prod(shape)),'tensor extent');return a.reshape(shape)
    w2=tensor('network.w2',[4,48]);b2=tensor('network.b2',[4])
    prior=np.concatenate([np.r_[w2[k],b2[k]] for k in range(3)]).astype('<f4')
    same=stored.tobytes()==prior.tobytes()
    rebuilt=bytearray(raw);wo=8+n+h['network.w2']['data_offsets'][0];bo=8+n+h['network.b2']['data_offsets'][0]
    for k in range(3):
        rebuilt[wo+k*192:wo+(k+1)*192]=stored[k*49:k*49+48].tobytes()
        rebuilt[bo+k*4:bo+(k+1)*4]=stored[k*49+48:k*49+49].tobytes()
    same=same and sha(rebuilt)==p['expected_stored_candidate_sha256']
    storage=None
    if kkt and same:
        _,details=inner.stored_verification(q);allrows=details.pop('details')
        worst=min(allrows,key=lambda d:d['actual_Actor_margin_lower_bound']-d['required_semantic_margin'])
        storage={**details,'checked_rows':len(allrows),'failed_rows':[d['row'] for d in allrows if not d['pass']],'worst_margin_excess_row':worst}
    accepted=bool(kkt and same and storage['all_actual_margin_lower_bounds_pass'])
    result={'schema':p['schema'],'status':'COMPLETE_EXACT_KKT_SAME_STORED_ENDPOINT' if accepted else 'COMPLETE_RECONSTRUCTION_REJECTED',
      'protocol_sha256':digest,'exact_KKT_pass':kkt,'primal':primal,'dual':dual,'primal_minus_dual':objective-dual,
      'lambda_nonnegative':all(x>=0 for x in lam),'stationarity':stationarity,'complementary_slackness':complementary,
      'active_rows':active,'selected_rows_exactly_tight':all(residuals[k]==0 for k in active),
      'all_inequality_rows_checked':len(residuals),'box_checks':294,'F32_same_original_candidate':same,
      'reconstructed_full_safetensors_sha256':sha(rebuilt),'changed_F32_words':int(np.sum(stored.view('<u4')!=prior.view('<u4'))),
      'maximum_exact_change_from_original_F64':max(abs(x-mod.fr(y)) for x,y in zip(q,oldq)),
      'storage':storage,'solution':solution,'original_direct_planning_gate':False,'original_gate_modified':False,
      'counts':{'exact_4_by_4_linear_solves':1,'active_set_updates':0,'new_SLSQP':0,'new_backward':0,'new_Actor':0,'new_DP':0,'new_worlds':0,'new_entropy':0,'new_checkpoint_files':0,'old_SLSQP_endpoint_reads':1,'autograd_endpoint_reads':0},
      'scope':'Unique optimum of this frozen continuous inner set only if exact_KKT_pass. No F32-grid or NDU global-optimum claim. No new quality sample. Original direct gate remains false.',
      'wall_seconds':time.monotonic()-t,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      'python':sys.version,'numpy':np.__version__,'affinity':sorted(os.sched_getaffinity(0))}
    save(out,'RESULT.json',result)
    print(json.dumps({'status':result['status'],'KKT':kkt,'same_F32':same,'objective':float(objective),'seconds':result['wall_seconds']}),flush=True)
    return 0 if accepted else 2
if __name__=='__main__':
    try:sys.exit(run(sys.argv[1],sys.argv[2]))
    except Exception as e:
        p=json.loads(Path(sys.argv[1]).read_bytes())
        save(Path(p['execution_root'])/'output','FAILURE.json',{'error':type(e).__name__,'message':str(e),'automatic_retry':False})
        raise
