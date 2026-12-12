"""A finite necessary-OUTER proof search; not a model/candidate generator.

Parent = all singleton-N comparisons. If needed, cover every N action at one
deterministically selected state. Each node has one fixed zero-start dual ladder.
"""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types
import zipfile

def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def packed(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def pin(path):
    b=Path(path).read_bytes();return {'path':str(path),'bytes':len(b),'sha256':sha(b)}
def read(spec):
    b=Path(spec['path']).read_bytes();need(len(b)==spec['bytes'] and sha(b)==spec['sha256'],'complete pin '+spec['path']);return b
def save(path,x,binary=False):
    b=x if binary else json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
    with Path(path).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(b),'sha256':sha(b)}
def module(name,spec):
    m=types.ModuleType(name);m.__file__=spec['path'];sys.modules[name]=m;exec(compile(read(spec),m.__file__,'exec'),m.__dict__);return m

def row_with_fraction(r):
    return {k:r[k] for k in ('world_index','world','state','preferred','competitor','h_row_sha256')}|{'rhs':r['rhs_exact']}

def admit(p,base,work,budget):
    q=json.loads(read(p['projection_protocol']));prior=json.loads(read(p['projection_result']))
    need(q['source']==p['projection_source'] and prior['source']==q['source'] and
         prior['protocol_sha256']==p['projection_protocol']['sha256'] and
         prior['status']=='COMPLETE_FIXED_PROJECTION_INCONCLUSIVE_NOT_FEASIBILITY',
         'exact completed fixed projection lineage; never overwrite it')
    geometry=module('cover_fixed_geometry',q['geometry_source']);helper=module('cover_model_helpers',q['model_helpers'])
    reader=module('cover_stored_word_reader',q['qualified_reader'])
    read(q['source49']);read(q['theory'])
    with zipfile.ZipFile(io.BytesIO(read(q['model_archive']))) as z:raw=z.read('ORIGINAL_KEEP.MODEL.json')
    need(sha(raw)==base.ANCHOR==q['model_sha256'],'original anchor')
    anchor=json.loads(raw);current=json.loads(read(q['current_model']))
    need(anchor['fit']==11 and q['current_model']['sha256']==base.CURRENT and
         helper.protected(anchor)==helper.protected(current) and
         [helper.word(x) for x in helper.head(anchor)[147:]]==[helper.word(x) for x in helper.head(current)[147:]],
         'same actual protected model and B49')
    q0=[base.exact(x) for x in helper.head(anchor)[:147]];radius=sum((x*x for x in q0),F())/4
    need(0<radius<1,'same original source49 sphere domain')
    worlds=geometry.load_worlds(q,q0,work,budget)
    nworlds,counts=base.admit_current_and_floor(q,worlds,reader,helper,geometry,work,budget)
    saved_n=json.loads(gzip.decompress(read(prior['N_sets'])))
    need(saved_n=={'floor':'U on originalM134; original V0cc outside','worlds':nworlds,'counts':counts},'all frozen necessary sets/floors unchanged')
    allrows,selected,row_receipt=base.bind_and_select_rows(q,worlds,q0,geometry,work,budget)
    need(row_receipt==json.loads(gzip.decompress(read(prior['rows']))) and len(selected)==2729,
         'same full2729 necessary OUTER, includes M190; no new sufficient witness')
    with zipfile.ZipFile(io.BytesIO(read(q['old_lambda_proposal']))) as z:
        need(z.namelist()==['lambda_vector.npy','dual_direction.npy'],'original old lambda container')
        lraw=base.npy_f64_vector(z.read('lambda_vector.npy'),6161)
    lambdas=struct.unpack('<6161d',lraw);need(all(math.isfinite(x) and x>=0 for x in lambdas),'nonnegative finite original lambda')
    oldcert=json.loads(read(q['old_allstate_certificate']))
    need(oldcert['nonzero_lambdas']==[{'row':i,'lambda':packed(base.exact(x))} for i,x in enumerate(lambdas) if x!=0],
         'original lambda identity for frozen branch ranking')
    # Rank is fixed before and independent of every new numerical solver output.
    scores={(wi,s):F() for wi,w in enumerate(worlds) for s,ns in enumerate(w['N']) if len(ns)>1}
    for i,row in enumerate(allrows):
        key=row['world_index'],row['state']
        if key in scores and lambdas[i]>0 and row['rhs_exact']>0:
            scores[key]+=base.exact(lambdas[i])*row['rhs_exact']
    need(len(scores)==2131,'all known ambiguous states eligible; none discarded')
    chosen=min(scores,key=lambda key:(-scores[key],key[0],key[1]));wi,s=chosen;actions=list(worlds[wi]['N'][s])
    need(actions==sorted(set(actions)) and 2<=len(actions)<=3,'all two/three necessary alternatives covered')
    ranking={'rule':'max sum original_lambda_i*max(original_OUTER_rhs_i,0) over old rows of multi-N state; world/state ascending tie',
        'chosen_world_index':wi,'chosen_world':worlds[wi]['id'],'chosen_state':s,'chosen_N':actions,
        'chosen_score':packed(scores[chosen]),'all_eligible_state_scores':[{'world_index':a,'world':worlds[a]['id'],'state':b,'score':packed(v)} for (a,b),v in sorted(scores.items())],
        'chosen_before_new_dual_calls':True,'new_solver_output_used_for_choice':False,'multiple_N_states_unsearched_except_chosen':len(scores)-1}
    return q,geometry,worlds,q0,radius,[row_with_fraction(allrows[i]) for i in selected],ranking,row_receipt

