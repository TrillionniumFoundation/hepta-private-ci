"""Necessary all-state-floor OUTER; one fixed projection of an existing lambda.

No optimizer, model forward, RN replay, policy-DP solve, candidate or new world.
All policy/oracle values are stored and their local equations are checked.
"""
import argparse
import ast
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

ANCHOR='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
CURRENT='0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e'

def need(ok,why):
    if not ok:raise ValueError(why)

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def packed(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def exact(x):
    need(type(x) in (float,int) and math.isfinite(x),'finite scalar')
    return F.from_float(float(x))

def unpacked(x):
    need(type(x) is dict and set(x)=={'numerator_hex','denominator_hex'} and
         all(type(v) is str for v in x.values()),'canonical exact fraction object')
    v=F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))
    need(packed(v)==x,'reduced canonical fraction')
    return v

def pin(path):
    b=Path(path).read_bytes();return {'path':str(path),'bytes':len(b),'sha256':sha(b)}

def read(spec):
    b=Path(spec['path']).read_bytes()
    need(len(b)==spec['bytes'] and sha(b)==spec['sha256'],'complete byte identity: '+spec['path'])
    return b

def save(path,value,binary=False):
    raw=value if binary else canonical(value)+b'\n'
    with Path(path).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}

def module(name,spec):
    m=types.ModuleType(name);m.__file__=spec['path'];sys.modules[name]=m
    exec(compile(read(spec),m.__file__,'exec'),m.__dict__)
    return m

