"""One saved-matrix structural/spectral diagnosis; no solver, Actor or value DP."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,os,resource,signal,sys,time,traceback
START=time.monotonic();CPU=time.process_time()
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def clean(x):
    if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [clean(v) for v in x]
    return x
def canonical(x):return (json.dumps(clean(x),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def save(name,x):
    raw=canonical(x)
    if name.endswith('.gz'):raw=gzip.compress(raw,mtime=0)
    with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}
def read(pin):
    p=Path(pin['path']);need(p.is_file() and not p.is_symlink(),'regular saved input')
    raw=p.read_bytes();need((len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'exact saved bytes');return raw
def frac(x):return F(int(x['numerator']),int(x['denominator']))
def expire(*_):raise TimeoutError('saved matrix analysis wall20')
need(len(sys.argv)==3,'frozen protocol and hash')
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'protocol identity');P=json.loads(raw)
OUT=Path(P['output_root']);need(not OUT.exists(),'unique read-only analysis identity');OUT.mkdir()
resource.setrlimit(resource.RLIMIT_CPU,(15,15));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608));os.sched_setaffinity(0,{0})
signal.signal(signal.SIGALRM,expire);signal.alarm(20)
import numpy as np
COUNTS={'new_QP_LP_calls':0,'new_Actor':0,'new_head_forward':0,'new_value_DP':0,'new_Boolean_DP':0,
        'new_backward':0,'new_native':0,'new_checkpoint':0,'new_policy_selection':0,
        'new_worlds':0,'new_entropy':0,'matrix_row_scans':0,'numeric_SVD_calls':0,'exact_opposite_group_tests':0}

def run():
    read(P['worker']);inputs={k:read(v) for k,v in P['inputs'].items()}
    result=json.loads(inputs['QP_result']);termination=json.loads(inputs['QP_termination']);passed=json.loads(inputs['model_readback'])
    need(result['status']=='FAILED_CLOSED' and result['technical_failure'] and result['counts']['explicit_QP_run_calls']==1,'same prior technical failure')
    need(termination['model_status']['integer']==4 and termination['return_status']['integer']==-1,'same SolveError')
    need(passed['every_nonzero_and_bound_exact'] and passed['identity_Hessian_exact'] and passed['model']['sha256']==P['inputs']['model']['sha256'],'original complete passed model identity')
    with np.load(io.BytesIO(inputs['model']),allow_pickle=False) as z:arrays={k:z[k].copy() for k in z.files}
    need(tuple(arrays['shape'])==(5714,147),'same147 variable linear system')
    starts=arrays['indptr'];indices=arrays['indices'];values=arrays['values'];rhs=arrays['row_lower']
    need(starts.shape==(5715,) and starts.dtype==indices.dtype==np.int32 and values.dtype==rhs.dtype==np.float64,'exact CSR and RHS types')
    need(starts[0]==0 and starts[-1]==len(indices)==len(values) and np.isfinite(values).all() and np.all(values!=0),'canonical nonzero input')
    compiled=json.loads(gzip.decompress(inputs['compiled']));inner=[frac(x) for x in compiled['absolute_inner_rhs']]
    outer=[frac(x['rhs_for_A_times_Q_minus_R']) for x in compiled['necessary_outer_rows']]
    need(len(inner)==len(outer)==5714 and len(compiled['fixed_terminal_rows'])==1814,'complete original mathematical rows')
    A=np.zeros((5714,147),np.float64);oriented={};exact_groups={}
    for k in range(5714):
        lo,hi=int(starts[k]),int(starts[k+1]);col=indices[lo:hi];v=values[lo:hi]
        need(len(v) in (49,98) and len(set(col.tolist()))==len(col) and np.all(col[:-1]<col[1:]),'canonical original sparse comparator')
        A[k,col]=v;COUNTS['matrix_row_scans']+=1
        key=col.tobytes()+v.tobytes();exact_groups.setdefault(key,[]).append(k)
        sign=1 if v[0]>0 else -1;canonical_values=v if sign==1 else -v
        canonical_key=col.tobytes()+canonical_values.tobytes()
        oriented.setdefault(canonical_key,{1:[],-1:[]})[sign].append(k)
        need(F.from_float(float(rhs[k]))>=inner[k],'original inner RHS rounded upward')
    strongest=lambda rows,values:max(rows,key=lambda k:(values[k],-k))
    dedup=[];redundant=0
    for key,rows in sorted(exact_groups.items(),key=lambda kv:kv[1][0]):
        chosen=strongest(rows,inner);redundant+=len(rows)-1
        need(float(rhs[chosen])==max(float(rhs[k]) for k in rows),'same exact strongest row also strongest outward numerical bound')
        dedup.append({'first_row':rows[0],'rows':rows,'strongest_exact_inner_row':chosen,
                      'coefficient_bytes_sha256':sha(key),'duplicate_count':len(rows)-1})
    opposite=[]
    for key,group in sorted(oriented.items(),key=lambda kv:min(kv[1][1]+kv[1][-1])):
        if not group[1] or not group[-1]:continue
        COUNTS['exact_opposite_group_tests']+=1
        ip=strongest(group[1],inner);im=strongest(group[-1],inner)
        op=strongest(group[1],outer);om=strongest(group[-1],outer)
        si=inner[ip]+inner[im];so=outer[op]+outer[om]
        opposite.append({'coefficient_bytes_sha256':sha(key),'positive_rows':group[1],'negative_rows':group[-1],
            'strongest_inner_rows':[ip,im],'inner_zero_normal_rhs':si,'inner_linear_domain_infeasible_by_pair':si>0,
            'strongest_necessary_outer_rows':[op,om],'outer_zero_normal_rhs':so,
            'fixed2272_F32_with_R4_infeasible_by_necessary_pair':so>0})
    structural=save('EXACT_ROW_STRUCTURE.json.gz',{'identical_A_groups':dedup,'opposite_A_groups':opposite,
        'duplicate_pruning_would_preserve_every_exact_inner_inequality':True,
        'no_rows_have_been_removed_from_any_solver_run':True,'no_new_parameter_or_policy_selection':True})
    COUNTS['numeric_SVD_calls']+=1;svd_start=time.monotonic()
    singular=np.linalg.svd(A,compute_uv=False,full_matrices=False)
    svd_wall=time.monotonic()-svd_start
    need(singular.shape==(147,) and np.isfinite(singular).all() and np.all(singular>=0),'bounded numerical singular values')
    tolerance=float(max(A.shape)*np.finfo(np.float64).eps*singular[0])
    spectrum=save('NUMERICAL_SPECTRUM.json',{'shape':[5714,147],'singular_values':singular.tolist(),
        'spectral_condition_number':None if singular[-1]==0 else float(singular[0]/singular[-1]),
        'conventional_numeric_rank_tolerance':tolerance,'rank_at_stated_tolerance':int(np.sum(singular>tolerance)),
        'exact_rank_or_feasibility_claim':False,'diagnostic_SVD_wall_seconds':svd_wall,
        'only_original_A_used_no_row_scaling_or_target_change':True})
    return {'schema':'hepta.closed2272-saved-matrix-diagnosis.v1','status':'COMPLETE_STRUCTURAL_AND_SPECTRAL_DIAGNOSIS',
        'protocol_sha256':sha(raw),'original_rows':5714,'matrix_nonzeros':len(values),
        'distinct_exact_A_rows':len(exact_groups),'redundant_identical_A_rows':redundant,
        'duplicate_A_groups':sum(len(rows)>1 for rows in exact_groups.values()),
        'opposite_A_groups':len(opposite),'inner_pair_contradictions':sum(x['inner_linear_domain_infeasible_by_pair'] for x in opposite),
        'necessary_outer_pair_contradictions':sum(x['fixed2272_F32_with_R4_infeasible_by_necessary_pair'] for x in opposite),
        'numeric_rank_at_stated_tolerance':int(np.sum(singular>tolerance)),
        'singular_max':float(singular[0]),'singular_min':float(singular[-1]),
        'spectral_condition_number':None if singular[-1]==0 else float(singular[0]/singular[-1]),
        'structure':structural,'spectrum':spectrum,'counts':COUNTS.copy(),
        'precise_HiGHS_SolveError_cause_not_proved':True,'original_QP_error_and_no_auto_LP_unchanged':True,
        'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
        'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

code=0
try:answer=run()
except BaseException as e:
    code=1;answer={'status':'FAILED_CLOSED','error':repr(e),'traceback':traceback.format_exc(),'counts':COUNTS.copy(),'automatic_retry':False}
signal.alarm(0);save('RESULT.json',answer)
pins=[]
for p in sorted(OUT.iterdir()):
    b=p.read_bytes();pins.append({'path':p.name,'bytes':len(b),'sha256':sha(b)})
save('OUTPUT_MANIFEST.json',{'protocol_sha256':sha(raw),'files':pins})
print(json.dumps(clean(answer),sort_keys=True),flush=True)
raise SystemExit(code)
