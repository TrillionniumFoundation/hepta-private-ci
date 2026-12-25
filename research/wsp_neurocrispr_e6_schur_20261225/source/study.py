"""Frozen local G-Schur head experiment; no gradient, sampling, or deployment."""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    if os.environ.get(_name) != '1':
        raise RuntimeError('single-thread environment required before NumPy import')
import copy
import gzip
import hashlib
import importlib.util
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import resource
import signal
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'run'
COUNTS = defaultdict(int)
STAGES = {}
WRITTEN = 0


def encoded(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def put(name, value, raw=False):
    global WRITTEN
    data = value if raw else encoded(value)
    if name.endswith('.gz'):
        data = gzip.compress(data, mtime=0)
    if len(data) > 4 * 1024**2 or WRITTEN + len(data) > 20 * 1024**2:
        raise RuntimeError('frozen scientific output limit')
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    WRITTEN += len(data)
    return {'file': name, **pin(data)}


def progress(phase, **extra):
    i = COUNTS['progress_writes']; COUNTS['progress_writes'] += 1
    return put('progress/%04d.json' % i, dict(phase=phase, counts=dict(COUNTS), **extra))


def read(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('regular input required')
    st = path.stat(); b = path.read_bytes(); after = path.stat()
    if (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError('input changed during read')
    if pin(b) != {k: expected[k] for k in ('bytes', 'sha256')}:
        raise ValueError('frozen identity mismatch: ' + path.name)
    return b


def scalar(v):
    if not isinstance(v, F):
        v = F(v)
    if max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > 524288:
        raise OverflowError('fixed aggregate rational bit cap')
    s = 1 << 48
    lo = v.numerator * s // v.denominator
    hi = -((-v.numerator * s) // v.denominator)
    return {'numerator_hex': hex(v.numerator), 'denominator_hex': hex(v.denominator),
            'display': float(v), 'Q48': [lo, hi]}


def compact_scalar(v):
    s = scalar(v)
    return {k: s[k] for k in ('display', 'Q48')}


def cvar(pmf):
    tail = F(1, 20); total = F(0)
    for payoff, mass in sorted(pmf.items()):
        take = min(tail, mass); total -= take * payoff; tail -= take
        if not tail:
            break
    if tail != 0:
        raise ValueError('incomplete tail')
    return total * 20


def head(np, actor, w, bias, h):
    out = w @ h + bias
    if not np.isfinite(out).all():
        raise ValueError('nonfinite head')
    belief = float(actor.sigmoid(out[3]))
    q = np.array([0., *out[:3].tolist(), 1 - 2 * belief, 2 * belief - 1])
    COUNTS['shared_head_forward_calls'] += 1
    return out, belief, q


def features(np, I, model, archive, case):
    data = read(archive / case['world']['file'], case['world'])
    world = json.loads(gzip.decompress(data))
    actor = I.Actor(model)
    n = actor.network
    hidden, original, qrows, beliefs = [], [], [], []
    progress('feature_case_start', case=case['name'], pending_states=len(world['states']))
    for state in world['states']:
        mass, bank, pub = actor.represent(world['public'], state)
        COUNTS['manual_representation_calls'] += 1
        h = np.tanh(n['w1'] @ np.r_[pub, mass, bank] + n['b1'])
        out, belief, q = head(np, actor, n['w2'], n['b2'], h)
        COUNTS['full_Actor_predict_calls'] += 1
        observed = actor.predict(world['public'], state)
        if np.array(observed['q'], dtype=np.float64).tobytes() != q.tobytes():
            raise AssertionError('original Actor/shared-head bytes differ')
        if F(observed['belief']) != F(belief) or F(observed['logit']) != F(float(out[3])):
            raise AssertionError('original belief/logit mismatch')
        hidden.append(h); original.append(out); qrows.append(q); beliefs.append(belief)
    h = np.asarray(hidden); out = np.asarray(original); q = np.asarray(qrows)
    if h.shape != (len(world['states']), 48):
        raise ValueError('hidden shape')
    progress('feature_case_complete', case=case['name'], states=len(h))
    return world, h, out, q, np.asarray(beliefs)


def choose(np, A, W):
    clock, cpu = time.monotonic(), time.process_time()
    G = A.T @ A / len(A)
    if not np.isfinite(G).all() or not (np.diag(G) > 0).all():
        raise ValueError('positive finite calibration diagonal required')
    H = G + np.diag(np.diag(G)) * (2. ** -20)
    np.linalg.cholesky(H); COUNTS['Cholesky_calls'] += 1
    P = np.linalg.solve(H, np.eye(48)); COUNTS['linear_system_solve_calls'] += 1
    active = list(range(48)); current = W.copy(); removed = []; history = []
    checkpoints = {}
    for step in range(1, 9):
        if not (np.diag(P) > 0).all():
            raise ValueError('nonpositive inverse diagonal')
        costs = np.sum(current * current, axis=0) / np.diag(P)
        j = min(range(len(active)), key=lambda index: (float(costs[index]), active[index]))
        old_index = active[j]
        ratio = P[j, :] / P[j, j]
        updated = current - current[:, j:j+1] * ratio[None, :]
        keep = [x for x in range(len(active)) if x != j]
        next_P = P[np.ix_(keep, keep)] - np.outer(P[keep, j], P[j, keep]) / P[j, j]
        history.append({'step': step, 'removed_index': old_index, 'marginal_cost': float(costs[j]),
                        'eligible_indices': active.copy(), 'eligible_costs': costs.tolist()})
        removed.append(old_index); active.pop(j)
        current = updated[:, keep]; P = next_P
        if step in (1, 4, 8):
            S, R = active.copy(), removed.copy()
            U = np.linalg.solve(H[np.ix_(S, S)], H[np.ix_(S, R)] @ W[:, R].T).T
            COUNTS['linear_system_solve_calls'] += 1
            joint = np.zeros_like(W); joint[:, S] = W[:, S] + U
            error = float(np.max(np.abs(joint[:, S] - current)))
            # This is a fixed numerical consistency threshold, not an exact optimality claim.
            if error > 1e-7:
                raise AssertionError('sequential/joint numerical mismatch')
            residual = U @ H[np.ix_(S, S)] - W[:, R] @ H[np.ix_(R, S)]
            D = joint - W
            unpenalized = A @ D.T
            cost = float(np.sum((D @ H) * D))
            naive = W.copy(); naive[:, R] = 0.
            checkpoints[step] = {'compensated': joint, 'uncompensated': naive,
                                'removed': R, 'retained': S}
            history[-1]['joint'] = {'normal_equation_max_abs_residual': float(np.max(np.abs(residual))),
                                  'sequential_joint_max_abs_difference': error,
                                  'regularized_objective': cost,
                                  'calibration_output_MSE': float(np.mean(unpenalized * unpenalized)),
                                  'removed_outgoing_columns_exact_zero': bool((joint[:, R] == 0).all())}
    STAGES['selection_and_three_joint_refits'] = {'CPU_seconds': time.process_time()-cpu,
                                                 'wall_seconds': time.monotonic()-clock}
    return checkpoints, history, G, H


def diagnose(np, I, model, case, world, h, baseline_out, baseline_q, baseline_beliefs, candidates):
    masks = np.asarray(world['masks'], dtype=bool)
    baseline_masked = np.where(masks, baseline_q, -np.inf)
    base_actions = np.argmax(baseline_masked, axis=1)
    sorted_scores = np.sort(baseline_masked, axis=1)
    gaps = sorted_scores[:, -1] - sorted_scores[:, -2]
    result, actions = {}, {}
    q_indices = sorted(set((0, len(h)//2, len(h)-1)))
    for name, weights in candidates.items():
        clone = copy.deepcopy(model); clone['network']['w2'] = weights.tolist()
        actor = I.Actor(clone)
        outputs, qs, bs = [], [], []
        for index, feature in enumerate(h):
            out, belief, q = head(np, actor, weights, actor.network['b2'], feature)
            outputs.append(out); qs.append(q); bs.append(belief)
            if index in q_indices and name != 'parent_f64':
                COUNTS['full_Actor_predict_calls'] += 1
                prediction = actor.predict(world['public'], world['states'][index])
                if np.asarray(prediction['q'], dtype=np.float64).tobytes() != q.tobytes():
                    raise AssertionError('materialized candidate Actor/shared-head mismatch')
                COUNTS['candidate_full_Actor_qualification_matches'] += 1
        outputs = np.asarray(outputs); qs = np.asarray(qs); bs = np.asarray(bs)
        selected = np.argmax(np.where(masks, qs, -np.inf), axis=1)
        delta = np.max(np.where(masks, np.abs(qs-baseline_q), 0), axis=1)
        # Outward one-ULP enclosures cover each finite F64 subtraction, then
        # compare exact dyadic bounds. This is a numerical score check.
        gap_lower = np.nextafter(gaps, -np.inf)
        delta_upper = np.nextafter(delta, np.inf)
        if not np.isfinite(gap_lower).all() or not np.isfinite(delta_upper).all():
            raise ValueError('finite score-gap enclosure required')
        strict = [F(float(g)) > 2*F(float(e)) for g, e in zip(gap_lower, delta_upper)]
        if any(ok and int(new) != int(old) for ok, new, old in zip(strict, selected, base_actions)):
            raise AssertionError('observed strict score-margin implication failed')
        diff = outputs-baseline_out
        result[name] = {'output_MSE': float(np.mean(diff*diff)), 'output_max_abs_error': float(np.max(np.abs(diff))),
                        'belief_max_abs_error': float(np.max(np.abs(bs-baseline_beliefs))),
                        'masked_action_changes': int(np.sum(selected != base_actions)),
                        'strict_observed_margin_states': sum(strict), 'states': len(h)}
        # Convert explicit Python action integers; ndarray bytes would encode int64, not one action/byte.
        action = bytes(map(int, selected)); actions[name] = action
        result[name]['actions_sha256'] = hashlib.sha256(action).hexdigest()
    return result, actions


def main():
    if len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError('one CPU affinity required')
    OUT.mkdir(mode=0o700)
    start_cpu, start_wall = time.process_time(), time.monotonic()
    summary = {'schema': 'hepta-e6-schur-absorption-result-v1', 'completed': False}
    try:
        freeze = json.loads((ROOT/'SOURCE_FREEZE.json').read_bytes())
        for name, identity in freeze['sources'].items():
            read(ROOT/name, identity)
        archive = Path(freeze['archive_root'])
        for name, identity in freeze['original_sources'].items():
            read(archive/name, identity)
        packed = read(archive/'models/e6.json.gz', freeze['model_gzip'])
        raw = gzip.decompress(packed)
        if pin(raw) != freeze['model_raw']:
            raise ValueError('raw checkpoint identity')
        model = json.loads(raw)
        canonical_parent = encoded(model)
        manifest = json.loads(read(archive/'ALL_GRAPHS_BEFORE_ACTOR.json', freeze['graph_manifest']))
        selected = freeze['selected_cases']
        original_cases = {case['name']: case for case in manifest['cases']}
        if any(original_cases[x['case']['name']] != x['case'] for x in selected):
            raise ValueError('selected input identities')
        import numpy as np
        from threadpoolctl import threadpool_info
        if np.__version__ != '2.3.5' or sys.version_info[:3] != (3, 12, 16):
            raise ValueError('frozen numerical environment')
        if any(x['num_threads'] != 1 for x in threadpool_info()):
            raise ValueError('multithreaded numerical runtime')
        wrapper_path = archive/'materials/fresh_interfaces_4304.py'
        spec = importlib.util.spec_from_file_location('schur_original_interfaces', wrapper_path)
        wrapper = importlib.util.module_from_spec(spec); spec.loader.exec_module(wrapper)
        I = wrapper.load_interfaces(np, root=archive/'materials/source_closure')
        sys.path.insert(0, str(archive/'materials/evaluator'))
        import exact_graph as graph
        import value_core as core
        W = np.asarray(model['network']['w2'], dtype=np.float64)
        if W.shape != (4, 48) or not all(row[3] == 0 for row in model['network']['w1']):
            raise ValueError('actual E6 structure/fee-column mismatch')
        cached, A = {}, []
        cpu, wall = time.process_time(), time.monotonic()
        for item in selected:
            if item['role'] != 'calibration':
                continue
            case = item['case']; cached[case['name']] = features(np, I, model, archive, case)
            A.append(cached[case['name']][1])
        A = np.concatenate(A, axis=0)
        STAGES['calibration_features'] = {'CPU_seconds': time.process_time()-cpu, 'wall_seconds': time.monotonic()-wall}
        choices, history, G, H = choose(np, A, W)
        candidates = {'parent_f64': W.copy(), 'parent_f32_roundtrip': W.astype(np.float32).astype(np.float64)}
        for size in (1, 4, 8):
            for method in ('uncompensated', 'compensated'):
                for precision in ('f64', 'f32_roundtrip'):
                    name = method+'_r%d_'%size+precision
                    w = choices[size][method]
                    candidates[name] = w.copy() if precision == 'f64' else w.astype(np.float32).astype(np.float64)
        if len(candidates) != 14:
            raise ValueError('frozen family count')
        patches = {}
        for name, w in candidates.items():
            if not np.isfinite(w).all():
                raise ValueError('finite saved weights')
            clone = copy.deepcopy(model); clone['network']['w2'] = w.tolist()
            saved = encoded({'schema':'e6-W2-replacement-v1','base_raw_sha256':pin(raw)['sha256'],
                             'w2':w.tolist(),'arithmetic':'NumPy float64'})
            reloaded = json.loads(saved); clone['network']['w2'] = reloaded['w2']
            if np.asarray(reloaded['w2'],dtype=np.float64).tobytes() != w.tobytes():
                raise AssertionError('saved patch changes weights')
            materialized_pin = pin(encoded(clone))
            clone['network']['w2'] = copy.deepcopy(model['network']['w2'])
            if encoded(clone) != canonical_parent:
                raise AssertionError('isolated clone rollback mismatch')
            patches[name] = {'patch':put('patches/'+name+'.private.json',saved,raw=True),
                             'canonical_materialized_model':materialized_pin,'rollback_matches_parent':True}
        put('SELECTION.json', {'history':history,'Gram':G.tolist(),'regularized_Gram':H.tolist(),
                               'calibration_states':len(A),'prefixes':{str(k):v['removed'] for k,v in choices.items()}})
        barrier = put('CANDIDATES_FROZEN_BEFORE_AUDIT.json', {'patches':patches, 'selection':pin((OUT/'SELECTION.json').read_bytes()),
                         'audit_features_read':0,'audit_policies_evaluated':0,'gradient_updates':0,
                         'original_canonical_model':pin(canonical_parent)})
        diagnostics, audit_rows = [], []
        for item in selected:
            case, role = item['case'], item['role']
            if role == 'calibration':
                data = cached.pop(case['name'])
            else:
                read(OUT/barrier['file'],barrier)
                data = features(np,I,model,archive,case)
            world,h,baseline_out,baseline_q,beliefs = data
            cpu,wall = time.process_time(),time.monotonic()
            local,actions = diagnose(np,I,model,case,world,h,baseline_out,baseline_q,beliefs,candidates)
            diagnostics.append({'case':case['name'],'split':case['split'],'role':role,'arms':local})
            if role == 'audit':
                row={'case':case['name'],'split':case['split'],'laws':{}}
                for law_name in ('learned','independent'):
                    source=world['raw_laws'][law_name]
                    posterior=[F(x) for x in source['posterior']]
                    law=graph.posterior_canonical(core.parse_law(source,world['states'],world['masks']),posterior)
                    COUNTS['law_parses']+=1;cache={};row['laws'][law_name]={}
                    for name,action in actions.items():
                        if action not in cache:
                            COUNTS['complete_PMF_invocations']+=1
                            pmf=graph.complete_pmf(law,posterior,action,set())
                            risk=cvar(pmf['payoff'])
                            if risk!=pmf['cvar95']:
                                raise AssertionError('independent exact CVaR differs')
                            COUNTS['complete_PMF_completions']+=1
                            cache[action]={'payoff':pmf['payoff'],'mean':pmf['mean'],'calls':pmf['calls'],'risk':risk,
                                           'J':pmf['mean']-risk/4-pmf['calls']/100}
                        else:
                            COUNTS['identical_policy_PMF_reuses']+=1
                        row['laws'][law_name][name]=cache[action]
                saved_row={'case':row['case'],'split':row['split'],'actions':{k:v.hex() for k,v in actions.items()},'laws':{}}
                for law_name,arms in row['laws'].items():
                    saved_row['laws'][law_name]={}
                    for name,metrics in arms.items():
                        saved_row['laws'][law_name][name]={k:scalar(v) for k,v in metrics.items() if k!='payoff'}
                        saved_row['laws'][law_name][name]['PMF']=[{'payoff':scalar(v),'mass':scalar(m)} for v,m in sorted(metrics['payoff'].items())]
                put('audit/'+case['name']+'.private.json.gz',saved_row)
                audit_rows.append(row)
            STAGES[case['name']+'_'+role+'_diagnosis_and_PMF']={'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
            put('diagnostics/'+case['name']+'.json',diagnostics[-1])
            progress('case_complete',case=case['name'],role=role)
        aggregates={}
        for split in ('iid','ood'):
            rows=[x for x in audit_rows if x['split']==split]
            if len(rows)!=8:raise AssertionError('complete fixed audit split')
            aggregates[split]={}
            for law_name in ('learned','independent'):
                aggregates[split][law_name]={}
                for name in candidates:
                    pmf=defaultdict(F);mean=calls=F(0)
                    for row in rows:
                        metrics=row['laws'][law_name][name]
                        mean+=metrics['mean']/len(rows);calls+=metrics['calls']/len(rows)
                        for payoff,mass in metrics['payoff'].items():pmf[payoff]+=mass/len(rows)
                    if sum(pmf.values(),F(0))!=1:raise AssertionError('pooled unit PMF')
                    risk=cvar(pmf);ndu=mean-risk/4-calls/100
                    aggregates[split][law_name][name]={'mean':mean,'calls':calls,'risk':risk,'J':ndu}
        aggregate_public={}
        for split,laws in aggregates.items():
            aggregate_public[split]={}
            for law_name,arms in laws.items():
                aggregate_public[split][law_name]={}
                base=arms['parent_f64']
                for name,m in arms.items():
                    delta={k:m[k]-base[k] for k in m}
                    aggregate_public[split][law_name][name]={'metrics':{k:compact_scalar(v) for k,v in m.items()},
                        'deltas_vs_parent':{k:compact_scalar(v) for k,v in delta.items()},
                        'empirical_nonregression':delta['mean']>=0 and delta['risk']<=0 and delta['calls']<=0 and delta['J']>=0}
        put('EXACT_AGGREGATES.private.json.gz',{s:{l:{a:{k:scalar(v) for k,v in m.items()} for a,m in arms.items()} for l,arms in laws.items()} for s,laws in aggregates.items()})
        put('AGGREGATES.json',aggregate_public)
        if read(archive/'models/e6.json.gz',freeze['model_gzip'])!=packed:
            raise AssertionError('original checkpoint changed')
        summary.update(completed=True,candidate_count=12,parents=2,calibration_worlds=16,audit_worlds=16,
                       calibration_states=len(A),audit_states=sum(x['arms']['parent_f64']['states'] for x in diagnostics if x['role']=='audit'),
                       outputs_fixed_before_audit=True,original_checkpoint_unchanged=True,
                       native_calls=0,gradient_updates=0,new_worlds=0,new_entropy_calls=0,
                       new_behavior_injection=False,fee_representation_repaired=False,original_terminal_decoder_unchanged=True,
                       all_candidates_preserved=True,production_adoption=False)
    except BaseException as error:
        summary.update(completed=False,error_type=type(error).__name__,error=str(error)[:1500])
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        summary.update(counts=dict(COUNTS),stages=STAGES,CPU_seconds=time.process_time()-start_cpu,
                       wall_seconds=time.monotonic()-start_wall,max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       output_bytes_before_summary=WRITTEN,physical_compute_price=None,full_research_cost_known=False)
        put('RESULT.json',summary)
    print(json.dumps({k:summary[k] for k in ('completed','CPU_seconds','wall_seconds','counts')},sort_keys=True))
    return 0 if summary['completed'] else 1


def interrupted(*unused):
    raise TimeoutError('fixed local Schur study budget')


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(150,160));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    signal.signal(signal.SIGXCPU,interrupted);signal.signal(signal.SIGALRM,interrupted);signal.alarm(190)
    sys.exit(main())
