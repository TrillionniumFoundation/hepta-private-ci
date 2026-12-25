"""Fresh E6 and one fixed ray checkpoint on the original177 complete policy graphs."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key] = '1'
import resource
import signal
import sys
import time
CPU, WALL = time.process_time(), time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS, 0) < 15:
    os.setpriority(os.PRIO_PROCESS, 0, 15)
os.umask(0o077)


def expire(*unused):
    raise TimeoutError('fixed one-ray full-policy budget')


signal.signal(signal.SIGALRM, expire)
signal.signal(signal.SIGXCPU, expire)
signal.alarm(120)
import copy
import gzip
import hashlib
import json
from pathlib import Path
import traceback
from collections import Counter, defaultdict
from fractions import Fraction as F

ORDER = ('parent', 'ray')
HISTORICAL = ('b', 'q', 'qb', 'adam')
SOURCE = Path(__file__).resolve().parent
assert len(sys.argv) == 3 and Path(sys.argv[1]) == SOURCE/'FULL_CONFIGURATION.json'
cfgpath = Path(sys.argv[1])
cfgraw = cfgpath.read_bytes()
assert len(cfgraw) < 1048576 and hashlib.sha256(cfgraw).hexdigest() == sys.argv[2]
cfg = json.loads(cfgraw)
assert cfg['schema'] == 'wsp-fixed-ray-full-policy-v97-v1' and cfg['source_root'] == str(SOURCE)
for name, identity in cfg['code_files'].items():
    path = SOURCE/name
    assert not path.is_symlink() and path.stat().st_nlink == 1
    raw = path.read_bytes()
    assert len(raw) == identity['bytes'] and hashlib.sha256(raw).hexdigest() == identity['sha256']
sys.path.insert(0, str(SOURCE))
import frozen_precision_v91 as p
import repair_common_v1 as c
import numeric_profile as numeric
for name in ('frozen_precision_v91', 'repair_common_v1', 'numeric_profile', 'export_inputs'):
    assert Path(sys.modules[name].__file__).resolve() == SOURCE/(name+'.py')


def initialize():
    sys.set_int_max_str_digits(0)
    out = SOURCE/'evaluation'
    p.need(str(out) == cfg['output_root'], 'fixed isolated output')
    out.mkdir(mode=0o700)
    p.OUT = out
    import numpy as np
    import scipy
    p.need(sys.version == cfg['runtime']['python'] and np.__version__ == cfg['runtime']['numpy']
           and scipy.__version__ == cfg['runtime']['scipy'], 'same original runtime')
    return np


def phase_budget(counts):
    p.need(time.process_time() < 82 and time.monotonic()-WALL < 110, 'reserved finalization')
    p.need(counts['Actor_started'] <= 153968 and counts['PMF_started'] <= 708
           and counts['represent_started'] <= 76984 and counts['hidden_started'] <= 76984,
           'predeclared whole scientific call counts')


def pmf_value(pmf, core):
    p.need(1 <= pmf['calls'] <= 7 and pmf['calls'] == pmf['continuation']+1, 'complete PMF calls')
    value = {'value':str(pmf['mean']), 'calls':str(pmf['calls']), 'cvar95':str(pmf['cvar95']),
             'pmf':[{'payoff':str(v), 'mass':str(m)} for v,m in sorted(pmf['payoff'].items())]}
    return p.summary_pmf(value, core)


def same_pmf(a, b):
    return all(F(a[k]) == F(b[k]) for k in ('value','calls','cvar95')) and \
        {F(x['payoff']):F(x['mass']) for x in a['pmf']} == {F(x['payoff']):F(x['mass']) for x in b['pmf']}


def statistics(rows):
    answer, all_gates = {}, []
    names = ORDER + HISTORICAL
    first_names = {x['name'] for x in cfg['first_divergence_points']}
    p.need(len(first_names) == 5, 'fixed five negative worlds')
    for law in ('learned','independent'):
        exact, values = {}, {}
        for name in names:
            vals = [row['laws'][law][name] for row in rows]
            values[name] = vals
            pool = defaultdict(F)
            for value in vals:
                for atom in value['pmf']:
                    pool[F(atom['payoff'])] += F(atom['mass'])/177
            p.need(sum(pool.values(), F(0)) == 1, 'uniform177 pooled mass')
            exact[name] = {'mean':sum((F(v['value']) for v in vals),F(0))/177,
                           'calls':sum((F(v['calls']) for v in vals),F(0))/177,
                           'pooled_CVaR95_loss':p.pooled_tail(pool)}
        q, z = exact['ray'], exact['parent']
        gates = {'mean_strictly_greater':q['mean'] > z['mean'],
                 'mean_calls_no_greater':q['calls'] <= z['calls'],
                 'pooled_CVaR95_loss_no_greater':q['pooled_CVaR95_loss'] <= z['pooled_CVaR95_loss']}
        five = []
        for row in rows:
            if row['name'] in first_names:
                vv = row['laws'][law]
                delta = F(vv['ray']['value'])-F(vv['parent']['value'])
                five.append({'name':row['name'], 'root_mean_delta':p.scalar(delta), 'no_regression':delta >= 0})
        p.need(len(five) == 5, 'all original five root comparisons')
        gates['fixed_five_root_means_no_lower'] = all(x['no_regression'] for x in five)
        comparisons = {}
        for base in ('parent',) + HISTORICAL:
            delta = [F(v['value'])-F(b['value']) for v,b in zip(values['ray'],values[base])]
            tail = [F(v['cvar95'])-F(b['cvar95']) for v,b in zip(values['ray'],values[base])]
            comparisons[base] = {'base_is_fresh':base == 'parent',
                'NDU_difference':{'constant_mean':p.scalar(q['mean']-exact[base]['mean']),
                    'kappa_coefficient':p.scalar(exact[base]['pooled_CVaR95_loss']-q['pooled_CVaR95_loss']),
                    'call_cost_coefficient':p.scalar(exact[base]['calls']-q['calls'])},
                'positive_mean_roots':sum(v>0 for v in delta),
                'negative_mean_roots':sum(v<0 for v in delta),
                'zero_mean_roots':sum(v==0 for v in delta),
                'worst_root_mean_delta':p.scalar(min(delta)),
                'roots_with_CVaR95_increase':sum(v>0 for v in tail),
                'maximum_per_world_CVaR95_increase':p.scalar(max(tail)),
                'complete_PMFs_identical':sum(same_pmf(v,b) for v,b in zip(values['ray'],values[base]))}
        all_gates.extend(gates.values())
        answer[law] = {'endpoints':{name:{k:p.scalar(v) for k,v in vals.items()} for name,vals in exact.items()},
                       'fresh_endpoints':list(ORDER), 'retained_comparisons_only':list(HISTORICAL),
                       'quality_gates':gates, 'fixed_five_roots':five, 'comparisons':comparisons}
    return answer, all(all_gates)


def finalize(result, counts):
    try:
        for path, entry in p.READS.items():
            p.need(list(p.token(Path(path).lstat())) == entry['stat_token'], 'final read identity')
        result['all_observed_inputs_unchanged'] = True
    except BaseException as error:
        result.update(completed=False, quality_pass=False, final_input_error=repr(error))
    result.update(counts=dict(counts), io_counts=dict(p.COUNTS), CPU_seconds=time.process_time()-CPU,
                  whole_process_CPU_seconds=time.process_time(), wall_seconds=time.monotonic()-WALL,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result['input_reads'] = p.save('INPUT_READS.json', p.READS)
    result['artifacts_before_result'] = p.OUTPUTS.copy()
    within = lambda: time.process_time() < 90 and time.monotonic()-WALL < 120
    if not within():
        result.update(completed=False, quality_pass=False, finalization_budget_exceeded=True)
    rr = p.save('RESULT.json', result)
    final = dict(schema='wsp-ray-required-finalization-v97-v1', result=rr,
                 completed=bool(result['completed'] and within()),
                 quality_pass=bool(result.get('quality_pass',False) and within()), science_after_RESULT=False,
                 whole_process_CPU_seconds=time.process_time(), wall_seconds_from_program_start=time.monotonic()-WALL,
                 CPU_limit_seconds=90, wall_limit_seconds=120)
    p.save('FINALIZATION.json', final)
    fd = os.open(p.OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if not within():
        result.update(completed=False, quality_pass=False)
        p.save('LATE_FINALIZATION_FAILURE.json', dict(completed=False, reason='final receipt exceeded original budget'))
        raise SystemExit(2)
    signal.alarm(0)
    print(json.dumps({k:result.get(k) for k in
                      ('completed','classification','quality_pass','error','counts','CPU_seconds','wall_seconds')},
                     sort_keys=True), flush=True)


def main():
    counts = Counter()
    result = dict(schema='wsp-fixed-ray-full-policy-result-v97-v1', completed=False,
                  classification='UNRESOLVED', quality_pass=False, configuration_sha256=sys.argv[2],
                  new_worlds=0, neural_gradient_steps=0, solver_calls=0, production_writes=0, native_calls=0,
                  candidate_generation=0, independent_confirmation=False,
                  teacher_gate_is_separate_and_not_inferred_here=True,
                  scope='original177 development worlds; fresh E6 and one frozen F64 ray checkpoint')
    try:
        np = initialize()
        p.save('CONFIGURATION.json', p.read(cfgpath,p.pin(cfgraw)), True)
        for name, identity in cfg['code_files'].items():
            p.save('source/'+name,p.read(SOURCE/name,identity),True)
        before = numeric.profile(np)
        p.save('NUMERIC_PROFILE_BEFORE.json',before)
        profile = p.load(cfg['numeric_profile']['path'],cfg['numeric_profile'])
        p.need(before == profile, 'same original full-Actor numerical producer')
        proposal = p.load(cfg['proposal_result']['path'],cfg['proposal_result'])
        terminal = p.load(cfg['proposal_terminal']['path'],cfg['proposal_terminal'])
        p.need(proposal['analysis_complete'] and proposal['eligible_for_separately_reviewed_original_producer_check']
               and proposal['lambda_exact'] == cfg['lambda_exact'] and proposal['counts']['primary_candidates'] == 1,
               'single originally selected and stored ray')
        p.need(terminal['completed'] and not terminal['science_after_result']
               and {k:terminal['result'][k] for k in ('bytes','sha256')} == {k:cfg['proposal_result'][k] for k in ('bytes','sha256')},
               'complete proposal identity')
        d,a = c.dataset(cfg,np)
        parent,parent_raw,manifest = c.parent(cfg,np)
        models,norms = {},{}
        ph = np.r_[np.asarray(parent['network']['w2'],dtype='<f8').ravel(),np.asarray(parent['network']['b2'],dtype='<f8')]
        fixed_b = p.read(cfg['fixed_b_body']['path'],cfg['fixed_b_body'])
        for name in ORDER:
            entry = cfg['models'][name]
            model = p.load(entry['path'],entry)
            p.network_values(model,np)
            p.need(p.pin(p.encoded(model)) == entry['canonical_JSON'], 'complete canonical model identity')
            head = np.r_[np.asarray(model['network']['w2'],dtype='<f8').ravel(),np.asarray(model['network']['b2'],dtype='<f8')]
            p.need(p.pin(head.tobytes()) == entry['head_words'], 'original actual candidate head bytes')
            restored = copy.deepcopy(model)
            restored['network']['w2'],restored['network']['b2'] = parent['network']['w2'],parent['network']['b2']
            p.need(p.encoded(restored) == p.encoded(parent), 'all non-head fields and complete inverse')
            norms[name] = sum(((F(float(x))-F(float(y)))**2 for x,y in zip(head,ph)),F(0))
            p.need(str(norms[name]) == cfg['head_norm2'][name]
                   and all(norms[name] <= F(r) for r in cfg['original_squared_radii']), 'original parent-centered radius')
            if name == 'ray':
                raw = head.tobytes()
                p.need(all(raw[8*i:8*i+8] == fixed_b[8*i:8*i+8] for i in (*range(144,192),195)), 'all49 fixed B raw words')
                p.need(p.pin(raw) == proposal['head_body'] and entry['sha256'] == proposal['complete_model']['sha256'],
                       'same sole proposal checkpoint')
            models[name] = model
        p.need(p.pin(parent_raw) == {k:cfg['models']['parent'][k] for k in ('bytes','sha256')}, 'original E6 gzip')
        mr,dr,ar,oldroot = map(Path,(cfg['materials_root'],cfg['dataset_root'],cfg['original_run_root'],cfg['old_four_arm_root']))
        for name,identity in manifest.items():
            if name.startswith(('source_closure/','evaluator/')) or name == 'fresh_interfaces_4304.py':
                p.read(mr/name,identity)
        wrapper = p.module(mr/'fresh_interfaces_4304.py','ray_v97_original_interfaces')
        I = wrapper.load_interfaces(np,root=mr/'source_closure')
        sys.path.insert(0,str(mr/'evaluator'))
        import value_core as core
        import exact_graph as graph
        previous = p.load(oldroot/'RESULT.json',cfg['old_four_arm_result'])
        previous_final = p.load(oldroot/'FINALIZATION.json',cfg['old_four_arm_finalization'])
        p.need(previous['completed'] and previous_final['completed'] and not previous_final['science_after_RESULT']
               and not (oldroot/'LATE_FINALIZATION_FAILURE.json').exists(), 'completed original four-arm audit')
        p.need({k:previous_final['result'][k] for k in ('bytes','sha256')} == cfg['old_four_arm_result'], 'old result binding')
        old_scores = {}
        for name in ('parent','b'):
            entry = previous['scores'][name]
            raw = gzip.decompress(p.read(oldroot/entry['artifact']['file'],entry['artifact']))
            p.need(p.pin(raw) == entry['uncompressed'] and len(raw) == 76984*48, 'whole saved original score words')
            old_scores[name] = np.frombuffer(raw,dtype='<f8').reshape(76984,6)
        old_actions = {name:p.read(oldroot/previous['actions'][name]['file'],previous['actions'][name])
                       for name in ('parent','b','q','qb')}
        actors = {name:I.Actor(models[name]) for name in ORDER}
        actions = {name:bytearray() for name in ORDER}
        scores = {name:np.empty((76984,6),dtype='<f8') for name in ORDER}
        for case in d['cases']:
            phase_budget(counts)
            world = p.load(dr/case['world']['file'],case['world'])
            start,n = case['start'],case['states']
            p.need(start == len(actions['parent']) and len(world['states']) == n, 'original state order')
            p.need(np.array_equal(np.asarray(world['masks'],dtype=bool),a['masks'][start:start+n]), 'original legal masks')
            for i,state in enumerate(world['states']):
                ix = start+i
                p.need(a['masks'][ix].any(), 'nonempty original legal actions')
                for name in ORDER:
                    counts['Actor_started'] += 1
                    q = np.asarray(actors[name].predict(world['public'],state)['q'],dtype='<f8')
                    counts['Actor_completed'] += 1
                    p.need(q.shape == (6,) and np.isfinite(q).all(), 'finite six-channel original output')
                    scores[name][ix] = q
                    actions[name].append(int(np.argmax(np.where(a['masks'][ix],q,-np.inf))))
                p.need(actions['parent'][-1] == int(a['actions'][ix]), 'whole original parent action replay')
                counts['represent_started'] += 1
                mass,bank,pub = actors['parent'].represent(world['public'],state)
                counts['represent_completed'] += 1
                counts['hidden_started'] += 1
                h = np.tanh(actors['parent'].network['w1']@np.r_[pub,mass,bank]+actors['parent'].network['b1'])
                counts['hidden_completed'] += 1
                p.need(h.astype('<f8').tobytes() == a['H'][ix,:48].astype('<f8').tobytes(), 'whole original hidden48 words')
        p.need(counts['Actor_completed'] == 153968 and counts['hidden_completed'] == 76984,
               'complete fixed two-model Actor workload')
        p.need(bytes(actions['parent']) == old_actions['parent']
               and scores['parent'].tobytes() == old_scores['parent'].tobytes(), 'all fresh E6 words reproduce old actual')
        p.need(scores['ray'][:,4:].tobytes() == old_scores['b'][:,4:].tobytes(), 'all fixed B returned words')
        result['fresh_parent_score_and_action_replay_complete'] = True
        result['all_hidden48_and_fixed_B_score_channels_equal'] = True
        result['head_norm2_exact'] = {name:str(v) for name,v in norms.items()}
        result['changed_actions_vs_retained'] = {name:sum(x!=y for x,y in zip(actions['ray'],v)) for name,v in old_actions.items()}
        result['actual_BAD_counts'] = {name:{law:int(mask[np.arange(76984),np.frombuffer(bytes(actions[name]),dtype='u1')].sum())
                                            for law,mask in a['bad'].items()} for name in ORDER}
        counts['BAD_classifications'] = 76984*2*2
        points = []
        for point in cfg['first_divergence_points']:
            case = next(x for x in d['cases'] if x['name'] == point['name'])
            ix = point['global_index']
            p.need(case['start']+point['local_index'] == ix and 0 <= point['local_index'] < case['states'], 'fixed point identity')
            points.append(dict(point, actual_action=actions['ray'][ix], actual_scores=list(map(float,scores['ray'][ix])),
                               target_satisfied=actions['ray'][ix] == point['desired']))
        result['five_first_divergence_actions'] = points
        first_actions_ok = all(x['target_satisfied'] for x in points)
        result['actions'],result['scores'] = {},{}
        for name in ORDER:
            result['actions'][name] = p.save('actions/'+name+'.u8',bytes(actions[name]),True)
            raw = scores[name].tobytes()
            result['scores'][name] = {'uncompressed':p.pin(raw),'artifact':p.save('scores/'+name+'.f64le.gz',raw,True)}
        barrier = p.load(ar/cfg['evaluation_complete']['file'],cfg['evaluation_complete'])
        p.need(barrier['all_batches_complete'] and barrier['worlds'] == 177,'all original comparisons complete')
        oldrecords = {Path(e['file']).name.removesuffix('.json.gz'):e for e in barrier['records']}
        rows = []
        for case in d['cases']:
            phase_budget(counts)
            world = p.load(dr/case['world']['file'],case['world'])
            bound = p.load(ar/oldrecords[case['name']]['file'],oldrecords[case['name']])
            oldname = 'worlds/'+case['name']+'.json.gz'
            old = p.load(oldroot/oldname,previous['artifacts_before_result'][oldname])
            start,n = case['start'],case['states']
            row = dict(name=case['name'],split=case['split'],states=n,laws={})
            for lawname in ('learned','independent'):
                rawlaw = world['raw_laws'][lawname]
                posterior = [F(x) for x in rawlaw['posterior']]
                law = graph.posterior_canonical(core.parse_law(rawlaw,world['states'],world['masks']),posterior)
                counts['original_law_parses'] += 1
                vals = {}
                for name in ORDER:
                    counts['PMF_started'] += 1
                    pmf = graph.complete_pmf(law,posterior,bytes(actions[name][start:start+n]),set(),bucket_cap=10000)
                    counts['PMF_completed'] += 1
                    vals[name] = pmf_value(pmf,core)
                    upper = 'C_own' if lawname == 'learned' else 'C_independent'
                    p.need(F(vals[name]['value']) <= F(bound['laws'][lawname][upper]['value']), 'same-law saved DP upper bound')
                oldparent = p.summary_pmf(old['laws'][lawname]['parent'],core)
                p.need(same_pmf(vals['parent'],oldparent), 'complete fresh parent PMF replay')
                for name in HISTORICAL:
                    vals[name] = p.summary_pmf(old['laws'][lawname][name],core)
                counts['saved_PMFs_validated'] += 5
                row['laws'][lawname] = vals
            rows.append(row)
            p.save('worlds/'+case['name']+'.json.gz',row)
        p.need(len(rows) == 177 and counts['PMF_completed'] == 708, 'complete fixed fresh PMFs')
        phase_budget(counts)
        stats,global_ok = statistics(rows)
        result['statistics'] = p.save('ALL_COMPARISONS.json.gz',stats)
        result['quality_gates'] = {law:v['quality_gates'] for law,v in stats.items()}
        result['five_first_actions_gate'] = first_actions_ok
        result['comparison_display'] = {law:{name:{k:v['display'] for k,v in vals.items()}
            for name,vals in content['endpoints'].items()} for law,content in stats.items()}
        after = numeric.profile(np)
        p.save('NUMERIC_PROFILE_AFTER.json',after)
        p.need(after == before, 'whole full-Actor numerical profile unchanged')
        result['runtime_hash_bytes_completed'] = numeric.HASH_BYTES_COMPLETED
        result['runtime_hash_bytes_precharged'] = numeric.HASH_BYTES_CHARGED
        result['completed'] = True
        result['quality_pass'] = bool(global_ok and first_actions_ok)
        result['classification'] = 'COMPLETE_RAY_DEVELOPMENT_QUALITY_PASS' if result['quality_pass'] else 'COMPLETE_RAY_DEVELOPMENT_QUALITY_REJECT'
        result['production_adoption'] = False
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),completed=False,quality_pass=False)
    finally:
        if p.OUT is not None:
            finalize(result,counts)
        else:
            signal.alarm(0)
            print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result['completed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
