"""One post-result dual-witness proposal; no policy evaluation or candidate."""
from array import array
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import struct
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
PRIMARY = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1')
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
DELTA, EPSILON = F(1, 2**20), F(1, 2**35)
CHECKS, PINS = Counter(), {}
CAP, RESERVE = 32*1024**2, 8*1024**2


def check(ok, label):
    if not ok:
        raise AssertionError(label)
    CHECKS[label] += 1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    path = str(path)
    check(path in PINS, 'declared_input')
    raw = Path(path).read_bytes()
    pin = PINS[path]
    check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'pinned_input')
    return raw


def doc(path):
    return json.loads(read(path))


def save(name, value, final=False):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    used = sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())
    check(used+len(raw) <= (CAP if final else CAP-RESERVE), 'evidence_cap')
    check(shutil.disk_usage(HERE).free >= len(raw)+64*1024**2, 'filesystem_reserve')
    path = HERE/'output'/name
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path':str(path), 'bytes':len(raw), 'sha256':sha(raw)}


def binary(text, n):
    raw = bytes.fromhex(text)
    check(len(raw) == n*8, 'exact_word_width')
    v = struct.unpack('<'+'d'*n, raw)
    check(all(math.isfinite(x) for x in v), 'finite_words')
    return tuple(F.from_float(x) for x in v)


def down(x):
    value = float(x)
    if F.from_float(value) > x:
        value = math.nextafter(value, -math.inf)
    check(F.from_float(value) <= x, 'directed_rhs')
    return value


def plain(value):
    if isinstance(value, dict):
        return {str(k):plain(v) for k,v in value.items()}
    if hasattr(value, 'tolist'):
        return plain(value.tolist())
    if isinstance(value, (list,tuple)):
        return [plain(x) for x in value]
    if isinstance(value,float) and not math.isfinite(value):
        return {'nonfinite':repr(value)}
    return value


