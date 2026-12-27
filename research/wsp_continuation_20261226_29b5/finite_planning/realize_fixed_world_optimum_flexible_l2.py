"""TRAIN-only realization of the fixed-world constrained optimum in weights."""
from fractions import Fraction as F
from pathlib import Path
import argparse, copy, gzip, hashlib, json, sys, time

TARGET = '0000:physical:324'
RESERVE = F(1, 1 << 24)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def wire(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def run(a):
    cpu, wall = time.process_time(), time.monotonic()
    a.output.mkdir(parents=True, exist_ok=False)
    protocol = {'schema': 'hepta.wsp.fixed-world-optimum-weight-realization-flexible.l2.v1',
        'source': pin(Path(__file__).read_bytes()), 'target_feature': TARGET,
        'target_parent_action': 3, 'target_action': 4,
        'target_selection': 'fixed TRAIN0000 exact component-constrained optimum, before these LPs',
        'frozen_encoder_Belief_and_terminal_decoder': True,
        'preservation': 'original action or archived locally-safe best terminal at any tick; fixed target must switch',
        'menus': [{'name': 'shared_cone', 'dimension': 49, 'previous_L1_bound_removed': '1/2', 'global_hidden_box': True},
                  {'name': 'shared_saved_nonincrease', 'dimension': 49, 'previous_L1_bound_removed': '1/2', 'global_hidden_box': False}],
        'objective': 'minimum L1 change without an L1 hard bound; exact stored L2<=1 admission',
        'target_continuation_margin': '1/1048576', 'cone_reserve': str(RESERVE),
        'protected_positive_margin': 'min(original gap/1024, 1/16777216)',
        'stored_L2_budget': '1', 'numeric_LP_is_proposal_only': True,
        'new_Actor_PMF_world_or_holdout_calls': 0, 'production_writes': 0,
        'actual_BLAS_validation_pending': True}
    (a.output / 'PROTOCOL.public.json').write_bytes(wire(protocol))
    sys.path.insert(0, str(a.reference))
    import solve_safe_subset as old
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    bank, gains, model, parent, archive, baseline = old.load_inputs(a.archive, a.selected, a.checkpoint)
    assert len(bank) == 1386 and TARGET in gains
    assert bank[TARGET]['original'] == 3 and gains[TARGET]['selected_action'] == 4
    safe = {k:g for k,g in gains.items() if bank[k]['original'] in (1,2,3) and g['selected_action'] == min((v for v in bank[k]['legal'] if v in (0,4,5)),key=lambda v:(-bank[k]['scores'][v],v))}
    assert TARGET in safe
    summaries = []
    for menu in protocol['menus']:
        name, dim = menu['name'], menu['dimension']
        family_dir = a.output / name; family_dir.mkdir()
        shared = dim == 49
        mat, rhs = [], []
        for key, item in sorted(bank.items()):
            target = 4 if key == TARGET else item['original']
            h = np.asarray([float(v) for v in item['h']])
            nonincrease = np.zeros(2*dim); nonincrease[:49] = h
            mat.append(nonincrease); rhs.append(0.)
            if key in safe and key != TARGET: continue
            for other in item['legal']:
                if other == target: continue
                gap = item['scores'][target] - item['scores'][other]
                if target not in (1, 2, 3) and other not in (1, 2, 3):
                    assert gap > 0 or gap == 0 and target < other
                    continue
                coefficient = np.zeros(2 * dim)
                if other in (1, 2, 3):
                    start = 0 if shared else (other - 1) * 49
                    coefficient[start:start+49] += h
                if target in (1, 2, 3):
                    start = 0 if shared else (target - 1) * 49
                    coefficient[start:start+49] -= h
                if key == TARGET: margin = F(1, 1 << 20)
                else:
                    assert gap >= 0
                    margin = min(gap / 1024, RESERVE) if gap else F()
                mat.append(coefficient); rhs.append(float(gap - margin))
        for j in range(dim):
            for sign in (-1, 1):
                row = np.zeros(2*dim); row[j] = sign; row[dim+j] = -1
                mat.append(row); rhs.append(0.)
        row = np.zeros(2*dim); row[dim:] = 1
        # L1 is minimized as a planning objective; no L1 admission limit here.
        if menu['global_hidden_box']:
            for i in range(1 if shared else 3):
                row = np.zeros(2*dim); start = i*49
                row[dim+start:dim+start+48] = 1; row[start+48] = 1
                mat.append(row); rhs.append(-float(RESERVE))
        objective = np.r_[np.zeros(dim), np.ones(dim)]
        begin = time.process_time()
        lp = linprog(objective, A_ub=np.asarray(mat), b_ub=np.asarray(rhs),
            bounds=[(None,None)]*dim+[(0,None)]*dim, method='highs',
            options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        case = {'family':name,'LP_status':int(lp.status),'LP_message':lp.message,
            'constraint_rows':len(mat),'LP_CPU_seconds':time.process_time()-begin,
            'source_support_rows':len(bank),'dimension':dim,
            'candidate_accepted_in_saved_affine_model':False,
            'numeric_infeasibility_is_not_exact_obstruction':not lp.success}
        if lp.success:
            proposed = np.tile(lp.x[:49],(3,1)) if shared else lp.x[:147].reshape(3,49)
            child = np.asarray(parent+proposed,dtype='<f8')
            delta = [[F(float(child[i,j]))-F(float(parent[i,j])) for j in range(49)] for i in range(3)]
            norm2 = sum((v*v for row in delta for v in row),F())
            l1 = sum((abs(v) for row in delta for v in row),F())
            maxima = [row[-1]+sum(map(abs,row[:-1]),F()) for row in delta]
            changes, violations, min_margin = [], [], None
            for key, item in sorted(bank.items()):
                scores = list(item['scores'])
                for i in range(3): scores[i+1] += sum((v*h for v,h in zip(delta[i],item['h'])),F())
                chosen = min(item['legal'],key=lambda v:(-scores[v],v))
                allowed = {4} if key == TARGET else ({item['original'],safe[key]['selected_action']} if key in safe else {item['original']})
                if chosen not in allowed: violations.append({'feature_ref':key,'allowed':sorted(allowed),'actual':chosen})
                if chosen != item['original']: changes.append({'feature_ref':key,'parent':item['original'],'actual':chosen})
                margin = min(scores[chosen]-scores[b] for b in item['legal'] if b != chosen)
                min_margin = margin if min_margin is None else min(min_margin,margin)
            cone = all(v <= 0 for v in maxima)
            valid = not violations and norm2 <= 1 and (not menu['global_hidden_box'] or cone)
            case.update({'candidate_accepted_in_saved_affine_model':valid,
                'stored_L1':str(l1),'stored_L2_squared':str(norm2),'stored_L2_display':float(norm2)**.5,
                'actual_changed_F64_words':sum(v != 0 for row in delta for v in row),
                'global_affine_continuation_nonincrease':cone,
                'hidden_box_max_score_changes':[str(v)for v in maxima],
                'exact_saved_support_action_violations':len(violations),'changed_rows':len(changes),
                'minimum_winning_margin':str(min_margin)})
            private = {'head_3x49_f64le_hex':child.tobytes().hex(),'changes':changes,'violations':violations,
                'LP_solution':lp.x.tolist(),'exact_deltas':[[str(v)for v in row]for row in delta]}
            (family_dir/'PROPOSAL.private.json').write_bytes(wire(private))
            if valid:
                candidate = copy.deepcopy(model)
                for i in range(3):
                    candidate['network']['w2'][i] = child[i,:48].tolist()
                    candidate['network']['b2'][i] = float(child[i,48])
                raw = gzip.compress(wire(candidate),mtime=0)
                (family_dir/'CANDIDATE.private.json.gz').write_bytes(raw)
                case['candidate_checkpoint'] = pin(raw)
        (family_dir/'RESULT.public.json').write_bytes(wire(case)); summaries.append(case)
        print(json.dumps(case,sort_keys=True),flush=True)
    report = {'schema':'hepta.wsp.fixed-world-optimum-weight-realization-flexible-result.l2.v1','cases':summaries,
        'LP_calls':2,'eligible_archived_safe_targets':len(safe),'source_support_rows':len(bank),'target':TARGET,
        'new_Actor_calls':0,'new_PMF_calls':0,'new_worlds':0,'holdout_reads':0,
        'actual_BLAS_verified':False,'production_eligible':False,
        'environment':{'python':sys.version,'numpy':np.__version__,'scipy':scipy.__version__},
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
    (a.output/'RESULT.public.json').write_bytes(wire(report))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('reference','archive','selected','checkpoint','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();c0,w0=time.process_time(),time.monotonic()
    try:run(a)
    except BaseException as exc:
        if a.output.exists():(a.output/'FAILURE.private.json').write_bytes(wire({'type':type(exc).__name__,'message':str(exc)}))
        raise
    finally:
        if a.output.exists():(a.output/'PROCESS_COST.public.json').write_bytes(wire({'CPU_seconds':time.process_time()-c0,'wall_seconds':time.monotonic()-w0}))
