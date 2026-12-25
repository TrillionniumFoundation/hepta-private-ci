"""One predeclared convex proposal; exact stored-word proof controls audit eligibility."""
from pathlib import Path
from fractions import Fraction as F
import gzip,hashlib,io,json,os,resource,signal,sys,time,traceback

START=time.monotonic();CPU=time.process_time()
COUNTS={'Highs_solver_instances':0,'Highs_passModel_calls':0,'explicit_QP_run_calls':0,
 'completed_QP_returns':0,'finite_candidate_endpoints':0,'new_weight_checkpoints':0,
 'exact_inner_compilations':0,'new_LP_solver_calls':0,'new_Actor':0,'new_head_forward':0,
 'new_value_DP':0,'new_Boolean_DP':0,'new_backward':0,'new_native':0,'new_entropy':0,
 'new_worlds':0,'new_policy_selection':0,'new_active_set_or_multiplier_optimization':0}
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def clean(x):
    if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    return x
def canonical(x):return (json.dumps(clean(x),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(name,raw):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':name,'bytes':len(raw),'sha256':sha(raw)}
def save(name,value):
    raw=canonical(value)
    if name.endswith('.gz'):raw=gzip.compress(raw,compresslevel=9,mtime=0)
    return write(name,raw)
def save_arrays(name,**arrays):
    b=io.BytesIO();np.savez_compressed(b,**arrays);return write(name,b.getvalue())
def pinned(item):
    p=Path(item['path']);need(p.is_file() and not p.is_symlink(),'regular input/source')
    raw=p.read_bytes();need((len(raw),sha(raw))==(item['bytes'],item['sha256']),'input/source hash '+str(p));return raw
def expire(*_):raise TimeoutError('QP worker wall75')

need(len(sys.argv)==3,'frozen protocol and SHA')
raw=Path(sys.argv[1]).read_bytes();need(sha(raw)==sys.argv[2],'exact protocol')
P=json.loads(raw);OUT=Path(P['execution_root'])/'qp_output'
need(OUT.is_dir() and not any(OUT.iterdir()),'empty unique QP output')
signal.setitimer(signal.ITIMER_PROF,0)
resource.setrlimit(resource.RLIMIT_CPU,(60,60));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216));os.sched_setaffinity(0,{0})
signal.signal(signal.SIGALRM,expire);signal.alarm(75)
sys.path.insert(0,str(Path(__file__).parent))
import numpy as np
from f32_codec import decode_f32,encode_f32
from exact_problem import Frozen2272
from solver_environment import observe
from qp_interface import run_one