def node(name,rows,condition,p,base,geometry,worlds,radius,np,out,work,budget):
    directory=out/name;directory.mkdir(exist_ok=False)
    vectors=[base.coefficients(worlds[r['world_index']],r['state'],r['preferred'],r['competitor'],geometry) for r in rows]
    A=np.asarray([[float(x) for x in row] for row in vectors],dtype=np.float64)
    b=np.asarray([float(r['rhs']) for r in rows],dtype=np.float64)
    need(A.shape==(len(rows),147) and np.isfinite(A).all() and np.isfinite(b).all() and
         all(base.exact(float(x))==f for ar,fr in zip(A,vectors) for x,f in zip(ar,fr)), 'finite exact coefficient proposal matrix')
    diagonal=np.einsum('ij,ij->i',A,A);need(np.isfinite(diagonal).all() and (diagonal>0).all(),'nonzero finite comparison rows')
    rpin=save(directory/'ROWS_PRIVATE.json.gz',gzip.compress(json.dumps({'condition':condition,'rows':[{**r,'rhs':packed(r['rhs'])} for r in rows],
        'matrix_shape':list(A.shape),'matrix_f64le_sha256':sha(A.astype('<f8').tobytes()),'necessary_OUTER_no_INNER_margin_or_guard':True},sort_keys=True,separators=(',',':')).encode(),mtime=0),True)
    lam=np.zeros(len(rows),dtype=np.float64);x=np.zeros(147,dtype=np.float64);checkpoints=[];max_drift=0.0
    work['new_dual_searches']+=1
    for sweep in range(1,257):
        budget.check()
        for i in range(len(rows)):
            if i%512==0:budget.check()
            before=float(lam[i]);unprojected=before+(float(b[i])-float(np.dot(A[i],x)))/float(diagonal[i])
            need(math.isfinite(unprojected),'finite numerical coordinate before nonnegative projection')
            after=max(0.0,unprojected)
            lam[i]=after
            if after!=before:x+=(after-before)*A[i];work['dual_nonzero_axpy']+=1
            work['dual_coordinate_visits']+=1
        rebuilt=A.T@lam;need(np.isfinite(rebuilt).all(),'finite canonical numerical direction')
        max_drift=max(max_drift,float(np.max(np.abs(rebuilt-x))));x=rebuilt;work['dual_canonical_AT_products']+=1
        if sweep not in p['sweeps']:continue
        lp=save(directory/f'LAMBDA_{sweep:03d}.f64le',lam.astype('<f8').tobytes(),True)
        # The helper recomputes beta and every g coefficient from original exact
        # RHS/H and actual stored finite lambdas; numeric b/diagonal/x are untrusted.
        cert=geometry.exact_dual(rows,lam,worlds,radius,work)
        cert.update(node=name,condition=condition,lambda_file=lp,scope='necessary actual-winner OUTER conditional on this finite coverage node; fixed original model/graph/ball only',
            no_larger_neural_ball_extrapolation=True)
        cp=save(directory/f'CERTIFICATE_{sweep:03d}_PRIVATE.json',cert)
        checkpoints.append({'sweep':sweep,'lambda':lp,'certificate':cp,'strict_original_ball_exclusion':cert['strict_original_ball_exclusion']})
        budget.check()
        if cert['strict_original_ball_exclusion']:break
    result={'node':name,'condition':condition,'row_count':len(rows),'rows':rpin,'zero_start':True,'sweeps_completed':sweep,
        'checkpoints':checkpoints,'strict_original_ball_exclusion':checkpoints[-1]['strict_original_ball_exclusion'],
        'maximum_numerical_direction_drift':max_drift,'status':'EXCLUDED_EXACTLY' if checkpoints[-1]['strict_original_ball_exclusion'] else 'INCONCLUSIVE_NOT_FEASIBLE'}
    save(directory/'RESULT.json',result)
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);args=ap.parse_args()
    raw=Path(args.protocol).read_bytes();need(sha(raw)==args.protocol_sha256,'whole frozen protocol');p=json.loads(raw)
    need(p['review_status']=='APPROVED_FIXED_METHOD' and pin(__file__)==p['source'],'approved exact source')
    need(p['budget']=={'cpu_seconds':30,'wall_seconds':45} and p['sweeps']==[1,4,16,64,256] and p['maximum_nodes']==4,'fixed finite search budget')
    out=Path(p['output']);out.mkdir(parents=True,exist_ok=False);base=module('fixed_necessary_projection_helpers',p['projection_source']);budget=base.Budget(p['budget'])
    work={k:0 for k in ['stored_oracle_state_equations_checked','stored_oracle_edge_terms_checked','current_stored_argmax_rows_checked',
        'current_stored_Bellman_states_checked','current_action_equations','current_edge_terms','necessary_action_equations','necessary_edge_terms',
        'necessary_action_sets_constructed','old_OUTER_rows_rebuilt','selected_singleton_N_OUTER_rows','new_dual_searches','dual_coordinate_visits',
        'dual_nonzero_axpy','dual_canonical_AT_products','exact_dual_certificates_checked','exact_certificate_coefficient_terms',
        'new_QP','new_models','new_hidden_forwards','new_Q_RN_forwards','new_policy_DP_solves','neural_backpropagations','neural_optimizer_steps','new_worlds']}
    results=[];save(out/'CLAIM.json',{'source':p['source'],'protocol_sha256':args.protocol_sha256,'one_fixed_finite_cover_study_no_retry':True})
    def timeout(signum,frame):raise TimeoutError('fixed finite necessary-cover cap')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.setitimer(signal.ITIMER_REAL,45);resource.setrlimit(resource.RLIMIT_CPU,(29,30))
    try:
        for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):need(os.environ.get(key)=='1','single-thread numerical proposal')
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        import numpy as np
        need(np.__version__=='2.3.5','fixed numerical proposal NumPy')
        read(p['theory']);q,geometry,worlds,q0,radius,parent,ranking,row_receipt=admit(p,base,work,budget)
        rp=save(out/'BRANCH_SELECTION_PRIVATE.json.gz',gzip.compress(json.dumps(ranking,sort_keys=True,separators=(',',':')).encode(),mtime=0),True)
        save(out/'PROFILE.json',{'numpy':np.__version__,'numpy_binary':pin(np._core._multiarray_umath.__file__),
            'original_radius_squared':packed(radius),'selected_state_rule_saved_before_new_dual':rp})
        first=node('PARENT_SINGLETON',parent,{'singleton_N_only':True},p,base,geometry,worlds,radius,np,out,work,budget);results.append(first)
        if first['strict_original_ball_exclusion']:
            complete_cover=True;child_actions=[]
        else:
            wi,s=ranking['chosen_world_index'],ranking['chosen_state'];w=worlds[wi];child_actions=ranking['chosen_N']
            for action in child_actions:
                rows=list(parent);am,ae=geometry.form(w,s,action,q0)
                for other in w['covers'][s]:
                    if other==action:continue
                    bm,be=geometry.form(w,s,other,q0)
                    rows.append({'world_index':wi,'world':w['id'],'state':s,'preferred':action,'competitor':other,
                        'rhs':bm-am-ae-be,'h_row_sha256':sha(w['hraw'][392*s:392*(s+1)])})
                condition={'world':w['id'],'state':s,'actual_winner':action,'complete_N_alternatives':child_actions,
                    'relaxed_OUTER_regions_may_overlap_but_cover_all_actual_winners':True}
                results.append(node(f'WINNER_{action}',rows,condition,p,base,geometry,worlds,radius,np,out,work,budget))
            complete_cover=all(r['strict_original_ball_exclusion'] for r in results[1:])
        need(len(results)<=4,'predeclared node bound');budget.check()
        result={'status':'COMPLETE_FINITE_COVER_ALL_FLOOR_ORIGINAL_BALL_EXCLUDED' if complete_cover else 'COMPLETE_FINITE_COVER_INCONCLUSIVE_NOT_FEASIBILITY',
            'source':p['source'],'protocol_sha256':args.protocol_sha256,'branch_selection':rp,'parent_rows':len(parent),
            'nodes':results,'global_original_ball_exclusion':complete_cover,'actual_child_actions_searched':child_actions,
            'no_unproved_N_action_silently_removed':True,'all_original16_adaptive_dev_only':True,'work':work,
            'cost_before_final_write':budget.spent(),'scope':'All actual fixed-B/H/Q147 source49 policies satisfying original M134 U / outside V0cc floor; conditional finite necessary OUTER coverage only.',
            'limits':['Every failed certificate is inconclusive, never a model feasibility claim.','No weights/candidate quality/fresh-world result produced.','Fixed original-ball error enclosure is not extrapolated to a larger neural ball.']}
        save(out/'RESULT.json',result);budget.check();print(json.dumps({'status':result['status'],'node_count':len(results),'node_exclusions':[r['strict_original_ball_exclusion'] for r in results],'work':work}),flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL,0);save(out/'FAILURE.json',{'type':type(error).__name__,'message':str(error),'completed_nodes':results,'work':work,'no_retry':True,'any_result_does_not_override_failure':True});raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);save(out/'COMPLETE_COST.json',budget.spent())

if __name__=='__main__':main()