def main():
    start = time.perf_counter()
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (180,200))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key] = '1'
    def timeout(signum, frame):
        raise TimeoutError('fixed certificate budget')
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, 240)
    plan_raw = (HERE/'PLAN.json').read_bytes()
    check(len(sys.argv)==2 and sha(plan_raw)==sys.argv[1], 'explicit_plan_identity')
    plan = json.loads(plan_raw)
    check(plan['status']=='SEALED_BEFORE_DUAL_PROPOSAL', 'prospective_diagnostic')
    PINS.update({p['path']:p for p in plan['inputs']+plan['sources']})
    check(len(PINS)==len(plan['inputs'])+len(plan['sources']), 'unique_pins')
    check(shutil.disk_usage(HERE).free >= 128*1024**2, 'initial_headroom')
    (HERE/'output').mkdir(mode=0o700, exist_ok=False)
    save('STARTED.json', {'plan_sha256':sha(plan_raw), 'utc':datetime.now(timezone.utc).isoformat()})
    result = {'schema':'hepta.joint-safe.fixed-target-exact-contradiction.v1',
              'status':'RUNNING', 'plan_sha256':sha(plan_raw),
              'started_utc':datetime.now(timezone.utc).isoformat(),
              'dual_optimizer_calls':0, 'candidate_optimizer_calls':0,
              'new_model_calls':0, 'new_draws':0, 'candidate_created':False,
              'fresh64_accessed':False, 'blind256_accessed':False,
              'proof_scope':'fixed_target_original_delta_budget_and_sufficient_halfspaces'}
    try:
        for path in PINS:
            read(path)
        previous = doc(PRIMARY/'output/RESULT.json')
        check(previous['status']=='NO_ACCEPTED_NUMERICAL_PROPOSAL' and previous['solver_status']==2
              and previous['optimizer_calls']==1 and previous['inputs_unchanged'], 'retained_primary_failure')
        seal = doc(PRIMARY/'output/SAFE_SET_AND_TARGET_SEAL.json')
        descriptions = json.loads(gzip.decompress(read(seal['descriptions']['path'])))
        check(seal['target']==descriptions['target']==previous['selected_root_target'], 'fixed_target')
        check(F(descriptions['final_delta'])==DELTA and F(descriptions['internal_delta'])==2*DELTA
              and F(descriptions['score_roundoff'])==EPSILON, 'original_margins')
        hidden_raw = read(seal['hidden']['path'])
        action_n = len(descriptions['rows'])
        check(action_n==previous['action_rows']==31799 and len(descriptions['state_locations'])==29215
              and len(hidden_raw)==29215*48*8, 'complete_frozen_shapes')
        model_raw = read(FEATURE/'artifacts/TRAINED_MODEL.json')
        model = json.loads(model_raw)
        q_words = [model['network']['w2'][a]+[model['network']['b2'][a]] for a in range(3)]
        check(len(q_words)==3 and all(len(x)==49 for x in q_words), 'Q_shape')
        theta = [[F.from_float(x) for x in row] for row in q_words]
        theta_hex = [b''.join(struct.pack('<d', x) for x in row).hex() for row in q_words]
        extraction = doc(FEATURE/'extraction/RESULT.json')
        check(extraction['status']=='PASS' and extraction['worlds']==64 and extraction['rows']==29215,
              'complete_native_feature_evidence')
        import numpy as np
        import scipy
        from scipy.optimize import linprog
        from scipy.sparse import csr_matrix, diags, eye, hstack
        arrays = np.load(io.BytesIO(read(previous['numerical_lp']['path'])), allow_pickle=False)
        matrix = csr_matrix((arrays['data'],arrays['indices'],arrays['indptr']), shape=tuple(arrays['shape']))
        b_internal = arrays['b']
        lower, upper = arrays['lower'], arrays['upper']
        m,n = matrix.shape
        check((m,n)==(action_n+295,294) and np.isfinite(matrix.data).all()
              and np.isfinite(b_internal).all(), 'matrix_shape_finite')
        check(np.array_equal(lower,np.r_[np.full(147,-16.),np.zeros(147)])
              and np.array_equal(upper,np.full(294,16.)), 'original_box')
        # A numerical relaxation only; the eventual certificate rebuilds b exactly.
        b_bar = b_internal.copy()
        b_bar[:action_n] = np.nextafter(np.nextafter(b_internal[:action_n],np.inf)+float(DELTA),np.inf)
        shifted = b_bar-matrix@lower
        wide = matrix@diags(upper-lower)
        dual_a = hstack((-wide.T,-eye(n)),format='csr')
        dual_c = np.r_[shifted,np.ones(n)]
        dual_eq = csr_matrix((np.ones(m),(np.zeros(m,dtype=np.int32),np.arange(m))),shape=(1,m+n))
        options = {'presolve':True,'time_limit':90.,'primal_feasibility_tolerance':1e-9,
                   'dual_feasibility_tolerance':1e-9,'threads':1,'parallel':False}
        save('SOLVE_STARTED.json', {'utc':datetime.now(timezone.utc).isoformat(),
                                   'method':'highs-ds','options':options,'variables':m+n,'inequalities':n,
                                   'original_numerical_lp':previous['numerical_lp']})
        result.update(dual_optimizer_calls=1,numpy_version=np.__version__,scipy_version=scipy.__version__)
        solve_start = time.perf_counter()
        solution = linprog(dual_c,A_ub=dual_a,b_ub=np.zeros(n),A_eq=dual_eq,b_eq=[1.],
                           bounds=(0,None),method='highs-ds',options=options)
        result['solve_seconds'] = time.perf_counter()-solve_start
        result['solver_output'] = save('SOLVER_OUTPUT.json', plain(dict(solution)))
        result.update(solver_success=bool(solution.success),solver_status=int(solution.status),
                      solver_message=str(solution.message))
        if not solution.success or solution.x is None or not np.isfinite(solution.x).all():
            result['status']='INCONCLUSIVE_NO_DUAL_PROPOSAL'
            return
        y = [F.from_float(max(0.,float(x))) for x in solution.x[:m]]
        support = [i for i,w in enumerate(y) if w]
        check(support and sum(y)>0, 'nonnegative_nonzero_witness')
        result.update(support_rows=len(support),negative_raw_duals_clamped=int(np.count_nonzero(solution.x[:m]<0)),
                      numerical_objective=float(solution.fun))
        support_states = {descriptions['rows'][i]['state'] for i in support if i<action_n}
        wanted_by_world = {}
        for sid in support_states:
            ordinal, local = descriptions['state_locations'][sid]
            wanted_by_world.setdefault(ordinal,{})[local]=sid
        retained = {}
        safe_records = {}
        support_feature_sources = []
        for call in extraction['calls']:
            check(len(call['ordinals'])==2, 'feature_pair_arity')
            if not any(k in wanted_by_world for k in call['ordinals']):
                continue
            request_raw = gzip.decompress(read(call['request']['path']))
            response_raw = gzip.decompress(read(call['response']['path']))
            check(sha(request_raw)==call['request_sha256'] and sha(response_raw)==call['response_sha256'],
                  'native_message_sha')
            request,response = json.loads(request_raw),json.loads(response_raw)
            check(response['request_sha256']==sha(request_raw) and request['original_json'].encode()==model_raw
                  and request['candidate_json'].encode()==model_raw, 'native_original_model_binding')
            check(request['expected_implementation_sha256']==response['source_identity']['implementation_sha256']
                  =='052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1', 'native_source_binding')
            check(sha(request['environment_reference_json'].encode())==response['environment_reference_sha256']
                  =='776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7', 'fixed_reference_binding')
            check(len(response['worlds'])==2 and response['quality']['complete_requested_cohort_evaluated'],
                  'complete_pair')
            support_feature_sources.append(call)
            for ordinal,world in zip(call['ordinals'],response['worlds']):
                if ordinal not in wanted_by_world:
                    continue
                mask_pin = seal['safe_actions'][ordinal]
                mask = json.loads(gzip.decompress(read(mask_pin['path'])))
                check(mask['ordinal']==ordinal and len(mask['states'])==len(world['rows']), 'mask_world_binding')
                for local,sid in wanted_by_world[ordinal].items():
                    row = world['rows'][local]
                    check(row['native_state_index']==local and row['baseline_scores_f64_le_hex']==row['candidate_scores_f64_le_hex']
                          and row['feature_scores_bit_identical_to_native_node'], 'native_row_binding')
                    check(bytes.fromhex(row['feature_hidden_f64_le_hex'])==hidden_raw[sid*384:(sid+1)*384],
                          'cached_hidden_word_identity')
                    h = binary(row['feature_hidden_f64_le_hex'],48)
                    check(all(abs(x)<=1 for x in h), 'hidden_bound')
                    scores = binary(row['baseline_scores_f64_le_hex'],6)
                    check(len(row['legal'])==6 and all(isinstance(x,bool) for x in row['legal']), 'legal_mask')
                    argmax = max((a for a in range(6) if row['legal'][a]), key=lambda a:(scores[a],-a))
                    check(argmax==row['baseline_action']==row['candidate_action'], 'old_policy_argmax')
                    mask_row = mask['states'][local]
                    check(mask_row['native_state_index']==local and mask_row['global_state_index']==sid
                          and mask_row['baseline']==argmax and mask_row['legal']==row['legal'], 'safe_record_binding')
                    canonical = json.dumps(row['state'],sort_keys=True,separators=(',',':')).encode()
                    check(sha(canonical)==mask_row['canonical_state_json_sha256'], 'safe_state_binding')
                    retained[sid] = {'ordinal':ordinal,'local':local,'hidden':h,'scores':scores,'row':row}
                    safe_records[sid] = mask_row
        check(set(retained)==support_states, 'all_supported_native_rows')
        s = [F(0)]*294
        rhs_sum = F(0)
        rows = []
        for index in support:
            if index<action_n:
                description = descriptions['rows'][index]
                sid,winner,opponent = description['state'],description['winner'],description['opponent']
                source, mask = retained[sid],safe_records[sid]
                row = source['row']; h=source['hidden']+(F(1),)
                check(winner!=opponent and row['legal'][winner] and row['legal'][opponent], 'legal_comparison')
                if description['kind']=='preservation':
                    check(winner==row['baseline_action'] and opponent not in mask['safe_actions'], 'preservation_semantics')
                else:
                    check(description['kind']=='improvement' and sid==seal['target']['state']
                          and winner==seal['target']['action'], 'fixed_target_semantics')
                affine = [sum(x*w for x,w in zip(h,t)) for t in theta]
                def score(a):
                    return affine[a-1] if a in (1,2,3) else source['scores'][a]
                coefficients = {}
                if opponent in (1,2,3):
                    coefficients.update({49*(opponent-1)+j:x for j,x in enumerate(h) if x})
                if winner in (1,2,3):
                    coefficients.update({49*(winner-1)+j:-x for j,x in enumerate(h) if x})
                check(coefficients, 'nonconstant_action_row')
                nq=int(winner in (1,2,3))+int(opponent in (1,2,3))
                rhs = score(winner)-score(opponent)-DELTA-nq*EPSILON
                internal = rhs-DELTA
                context = {'description':description,'ordinal':source['ordinal'],'native_state_index':source['local'],
                           'state_sha256':row['state_sha256'],'hidden_f64_le_hex':row['feature_hidden_f64_le_hex'],
                           'scores_f64_le_hex':row['baseline_scores_f64_le_hex'],'legal':row['legal'],
                           'baseline_action':row['baseline_action'],'joint_safe_actions':mask['safe_actions'],
                           'safe_record':mask,'safe_record_source':seal['safe_actions'][source['ordinal']]}
            else:
                j=index-action_n
                if j<294:
                    k=j//2
                    coefficients={k:F(1 if j%2==0 else -1),147+k:F(-1)}
                    rhs=F(0)
                else:
                    check(j==294, 'auxiliary_index')
                    coefficients={k:F(1) for k in range(147,294)}
                    rhs=F(128)
                internal=rhs
                context={'auxiliary_index':j}
            actual=matrix.getrow(index)
            actual_coefficients={int(j):F.from_float(float(v)) for j,v in zip(actual.indices,actual.data) if v}
            check(actual_coefficients==coefficients, 'independent_coefficient_reconstruction')
            check(struct.pack('<d',float(b_internal[index]))==struct.pack('<d',down(internal)),
                  'independent_internal_rhs_reconstruction')
            weight=y[index]
            for column,value in coefficients.items():
                s[column]+=weight*value
            rhs_sum+=weight*rhs
            rows.append({'index':index,'y':str(weight),'coefficients':{str(k):str(v) for k,v in coefficients.items()},
                         'rhs':str(rhs),'context':context})
        lower_q=[F(-16)]*147+[F(0)]*147
        upper_q=[F(16)]*294
        minimum=sum(value*(lower_q[j] if value>=0 else upper_q[j]) for j,value in enumerate(s))
        contradiction=minimum-rhs_sum
        witness={'schema':'hepta.joint-safe.portable-box-contradiction.v1','plan_sha256':sha(plan_raw),
                 'primary_result_sha256':PINS[str(PRIMARY/'output/RESULT.json')]['sha256'],
                 'target':seal['target'],'delta':str(DELTA),'epsilon':str(EPSILON),
                 'original_Q_rows_f64_le_hex':theta_hex,'rows':rows,
                 'lower':list(map(str,lower_q)),'upper':list(map(str,upper_q)),
                 's':list(map(str,s)),'weighted_rhs':str(rhs_sum),'minimum_on_box':str(minimum),
                 'contradiction':str(contradiction),'contradiction_display':float(contradiction),
                 'support_feature_sources':support_feature_sources,'sum_y':str(sum(y)),
                 'new_model_calls':0,'candidate_created':False}
        result['witness']=save('EXACT_WITNESS.json',witness)
        result.update(contradiction_exact=str(contradiction),contradiction_display=float(contradiction),
                      action_support_rows=sum(i<action_n for i in support),
                      auxiliary_support_rows=sum(i>=action_n for i in support),
                      exact_infeasible=contradiction>0,
                      status='EXACT_FIXED_TARGET_INFEASIBLE' if contradiction>0 else 'INCONCLUSIVE_EXACT_BOUND')
    except BaseException as error:
        result.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for path in PINS:
                read(path)
            check((HERE/'PLAN.json').read_bytes()==plan_raw,'plan_unchanged')
            result['inputs_unchanged']=True
        except BaseException as error:
            result.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_recheck_error=repr(error))
        result.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-start,
                      cpu_seconds=time.process_time(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=dict(CHECKS),check_count=sum(CHECKS.values()))
        pin=save('RESULT.json',result,final=True)
        print(json.dumps({'status':result['status'],'result':pin,'dual_optimizer_calls':result['dual_optimizer_calls'],
                          'exact_infeasible':result.get('exact_infeasible'),
                          'contradiction_display':result.get('contradiction_display'),
                          'wall_seconds':result['wall_seconds'],'error':result.get('error')}),flush=True)
        if result['status'].startswith('FAILED'):
            raise SystemExit(1)


if __name__=='__main__':
    main()