def run():
    need(P['schema']=='hepta.closed2272-convex-QP-and-conditional-outer.v1','new frozen problem version')
    for item in P['source_pins'].values():pinned(item)
    expected=json.loads(pinned(P['numeric_profile']))
    need(observe()==expected,'frozen local numerical solver profile')
    save('NUMERIC_PROFILE_BEFORE.json',expected)
    inputs={k:pinned(v) for k,v in P['inputs'].items()}
    with np.load(io.BytesIO(inputs['combined2272']),allow_pickle=False) as z:data={k:z[k].copy() for k in z.files}
    with np.load(io.BytesIO(inputs['preflight_row_identities']),allow_pickle=False) as z:ids={k:z[k].copy() for k in z.files}
    preflight=json.loads(inputs['preflight_result']);capture=json.loads(inputs['capture_result'])
    need(preflight['status']=='COMPLETE_SAVED_INPUT_SCHEMA_AND_ROW_COUNTS' and preflight['combined2272_sha256']==P['inputs']['combined2272']['sha256'],'complete saved-data schema qualification')
    need(preflight['row_identities']['sha256']==P['inputs']['preflight_row_identities']['sha256'],'all comparator identities')
    need(capture['status']=='COMPLETE_ORIGINAL_PROFILE31_CAPTURE_AND_VERSIONED2272_MERGE' and capture['all_five_original_BP4_output_fields_bit_equal'] and capture['exact_original_numeric_profile_pass'],'original31 capture qualified')
    bp4={k:np.asarray(v,np.float64) for k,v in decode_f32(inputs['BP4']).items()}
    R={k:np.asarray(v,np.float64) for k,v in decode_f32(inputs['R']).items()}
    eq=lambda a,b:a.shape==b.shape and a.dtype==b.dtype and np.array_equal(a.view(np.uint64),b.view(np.uint64))
    need(all(eq(bp4[k],R[k]) for k in ('w1','b1')),'common immutable body')
    need(eq(np.column_stack((bp4['w2'],bp4['b2'])),data['reference_head']),'actual original BP4 complete head')
    problem=Frozen2272(data,np.column_stack((R['w2'],R['b2'])),ids);COUNTS['exact_inner_compilations']+=1
    compiled=save('COMPILED_INNER_AND_OUTER.json.gz',problem.freeze_description())
    save('BEFORE_QP_FROZEN.json',{'compiled_exact_problem':compiled,'protocol_sha256':sha(raw),
        'counts':COUNTS.copy(),'no_QP_or_LP_run_yet':True,'all_inputs':P['inputs'],
        'all_source_pins':P['source_pins'],'target_policy_selection_before_new_solver':True})
    need(P['QP_options']=={'solver':'choose','presolve':'off','parallel':'off','threads':1,
        'time_limit':30.0,'random_seed':0,'output_flag':False,
        'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9},'fixed QP options')
    need(observe()==expected,'unchanged environment before unique QP')
    endpoint,duals,termination=run_one(problem,P['QP_options'],save,save_arrays,COUNTS)
    result={'schema':'hepta.closed2272-one-QP-result.v1','status':'COMPLETE_QUALIFIED_QP_ATTEMPT',
        'protocol_sha256':sha(raw),'stored_gate':False,'audit_eligible':False,'original_Actor_gate':'PENDING',
        'infeasibility_proved':False,'candidate':None,'solver_termination':termination,
        'frozen_system':compiled,'automatic_scientific_retry':False,'selected_checkpoint_sha256':P['inputs']['BP4']['sha256'],
        'live_model_mutated':False,'continuous_or_discrete_optimality_proved':False,
        'technical_failure':False,'same_exposed_design_not_generalization':True}
    if endpoint is not None:
        COUNTS['finite_candidate_endpoints']+=1
        stored,proof=problem.stored_proof(endpoint)
        proof_pin=save('STORED_WORD_PROOF.json.gz',proof)
        network={k:v.copy() for k,v in bp4.items()}
        network['w2'][:3]=stored.reshape(3,49)[:,:48];network['b2'][:3]=stored.reshape(3,49)[:,48]
        candidate,mapping=encode_f32({'network':network})
        decoded={k:np.asarray(v,np.float64) for k,v in decode_f32(candidate).items()}
        need(all(eq(decoded[k],bp4[k]) for k in ('w1','b1')) and eq(decoded['w2'][3],bp4['w2'][3]) and eq(decoded['b2'][3],bp4['b2'][3]),'all body/B words immutable')
        need(eq(np.column_stack((decoded['w2'][:3],decoded['b2'][:3])).ravel(),stored),'exact F32 words retained by complete codec')
        candidate_pin=write('CANDIDATE_FROZEN.safetensors',candidate);COUNTS['new_weight_checkpoints']+=1
        freeze=save('CANDIDATE_FREEZE.json',{'protocol_sha256':sha(raw),'candidate':candidate_pin,
            'BP4_source_sha256':P['inputs']['BP4']['sha256'],'complete_four_tensors':True,
            'mapping':mapping,'compiled_problem':compiled,'stored_proof':proof_pin,'candidate_count':1,
            'no_intermediate_or_best_iterate_selection':True,'body_and_B_words_unchanged':True,
            'new_Actor_verification_required_before_any_behavior_claim':True})
        dual=problem.clipped_row_dual_proof(duals,proof['continuous_inner'],proof['stored_point_in_continuous_inner'])
        dual_pin=save('CLIPPED_QP_DUAL_AND_OUTER_PROOF.json',dual)
        impossible=dual['necessary_outer_reuse']['fixed_labels_F32_within_original_radius_infeasible_proved']
        need(not (proof['stored_executable_geometry_gate'] and impossible),'no stored witness versus exact necessary separation contradiction')
        result.update({'candidate':candidate_pin,'candidate_freeze':freeze,'stored_proof':proof_pin,
            'stored_gate':proof['stored_executable_geometry_gate'],'audit_eligible':proof['stored_executable_geometry_gate'],
            'continuous_inner_feasible':proof['continuous_inner']['feasible'],
            'stored_point_in_continuous_inner':proof['stored_point_in_continuous_inner']['feasible'],
            'clipped_QP_dual_and_outer_proof':dual_pin,'infeasibility_proved':impossible,
            'stored_gate_is_independent_of_numerical_status_and_continuous_inner_gate':True})
    need(observe()==expected,'unchanged local profile after QP/proofs')
    for item in P['inputs'].values():pinned(item)
    save('NUMERIC_PROFILE_AFTER.json',observe())
    result.update({'counts':COUNTS.copy(),'CPU_seconds':time.process_time()-CPU,
        'wall_seconds':time.monotonic()-START,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'conditional_outer_LP_eligible':not result['stored_gate'] and not result['infeasibility_proved'],
        'scope':'Fixed exposed2272 labels/H/B and original full196 R4. Original Actor2272 audit remains pending, including exact fixed terminal words. No new-world or production adoption.'})
    return result

exit_code=0
try:answer=run()
except BaseException as e:
    exit_code=1;answer={'schema':'hepta.closed2272-one-QP-result.v1','status':'FAILED_CLOSED',
        'error':repr(e),'traceback':traceback.format_exc(),'protocol_sha256':sha(raw),'counts':COUNTS.copy(),
        'technical_failure':True,'stored_gate':False,'audit_eligible':False,'infeasibility_proved':False,
        'conditional_outer_LP_eligible':False,'automatic_scientific_retry':False,
        'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START}
signal.alarm(0);save('RESULT.json',answer)
files=[]
for path in sorted(OUT.rglob('*')):
    if path.is_file():
        value=path.read_bytes();files.append({'path':str(path.relative_to(OUT)),'bytes':len(value),'sha256':sha(value)})
save('OUTPUT_MANIFEST.json',{'protocol_sha256':sha(raw),'files':files})
print(json.dumps(clean(answer),sort_keys=True),flush=True)
raise SystemExit(exit_code)
