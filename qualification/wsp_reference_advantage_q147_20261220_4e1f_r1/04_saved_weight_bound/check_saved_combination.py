#!/usr/bin/env python3
"""One exact weighted-halfspace lower bound from already saved Dykstra weights."""
import argparse,datetime,gzip,hashlib,json,math,os,resource,signal,sys,time,traceback
from fractions import Fraction as F
from pathlib import Path

def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
    raw=Path(path).read_bytes();return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)
def write(path,obj):
    raw=(json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as f:f.write(raw)
    return {'bytes':len(raw),'sha256':sha(raw)}
def identity(path):
    raw=Path(path).read_bytes();return {'bytes':len(raw),'sha256':sha(raw)}
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def sign(x):return (x>0)-(x<0)
def sqrt_interval(q):
    q=F(q);need(q>=0,'Nonnegative square-root input');scale=1<<128
    k=math.isqrt((q.numerator<<256)//q.denominator);lo=F(k,scale);hi=lo if lo*lo==q else F(k+1,scale)
    need(lo*lo<=q<=hi*hi,'Exact dyadic square-root enclosure')
    return {'lower_exact':str(lo),'upper_exact':str(hi),'display':math.sqrt(float(q))}
def bind(public,roots,protocol,freeze_sha):
    need(identity(public/'SOURCE_FREEZE.json')['sha256']==freeze_sha,'Source freeze identity')
    for name,expected in read(public/'SOURCE_FREEZE.json')['files'].items():need(identity(public/name)==expected,'Frozen source changed: '+name)
    need(identity(public/'INPUT_MANIFEST.json')['sha256']==protocol['input_manifest_sha256'],'Input manifest identity')
    manifest=read(public/'INPUT_MANIFEST.json')
    for row in manifest['files']:
        path=(roots[row['root']]/row['path']).resolve();need(path.is_relative_to(roots[row['root']].resolve()),'Input containment')
        need(identity(path)=={k:row[k] for k in ('bytes','sha256')},'Input changed: '+row['root']+'/'+row['path'])
    return {'files':manifest['file_count'],'bytes':manifest['bytes'],'all_verified':True}
def expire(_signum,_frame):raise TimeoutError('Single exact bound wall budget 60 seconds')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--r3-root',type=Path,required=True);ap.add_argument('--screen-root',type=Path,required=True);ap.add_argument('--construct-root',type=Path,required=True);ap.add_argument('--protocol-sha',required=True);ap.add_argument('--source-freeze-sha',required=True);a=ap.parse_args()
    start=time.perf_counter();cpu=time.process_time();public=Path(__file__).resolve().parent;private=public.parent/'private';roots={'r3':a.r3_root,'screen':a.screen_root,'construct':a.construct_root}
    need(identity(public/'PROTOCOL.json')['sha256']==a.protocol_sha,'Protocol identity');protocol=read(public/'PROTOCOL.json')
    write(private/'RUN_STARTED.private.json',{'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':os.getpid(),'protocol_sha256':a.protocol_sha,'source_freeze_sha256':a.source_freeze_sha})
    cost={'saved_weight_combinations':0,'supported_halfspaces_evaluated':0,'exact_coefficient_products':0,'new_projection_calls':0,'optimizer_calls':0,'Actor_calls':0,'new_policy_value_passes':0,'new_parameter_candidates':0,'network_backward_calls':0,'training_steps':0}
    result={'schema':'hepta.q147-saved-dual-bound.result.v1','status':'STARTED','protocol_sha256':a.protocol_sha,'source_freeze_sha256':a.source_freeze_sha,'input_manifest_sha256':protocol['input_manifest_sha256'],'cost':cost,'new_target_or_weights_selected':False,'live_model_modified':False,'fresh_data_tested':False}
    signal.signal(signal.SIGALRM,expire);signal.setitimer(signal.ITIMER_REAL,60)
    try:
        result['initial_binding']=bind(public,roots,protocol,a.source_freeze_sha)
        for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
        need(0 in os.sched_getaffinity(0),'CPU0 available');os.sched_setaffinity(0,{0})
        import numpy as np
        need(np.__version__=='2.3.5' and tuple(sys.version_info[:3])==(3,12,16),'Frozen decode runtime versions')
        prior=read(a.construct_root/'public/RESULT.json');need(prior['status']=='SINGLE_TARGET_PROJECTION_BUDGET_REJECTED' and prior['cost']['new_parameter_candidates']==0,'Prior rejection preserved')
        last=a.construct_root/'private/LAST_PROJECTION_ITERATE.private.npz';last_id=identity(last);need(last_id==protocol['saved_iterate_identity']==prior['projection']['last_iterate'],'Saved complete iterate binding')
        with np.load(last,allow_pickle=False) as z:
            need(set(z.files)=={'x','halfspace_dual','ball_correction'},'Complete saved projection state')
            multipliers=z['halfspace_dual'].copy()
        need(multipliers.shape==(19959,) and multipliers.dtype==np.float64 and np.isfinite(multipliers).all() and np.all(multipliers>=0),'All original multipliers finite/nonnegative without clipping')
        with np.load(a.r3_root/'precheck_recompiled/PROBLEM_NUMERIC.npz',allow_pickle=False) as z:H=z['H'].copy();parent=z['parent'].copy();reference=z['reference'].copy()
        need(H.shape==(8202,49) and parent.shape==reference.shape==(196,) and np.isfinite(H).all() and np.isfinite(parent).all() and np.isfinite(reference).all(),'Fixed saved dimensions and finite words')
        exact=read(a.r3_root/'precheck_recompiled/EXACT_COEFFICIENTS.json.gz');selected=read(a.screen_root/'private/UNIQUE_SELECTED_TARGET.private.json');model=read(a.r3_root/'candidate/CANDIDATE_FROZEN_PRIVATE.json.gz')
        need(len(exact['rows'])==19943 and len(exact['centers'])==8202 and len(selected['selected']['extra_comparisons'])==16,'Frozen comparison extent')
        rows=exact['rows']+selected['selected']['extra_comparisons'];pf=list(map(lambda v:F(float(v)),parent));rf=list(map(lambda v:F(float(v)),reference))
        b0=list(map(lambda v:F(float(v)),model['network']['w2'][3]+[model['network']['b2'][3]]));need(len(b0)==49,'Frozen Belief49')
        db=[x-y for x,y in zip(b0,rf[147:])];bnorm2=sum(((x-y)**2 for x,y in zip(b0,pf[147:])),F(0));cap2=sum(((x-y)**2 for x,y in zip(rf,pf)),F(0));r_ref2=cap2-bnorm2;r_parent2=F(16)-bnorm2
        need(r_ref2>0 and r_ref2==F(selected['Q_radius_squared_exact']) and cap2==F(selected['total_head_cap_squared_exact']),'Exact same reference norm cap')
        u=[F(0)]*147;B=F(0);support=[];origin_counts={'original':0,'target':0,'protected_prefix':0};cache={};cost['saved_weight_combinations']=1
        for i,value in enumerate(multipliers):
            lam=F(float(value))
            if lam==0:continue
            row=rows[i];gi,w,other,beta=map(int,(row['group_index'],row['witness'],row['unsafe'],row['beta']));need(beta==(0,0,0,0,-1,1)[w]-(0,0,0,0,-1,1)[other],'Action beta matches original definition')
            if gi not in cache:
                h=list(map(lambda v:F(float(v)),H[gi]));d=dot(h,db);iv={k:F(v) for k,v in exact['centers'][gi]['interval'].items()};need(abs(d)<=1 and abs(iv['z0'])+1<700,'Original clip-free Belief trust')
                mid=iv['t_mid']+iv['g_mid']*d;error=iv['eps0']+iv['eps1']+d*d/10;qp=[dot(h,pf[j*49:(j+1)*49]) for j in range(3)];cache[gi]=(h,mid,error,qp)
            h,mid,error,qp=cache[gi];parent_difference=(qp[w-1] if w in (1,2,3) else F(0))-(qp[other-1] if other in (1,2,3) else F(0))
            bound=F(row['margin'])-(beta*mid-abs(beta)*error)-parent_difference
            if i>=19943:need(bound==F(row['rhs_centered_parent_exact']),'Frozen selected original RHS match')
            origin='original' if i<19943 else row['origin'];need(origin in origin_counts,'Frozen row origin');origin_counts[origin]+=1
            for action,sgn in ((w,1),(other,-1)):
                if action in (1,2,3):
                    offset=(action-1)*49
                    for j,hj in enumerate(h):u[offset+j]+=lam*sgn*hj;cost['exact_coefficient_products']+=1
            B+=lam*bound;support.append({'row_index':i,'origin':origin,'multiplier_exact':str(lam),'original_rhs_exact':str(bound)});cost['supported_halfspaces_evaluated']+=1
        u2=dot(u,u);need(u2>=0,'Squared exact vector norm')
        ref_margin=B*B-r_ref2*u2;parent_margin=B*B-r_parent2*u2
        sep_ref=bool(B>0 and ref_margin>0);sep_parent=bool(B>0 and parent_margin>0)
        lower2=B*B/u2 if B>0 and u2>0 else F(0)
        proof={'multipliers_rule':'every positive stored halfspace_dual word, no clipping/rescaling/reweighting; zero terms dropped only algebraically','supported_rows':support,'weighted_vector_exact':list(map(str,u)),'weighted_rhs_exact':str(B),'weighted_vector_norm_squared_exact':str(u2),'norm_lower_bound_squared_exact':str(lower2) if u2>0 or B<=0 else None,'contradiction_with_all_halfspaces_without_radius':bool(u2==0 and B>0),'reference_Q_radius_squared_exact':str(r_ref2),'original_parent_radius_Q_squared_exact':str(r_parent2),'reference_separation_margin_exact':str(ref_margin),'original_radius_separation_margin_exact':str(parent_margin),'separates_reference_cap':sep_ref,'separates_original_parent_radius':sep_parent}
        proof_id=write(private/'EXACT_WEIGHTED_COMBINATION.private.json',proof)
        result.update({'status':'SAVED_COMBINATION_SEPARATES_REFERENCE_CAP' if sep_ref else 'CURRENT_SAVED_WEIGHTS_DO_NOT_SEPARATE_REFERENCE_CAP',
                       'separates_reference_norm_cap_exact':sep_ref,'separates_original_parent_radius_exact':sep_parent,
                       'contradiction_without_any_radius_exact':bool(u2==0 and B>0),'positive_multiplier_rows':len(support),'positive_multiplier_origins':origin_counts,
                       'weighted_rhs_sign_exact':sign(B),'weighted_vector_norm_squared_sign_exact':sign(u2),
                       'reference_separation_margin_sign_exact':sign(ref_margin),'original_radius_separation_margin_sign_exact':sign(parent_margin),
                       'norm_lower_bound':sqrt_interval(lower2) if not (u2==0 and B>0) else None,
                       'reference_Q_radius':sqrt_interval(r_ref2),'original_parent_radius_Q_radius':sqrt_interval(r_parent2),
                       'lower_squared_over_reference_Q_radius_squared_display':float(lower2/r_ref2) if u2>0 else None,
                       'private_exact_proof_identity':proof_id,'all_original_multipliers_nonnegative_without_clipping':True,
                       'original_untightened_RHS_used':True,'numerical_guard_and_ball_shrink_not_used_in_proof':True,
                       'positive_path_rows_in_combination':origin_counts['protected_prefix']>0,
                       'fixed_R3_Belief_not_original_reference':True,'head_and_radius_center':'original parent',
                       'full_selected_inner_design_infeasible_proved':sep_ref,
                       'whole_original_weight_space_objective_infeasible_proved':False,
                       'no_separation_does_not_prove_feasibility':True})
        result['final_binding']=bind(public,roots,protocol,a.source_freeze_sha);result['input_source_unchanged']=True
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL,0);result['status']='EXACT_BOUND_EVENT_ERROR';result['error']={'type':type(error).__name__,'message':str(error)}
        write(private/'FAILURE.private.json',{'traceback':traceback.format_exc(),'error':result['error'],'cost':cost})
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);result['runtime']={'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,'max_rss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'exact_combinations':cost['saved_weight_combinations'],'arithmetic':'all weighted sums and separation comparisons exact Fraction; NumPy only decodes stored binary64 arrays; 128-bit dyadic square-root enclosures','cpu_affinity':sorted(os.sched_getaffinity(0))}
        result['scope']='one post-failure bound using the saved nonnegative weights of the same fixed target; fixed R3 Belief, frozen witness comparisons and target/protected path requirements. Reference cap is additional to the original head radius4; no claim about alternative paths, different safe witnesses, Belief edits, or fresh/live quality.'
        write(public/'RESULT.json',result);print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result['status']!='EXACT_BOUND_EVENT_ERROR' else 2
if __name__=='__main__':raise SystemExit(main())