class Budget:
    def __init__(self,limits):self.limits=limits;self.wall=time.monotonic();self.cpu=time.process_time()
    def spent(self):return {'CPU_seconds':time.process_time()-self.cpu,'wall_seconds':time.monotonic()-self.wall,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    def check(self):
        s=self.spent();need(s['CPU_seconds']<self.limits['cpu_seconds'] and s['wall_seconds']<self.limits['wall_seconds'],'fixed budget exhausted; no retry')

def action_value(w,s,a,values,work,kind):
    work[kind+'_action_equations']+=1
    if a in (0,4,5):return exact(w['g']['terminal'][s][a])
    need(a in (1,2,3),'fixed action alphabet')
    edges=w['edges'][s][a-1];work[kind+'_edge_terms']+=len(edges)
    return sum((pr*(values[c]-fee) for pr,c,fee in edges),F())

def admit_current_and_floor(p,worlds,reader,helper,geometry,work,budget):
    peer=json.loads(read(p['current_peer']));peer_plan=json.loads(read(p['current_peer_protocol']))
    need(peer['status']=='PASS' and peer['protocol_sha256']==p['current_peer_protocol']['sha256'] and
         peer['source_sha256']==peer_plan['source_sha256']==p['current_peer_source']['sha256'] and
         peer['original_candidate_sha256']==CURRENT and peer['protected_typed_tree_and_B49_unchanged'] is True,
         'independent current stored-certificate identity')
    read(p['current_peer_source']);read(p['current_owner_result'])
    for key in ('current_model','current_values','qualified_reader','export','model_archive','current_owner_result'):
        need(p[key] in peer_plan['inputs'],'current peer binds '+key)
    current=json.loads(read(p['current_values']))['worlds']
    closure=json.loads(gzip.decompress(read(p['root_rows'])))
    need(len(current)==len(closure['forced_state_sets'])==16,'complete original world partition')
    private_worlds=[];hist={};total_M=0;singleton=0;outside_M_singleton=0
    for wi,(w,v) in enumerate(zip(worlds,current)):
        n=w['n'];need(v['id']==w['id'] and v['fixed_b_covers']==w['covers'],'same current fixed-B graph partition')
        need(len(v['candidate_actions'])==len(v['candidate_q_words'])==len(v['candidate_values'])==n,'whole stored current policy')
        C=[unpacked(x) for x in v['candidate_values']]
        for s in range(n):
            if s%128==0:budget.check()
            q=[reader.word_from_hex(x) for x in v['candidate_q_words'][s]];need(len(q)==3,'three current Q words')
            scores=[helper.word(x) for x in w['scores'][s]];scores[1:4]=q
            mask=sum(int(x)<<a for a,x in enumerate(w['g']['masks'][s]))
            a=v['candidate_actions'][s]
            need(type(a) is int and a in w['covers'][s] and reader.first_index_argmax(scores,mask)==a,'stored current actual first-index winner')
            work['current_stored_argmax_rows_checked']+=1
            need(action_value(w,s,a,C,work,'current')==C[s],'stored current exact Bellman identity, no solve')
            need(C[s]<=w['u'][s],'stored current bounded by fixed-B oracle')
            work['current_stored_Bellman_states_checked']+=1
        M,ties,reached=geometry.root_closure(w)
        expected={'world':w['id'],'forced_states':M,'tie_boundary':ties,'closure_states':reached}
        need(expected==closure['forced_state_sets'][wi] and not ties and M==reached and w['g']['initial'] in M,
             'original unique-optimal positive-edge M closure, including root')
        mset=set(M);L=[w['u'][s] if s in mset else C[s] for s in range(n)]
        necessary=[];all_actions=[]
        for s in range(n):
            if s%128==0:budget.check()
            av={a:action_value(w,s,a,w['u'],work,'necessary') for a in w['covers'][s]}
            need(max(av.values())==w['u'][s],'same exact oracle maximum while constructing N')
            ns=[a for a in w['covers'][s] if av[a]>=L[s]]
            need(ns and L[s]<=w['u'][s],'N is nonempty; never replace N with a sufficient safe set')
            if s in mset:need(ns==w['best'][s] and len(ns)==1,'M singleton N retains its unique oracle action')
            if len(ns)==1:
                need(ns==w['best'][s] and len(w['best'][s])==1,'singleton N is a unique U optimum')
                singleton+=1;outside_M_singleton+=s not in mset
            hist[str(len(ns))]=hist.get(str(len(ns)),0)+1
            necessary.append(ns);all_actions.append({str(a):packed(x) for a,x in av.items()})
            work['necessary_action_sets_constructed']+=1
        total_M+=len(M);w['M']=mset;w['N']=necessary;w['floor']=L
        private_worlds.append({'world':w['id'],'M':M,'floor':[packed(x) for x in L],
            'necessary_actions':necessary,'T_a_U':all_actions,'counts':{'states':n,'M':len(M),'singleton_N':sum(len(x)==1 for x in necessary)},
            'multiple_N_is_disjunction_not_a_chosen_witness':True})
    need(total_M==134 and singleton>=134,'same mandatory region')
    return private_worlds,{'states':8688,'M':total_M,'N_cardinality_histogram':hist,
        'singleton_N_states':singleton,'outside_M_singleton_N_states':outside_M_singleton,
        'multiple_N_states':8688-singleton,'multi_N_branches_searched':0}

def coefficients(w,s,a,b,geometry):
    h=geometry.h_exact(w,s);v=[F()]*147
    if a in (1,2,3):v[(a-1)*49:a*49]=h
    if b in (1,2,3):v[(b-1)*49:b*49]=[-x for x in h]
    return tuple(v)

def bind_and_select_rows(p,worlds,q0,geometry,work,budget):
    old=json.loads(gzip.decompress(read(p['old_allstate_rows'])))
    root=json.loads(gzip.decompress(read(p['root_rows'])))
    need(old['scope']=='ALL_STATE_UNIQUE' and old['no_inner_margin_or_solver_guard'] is True and
         old['matrix_shape']==[6161,147] and len(old['rows'])==6161,'whole original necessary OUTER, not INNER')
    need(root['scope']=='ROOT_NECESSARY' and root['matrix_shape']==[190,147] and
         len(root['rows'])==190 and root['no_inner_margin_or_solver_guard'] is True,'original M190 necessary OUTER')
    old_forced=[];rows=[];selected=[];mandatory=[];root_rebuilt=[]
    old_matrix=hashlib.sha256();selected_matrix=hashlib.sha256();root_matrix=hashlib.sha256()
    for wi,w in enumerate(worlds):
        forced=[s for s in range(w['n']) if len(w['best'][s])==1]
        old_forced.append({'world':w['id'],'forced_states':forced,'tie_boundary':[],'closure_states':[]})
        for s in forced:
            if s%128==0:budget.check()
            a=w['best'][s][0];am,ae=geometry.form(w,s,a,q0)
            for b in w['covers'][s]:
                if b==a:continue
                bm,be=geometry.form(w,s,b,q0)
                # Negative error terms are necessary OUTER. No positive margin/guard.
                rhs=bm-am-ae-be;row={'world_index':wi,'world':w['id'],'state':s,
                    'preferred':a,'competitor':b,'rhs':packed(rhs),
                    'h_row_sha256':sha(w['hraw'][392*s:392*(s+1)])}
                i=len(rows);need(i<6161 and row==old['rows'][i],'full exact old row equality and original row order')
                vector=coefficients(w,s,a,b,geometry)
                # Old np.zeros +/- H has +0 for zero coordinates; Fraction-to-float
                # also canonicalizes exact zero. Nonzero coordinates are exact F64.
                fv=[float(x) for x in vector];need(all(exact(x)==y for x,y in zip(fv,vector)),'exact coefficient casts')
                raw=struct.pack('<147d',*fv);old_matrix.update(raw)
                rows.append({**row,'rhs_exact':rhs})
                if len(w['N'][s])==1:
                    need(w['N'][s][0]==a,'selected singleton true winner')
                    selected.append(i);selected_matrix.update(raw)
                if s in w['M']:
                    mandatory.append(i);root_rebuilt.append(row);root_matrix.update(raw)
                work['old_OUTER_rows_rebuilt']+=1
    need(len(rows)==6161 and old_forced==old['forced_state_sets'],'all old unique-optimum states/rows')
    need(old_matrix.hexdigest()==old['matrix_f64le_sha256'],'all old exact coefficients match stored matrix bytes')
    need(root_rebuilt==root['rows'] and len(mandatory)==190 and root_matrix.hexdigest()==root['matrix_f64le_sha256'],
         'complete old M190 coefficient/RHS subsystem')
    need(set(mandatory)<=set(selected),'every original M comparison is selected')
    work['selected_singleton_N_OUTER_rows']=len(selected)
    return rows,selected,{'scope':'singleton-N necessary OUTER subset; not sufficient safe-witness INNER',
        'source_allstate_rows':p['old_allstate_rows'],'source_allstate_indices':selected,
        'rows':[old['rows'][i] for i in selected],'matrix_shape':[len(selected),147],
        'matrix_f64le_sha256':selected_matrix.hexdigest(),'old_full_matrix_sha256_rechecked':old_matrix.hexdigest(),
        'original_M190_included':True,'M_source_allstate_indices':mandatory,
        'old_rows_are_preserved_memberships_not_deduplicated':True,'no_inner_margin_or_solver_guard':True}

def npy_f64_vector(raw,count):
    need(raw[:8]==b'\x93NUMPY\x01\x00','original NPY v1 fixed portable container')
    size=struct.unpack_from('<H',raw,8)[0];offset=10+size
    need(offset<=len(raw),'bounded NPY header')
    header=ast.literal_eval(raw[10:offset].decode('latin1'))
    need(header=={'descr':'<f8','fortran_order':False,'shape':(count,)},'exact original little-endian F64 vector schema')
    need(len(raw)==offset+count*8,'complete NPY payload with no trailing data')
    return raw[offset:]

def project_old_lambda(p,rows,selected,radius,worlds,geometry,work,budget,out):
    with zipfile.ZipFile(io.BytesIO(read(p['old_lambda_proposal']))) as z:
        need(z.namelist()==['lambda_vector.npy','dual_direction.npy'],'original two-array proposal container')
        raw=npy_f64_vector(z.read('lambda_vector.npy'),6161)
        npy_f64_vector(z.read('dual_direction.npy'),147) # Only schema admission; no direction is trusted/used.
    values=list(struct.unpack('<6161d',raw))
    need(all(math.isfinite(x) and x>=0 for x in values),'all original lambdas finite and nonnegative')
    old_cert=json.loads(read(p['old_allstate_certificate']))
    expected=[{'row':i,'lambda':packed(exact(x))} for i,x in enumerate(values) if x!=0]
    need(old_cert['nonzero_lambdas']==expected and unpacked(old_cert['radius_squared'])==radius,
         'old raw lambda exactly matches original stored certificate, not a new search')
    chosen=set(selected);projected=b''.join(raw[8*i:8*(i+1)] if i in chosen else b'\0'*8 for i in range(6161))
    selected_raw=b''.join(raw[8*i:8*(i+1)] for i in selected)
    full_pin=save(out/'PROJECTED_LAMBDA_ALL6161.f64le',projected,True)
    reduced_pin=save(out/'PROJECTED_LAMBDA_SELECTED.f64le',selected_raw,True)
    beta=F();g=[F()]*147;active=[];support={}
    for position,i in enumerate(selected):
        if position%128==0:budget.check()
        value=values[i]
        if value==0:continue
        lam=exact(value);row=rows[i];w=worlds[row['world_index']]
        beta+=lam*row['rhs_exact'];vector=coefficients(w,row['state'],row['preferred'],row['competitor'],geometry)
        for j,x in enumerate(vector):
            if x:g[j]+=lam*x;work['exact_projected_certificate_nonzero_terms']+=1
        active.append({'selected_row':position,'original_allstate_row':i,'lambda':packed(lam)})
        support[row['world']]=support.get(row['world'],0)+1
    g2=sum((x*x for x in g),F());contradiction=beta>0 and g2==0
    exclusion=beta>0 and beta*beta>radius*g2
    lower=beta*beta/g2 if beta>0 and g2>0 else None
    work['fixed_old_lambda_projections']=1;work['exact_projected_certificates']=1
    certificate={'scope':'Necessary singleton-N OUTER for all actual fixed-B/Q147 source49 policies with V>=L, original sphere only',
        'old_lambda_proposal':p['old_lambda_proposal'],'projected_all_old_rows':full_pin,'projected_selected_rows':reduced_pin,
        'old_lambda_values_unchanged_on_selected_rows':True,'unselected_old_rows_set_to_positive_zero':True,
        'beta':packed(beta),'g':[packed(x) for x in g],'g_squared':packed(g2),'original_radius_squared':packed(radius),
        'beta_squared':packed(beta*beta),'radius_squared_times_g_squared':packed(radius*g2),
        'beta_strictly_positive':beta>0,'strict_original_ball_exclusion':exclusion,
        'linear_system_infeasible_at_any_radius':contradiction,
        'fixed_linear_OUTER_required_radius_squared':packed(lower) if lower is not None else None,
        'do_not_extrapolate_fixed_original_ball_error_envelope_to_larger_neural_balls':True,
        'selected_nonzero_lambdas':active,'old_nonzero_lambda_count':len(expected),
        'retained_nonzero_lambda_count':len(active),'dropped_nonzero_lambda_count':len(expected)-len(active),'world_support':support,
        'new_optimizer_calls':0,'negative_result_means_inconclusive_not_feasible':True}
    return certificate

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);args=ap.parse_args()
    raw=Path(args.protocol).read_bytes();need(sha(raw)==args.protocol_sha256,'frozen complete protocol');p=json.loads(raw)
    need(p['review_status']=='APPROVED_FIXED_METHOD' and pin(__file__)==p['source'],'approved exact source identity')
    need(p['budget']=={'cpu_seconds':20,'wall_seconds':30} and p['lambda_rule']=='KEEP_OLD_WORD_IF_SINGLETON_N_ROW_ELSE_POSITIVE_ZERO',
         'one fixed projection, no numerical optimizer or hidden search')
    out=Path(p['output']);out.mkdir(parents=True,exist_ok=False);budget=Budget(p['budget'])
    work={'stored_oracle_state_equations_checked':0,'stored_oracle_edge_terms_checked':0,
        'current_stored_argmax_rows_checked':0,'current_stored_Bellman_states_checked':0,'current_action_equations':0,'current_edge_terms':0,
        'necessary_action_equations':0,'necessary_edge_terms':0,'necessary_action_sets_constructed':0,
        'old_OUTER_rows_rebuilt':0,'selected_singleton_N_OUTER_rows':0,'fixed_old_lambda_projections':0,
        'exact_projected_certificates':0,'exact_projected_certificate_nonzero_terms':0,
        'new_optimizers':0,'new_hidden_forwards':0,'new_Q_RN_forwards':0,'new_policy_DP_solves':0,
        'neural_backpropagations':0,'neural_optimizer_steps':0,'new_models':0,'new_worlds':0,'multi_N_branches_searched':0}
    save(out/'CLAIM.json',{'source':p['source'],'protocol_sha256':args.protocol_sha256,'one_projection_no_retry':True,'no_parameter_change':True})
    def timeout(signum,frame):raise TimeoutError('fixed necessary-floor projection cap')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout)
    signal.setitimer(signal.ITIMER_REAL,30);resource.setrlimit(resource.RLIMIT_CPU,(19,20))
    try:
        for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):need(os.environ.get(k)=='1','one-thread profile')
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        geometry=module('fixed_necessary_floor_geometry',p['geometry_source'])
        helper=module('fixed_model_type_helpers_only',p['model_helpers'])
        reader=module('fixed_current_stored_word_reader',p['qualified_reader'])
        read(p['source49']);read(p['theory']);read(p['old_outer_study_result'])
        with zipfile.ZipFile(io.BytesIO(read(p['model_archive']))) as z:anchor_raw=z.read('ORIGINAL_KEEP.MODEL.json')
        need(sha(anchor_raw)==ANCHOR==p['model_sha256'],'original cce6 complete model')
        anchor=json.loads(anchor_raw);current=json.loads(read(p['current_model']))
        need(anchor['fit']==11 and p['current_model']['sha256']==CURRENT,'fit11 and exact current identity')
        need(helper.protected(anchor)==helper.protected(current) and
             [helper.word(x) for x in helper.head(anchor)[147:]]==[helper.word(x) for x in helper.head(current)[147:]],
             'whole protected typed model and B49 unchanged')
        q0=[exact(x) for x in helper.head(anchor)[:147]];radius=sum((x*x for x in q0),F())/4
        need(len(q0)==147 and 0<radius<1,'original sphere and original source49 uniform no-overflow domain')
        worlds=geometry.load_worlds(p,q0,work,budget)
        private_worlds,counts=admit_current_and_floor(p,worlds,reader,helper,geometry,work,budget)
        npin=save(out/'NECESSARY_ACTION_SETS_PRIVATE.json.gz',gzip.compress(canonical({'floor':'U on originalM134; original V0cc outside','worlds':private_worlds,'counts':counts}),mtime=0),True)
        rows,selected,row_receipt=bind_and_select_rows(p,worlds,q0,geometry,work,budget)
        rpin=save(out/'N_SINGLETON_ROWS_PRIVATE.json.gz',gzip.compress(canonical(row_receipt),mtime=0),True)
        cert=project_old_lambda(p,rows,selected,radius,worlds,geometry,work,budget,out)
        cpin=save(out/'PROJECTED_CERTIFICATE_PRIVATE.json',cert)
        budget.check()
        result={'status':'COMPLETE_FIXED_PROJECTION_ORIGINAL_BALL_EXCLUDED' if cert['strict_original_ball_exclusion'] else 'COMPLETE_FIXED_PROJECTION_INCONCLUSIVE_NOT_FEASIBILITY',
            'source':p['source'],'protocol_sha256':args.protocol_sha256,'anchor':ANCHOR,'current_floor_parent':CURRENT,
            'counts':counts,'selected_rows':len(selected),'original_M190_included':True,'complete_multi_N_disjunction_retained':True,
            'N_sets':npin,'rows':rpin,'certificate':cpin,'original_radius_squared':packed(radius),
            'beta_float_for_display':float(unpacked(cert['beta'])),'g_squared_float_for_display':float(unpacked(cert['g_squared'])),
            'old_nonzero_lambdas':cert['old_nonzero_lambda_count'],'retained_nonzero_lambdas':cert['retained_nonzero_lambda_count'],
            'strict_original_ball_exclusion':cert['strict_original_ball_exclusion'],'linear_system_infeasible_at_any_radius':cert['linear_system_infeasible_at_any_radius'],
            'work':work,'cost_before_final_write':budget.spent(),
            'scope':'Actual all-state V>=L necessary conditions on original16 development graphs and fixed B/H/Q147/R0; unlike fixed-witness INNER. No fresh-world or deployed-model claim.',
            'limitations':['No certificate is inconclusive; no feasible model constructed.','No multiple-N alternative is arbitrarily dropped or searched.','Original source49 ball envelope is not extrapolated to a larger neural ball.','Stored current score execution receipt is reused; current argmax and local Bellman identities are checked without new RN or DP.']}
        save(out/'RESULT.json',result);budget.check()
        print(json.dumps({'status':result['status'],'counts':counts,'selected_rows':len(selected),'retained_nonzero_lambdas':cert['retained_nonzero_lambda_count'],'work':work}),flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL,0)
        save(out/'FAILURE.json',{'type':type(error).__name__,'message':str(error),'work':work,'no_retry':True,'any_result_does_not_override_failure':True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);save(out/'COMPLETE_COST.json',budget.spent())

if __name__=='__main__':main()
