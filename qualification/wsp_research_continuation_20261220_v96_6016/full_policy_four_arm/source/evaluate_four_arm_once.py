"""Frozen parent/Q147/B49/joint full Actor and exact complete-PMF audit."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key] = '1'
import copy
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
from collections import Counter, defaultdict
from fractions import Fraction as F

CPU, WALL = time.process_time(), time.monotonic()
ORDER = ('parent', 'b', 'q', 'qb')
ADAM = 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'
Q_PRIOR = 'target012_quantization_guard_RN32'
assert len(sys.argv) == 3
cfgpath = Path(sys.argv[1])
cfgraw = cfgpath.read_bytes()
assert len(cfgraw) < 1048576 and hashlib.sha256(cfgraw).hexdigest() == sys.argv[2]
cfg = json.loads(cfgraw)
assert cfg['schema'] == 'wsp-fixed-four-arm-full-policy-v96-v1'
SOURCE = Path(__file__).resolve().parent
assert str(SOURCE) == cfg['source_root']
for name, identity in cfg['code_files'].items():
    path = SOURCE/name
    assert not path.is_symlink() and path.stat().st_nlink == 1
    raw = path.read_bytes()
    assert len(raw) == identity['bytes'] and hashlib.sha256(raw).hexdigest() == identity['sha256']
sys.path.insert(0, str(SOURCE))
import frozen_precision_v91 as p
import repair_common_v1 as c
import numeric_profile as numeric


def initialize():
    os.umask(0o077)
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (90, 91))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def expire(*unused):
        raise TimeoutError('fixed four-arm process budget')
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    signal.alarm(120)
    sys.set_int_max_str_digits(0)
    p.OUT = SOURCE/'evaluation'
    p.need(str(p.OUT) == cfg['output_root'], 'fixed isolated output')
    p.OUT.mkdir(mode=0o700)
    import numpy as np
    import scipy
    p.need(sys.version == cfg['runtime']['python'] and np.__version__ == cfg['runtime']['numpy']
           and scipy.__version__ == cfg['runtime']['scipy'], 'same original runtime')
    return np


def phase_budget(counts):
    p.need(time.process_time() < 82 and time.monotonic()-WALL < 110, 'reserved finalization budget')
    p.need(counts['Actor_started'] <= 307936 and counts['PMF_started'] <= 1416,
           'predeclared science counts')


def pmf_value(pmf, core):
    p.need(1 <= pmf['calls'] <= 7 and pmf['calls'] == pmf['continuation']+1, 'complete PMF calls')
    value = {'value':str(pmf['mean']), 'calls':str(pmf['calls']), 'cvar95':str(pmf['cvar95']),
             'pmf':[{'payoff':str(v), 'mass':str(m)} for v,m in sorted(pmf['payoff'].items())]}
    return p.summary_pmf(value, core)


def same_pmf(a, b):
    return all(F(a[k]) == F(b[k]) for k in ('value','calls','cvar95')) and \
        {F(x['payoff']):F(x['mass']) for x in a['pmf']} == {F(x['payoff']):F(x['mass']) for x in b['pmf']}


def affine_delta(x, y):
    return {'constant_mean':p.scalar(x['mean']-y['mean']),
            'kappa_coefficient':p.scalar(y['pooled_CVaR95_loss']-x['pooled_CVaR95_loss']),
            'call_cost_coefficient':p.scalar(y['calls']-x['calls'])}


def statistics(rows):
    answer = {}
    names = (*ORDER, 'adam')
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
        comparisons = {}
        for name in ('q','b','qb'):
            comparisons[name] = {}
            for base in ('parent','adam'):
                delta = [F(v['value'])-F(b['value']) for v,b in zip(values[name], values[base])]
                risk = [F(v['cvar95'])-F(b['cvar95']) for v,b in zip(values[name], values[base])]
                comparisons[name][base] = {'NDU_difference':affine_delta(exact[name], exact[base]),
                    'positive_mean_roots':sum(v>0 for v in delta), 'negative_mean_roots':sum(v<0 for v in delta),
                    'zero_mean_roots':sum(v==0 for v in delta), 'worst_root_mean_delta':p.scalar(min(delta)),
                    'roots_with_CVaR95_increase':sum(v>0 for v in risk),
                    'maximum_per_world_CVaR95_increase':p.scalar(max(risk)),
                    'mean_per_world_CVaR95_delta':p.mean_bounds(risk)}
        interaction = {key:exact['qb'][key]-exact['q'][key]-exact['b'][key]+exact['parent'][key]
                       for key in ('mean','calls','pooled_CVaR95_loss')}
        answer[law] = {'endpoints':{name:{k:p.scalar(v) for k,v in vals.items()} for name,vals in exact.items()},
            'comparisons':comparisons,
            'joint_interaction':{k:p.scalar(v) for k,v in interaction.items()},
            'NDU_joint_interaction':{'constant_mean':p.scalar(interaction['mean']),
                'kappa_coefficient':p.scalar(-interaction['pooled_CVaR95_loss']),
                'call_cost_coefficient':p.scalar(-interaction['calls'])}}
    return answer


def finalize(result, counts):
    try:
        for path, entry in p.READS.items():
            p.need(list(p.token(Path(path).lstat())) == entry['stat_token'], 'final read identity')
        result['all_observed_inputs_unchanged'] = True
    except BaseException as error:
        result.update(completed=False, final_input_error=repr(error))
    result.update(counts=dict(counts), io_counts=dict(p.COUNTS),
        CPU_seconds=time.process_time()-CPU, whole_process_CPU_seconds=time.process_time(),
        wall_seconds=time.monotonic()-WALL, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result['input_reads'] = p.save('INPUT_READS.json', p.READS)
    result['artifacts_before_result'] = p.OUTPUTS.copy()
    within = lambda: time.process_time() <= 90 and time.monotonic()-WALL <= 120
    if not within():
        result.update(completed=False, finalization_budget_exceeded=True)
    rr = p.save('RESULT.json', result)
    final = {'schema':'wsp-four-arm-required-finalization-v96-v1', 'result':rr,
        'completed':bool(result['completed'] and within()), 'science_after_RESULT':False,
        'whole_process_CPU_seconds':time.process_time(), 'wall_seconds_from_program_start':time.monotonic()-WALL,
        'CPU_limit_seconds':90, 'wall_limit_seconds':120}
    p.save('FINALIZATION.json', final)
    if not within():
        result['completed'] = False
        p.save('LATE_FINALIZATION_FAILURE.json', {'completed':False, 'reason':'final receipt exceeded original budget'})
        raise SystemExit(2)
    signal.alarm(0)
    print(json.dumps({k:result.get(k) for k in ('completed','classification','error','counts','CPU_seconds','wall_seconds')},
                     sort_keys=True), flush=True)


def main():
    np = initialize()
    counts = Counter()
    result = {'schema':'wsp-fixed-four-arm-full-policy-result-v96-v1', 'completed':False,
        'classification':'UNRESOLVED', 'configuration_sha256':sys.argv[2],
        'new_worlds':0, 'neural_gradient_steps':0, 'solver_calls':0, 'production_writes':0,
        'independent_confirmation':False, 'information_or_CPU_matched_Adam_comparison':False,
        'scope':'original177 development worlds; fixed four readout endpoints; original full F64 Actor'}
    try:
        p.save('CONFIGURATION.json', p.read(cfgpath, p.pin(cfgraw)), True)
        for name, identity in cfg['code_files'].items():
            p.save('source/'+name, p.read(SOURCE/name, identity), True)
        original_profile = p.load(SOURCE/'inputs/ORIGINAL_NUMERIC_PROFILE.json', cfg['numeric_profile'])
        before = numeric.profile(np)
        p.need(before == original_profile, 'original full numerical producer profile')
        p.save('NUMERIC_PROFILE_BEFORE.json', before)
        d,a = c.dataset(cfg,np)
        parent,parent_raw,manifest = c.parent(cfg,np)
        models, norm2 = {}, {}
        for name in ORDER:
            entry = cfg['models'][name]
            model = p.load(SOURCE/'inputs'/entry['file'],entry)
            p.network_values(model,np)
            p.need(p.pin(p.encoded(model)) == entry['canonical_JSON'], 'full canonical model identity')
            head = np.r_[np.asarray(model['network']['w2'],dtype='<f8').ravel(),
                         np.asarray(model['network']['b2'],dtype='<f8')]
            p.need(p.pin(head.tobytes()) == entry['head_words'], 'same original four-arm head bytes')
            restored = copy.deepcopy(model)
            restored['network']['w2'] = parent['network']['w2']
            restored['network']['b2'] = parent['network']['b2']
            p.need(p.encoded(restored) == p.encoded(parent), 'all non-head fields and complete inverse')
            ph = np.r_[np.asarray(parent['network']['w2'],dtype='<f8').ravel(), np.asarray(parent['network']['b2'],dtype='<f8')]
            norm2[name] = sum(((F(float(x))-F(float(y)))**2 for x,y in zip(head,ph)),F(0))
            p.need(str(norm2[name]) == cfg['head_norm2'][name], 'same original head norm')
            p.need(all(norm2[name] <= F(r) for r in cfg['original_squared_radii']), 'original parent-centered radii')
            models[name] = model
        p.need(p.pin(parent_raw) == {k:cfg['models']['parent'][k] for k in ('bytes','sha256')}, 'original parent gzip')
        mr,dr,ar,qr = map(Path,(cfg['materials_root'],cfg['dataset_root'],cfg['original_run_root'],cfg['q_prior_root']))
        for name,identity in manifest.items():
            if name.startswith(('source_closure/','evaluator/')) or name == 'fresh_interfaces_4304.py':
                p.read(mr/name,identity)
        wrapper = p.module(mr/'fresh_interfaces_4304.py','v96_original_interfaces')
        I = wrapper.load_interfaces(np,root=mr/'source_closure')
        sys.path.insert(0,str(mr/'evaluator'))
        import value_core as core
        import exact_graph as graph
        qprior = p.load(qr/'RESULT.json',cfg['q_prior_result'])
        qfinal = p.load(qr/'FINALIZATION.json',cfg['q_prior_finalization'])
        p.need(qprior['completed'] and qfinal['completed'] and not qfinal['science_after_RESULT']
               and not (qr/'LATE_FINALIZATION_FAILURE.json').exists(), 'completed original Q replay')
        p.need({k:qfinal['result'][k] for k in ('bytes','sha256')} == cfg['q_prior_result'], 'original Q final binding')
        qold_actions = p.read(qr/qprior['actual_actions']['file'],qprior['actual_actions'])
        qold_scores = p.read(qr/qprior['actual_scores']['file'],qprior['actual_scores'])
        actors = {name:I.Actor(models[name]) for name in ORDER}
        actions = {name:bytearray() for name in ORDER}
        scores = {name:np.empty((76984,6),dtype='<f8') for name in ORDER}
        contingency = Counter()
        for case in d['cases']:
            phase_budget(counts)
            world = p.load(dr/case['world']['file'],case['world'])
            start,n = case['start'],case['states']
            p.need(start == len(actions['parent']) and len(world['states']) == n, 'original state order')
            p.need(np.array_equal(np.asarray(world['masks'],dtype=bool),a['masks'][start:start+n]), 'original legal masks')
            for i,state in enumerate(world['states']):
                ix = start+i
                for name in ORDER:
                    counts['Actor_started'] += 1
                    q = np.asarray(actors[name].predict(world['public'],state)['q'],dtype='<f8')
                    counts['Actor_completed'] += 1
                    p.need(q.shape == (6,) and np.isfinite(q).all(), 'finite six-channel original output')
                    scores[name][ix] = q
                    actions[name].append(int(np.argmax(np.where(a['masks'][ix],q,-np.inf))))
                p.need(actions['parent'][-1] == int(a['actions'][ix]), 'parent full action replay')
                p.need(scores['parent'][ix,:4].tobytes() == scores['b'][ix,:4].tobytes()
                       and scores['q'][ix,:4].tobytes() == scores['qb'][ix,:4].tobytes(), 'orthogonal continuation scores')
                p.need(scores['parent'][ix,4:].tobytes() == scores['q'][ix,4:].tobytes()
                       and scores['b'][ix,4:].tobytes() == scores['qb'][ix,4:].tobytes(), 'orthogonal terminal scores')
                counts['represent_started'] += 1
                mass,bank,pub = actors['parent'].represent(world['public'],state)
                counts['represent_completed'] += 1
                counts['hidden_started'] += 1
                h = np.tanh(actors['parent'].network['w1']@np.r_[pub,mass,bank]+actors['parent'].network['b1'])
                counts['hidden_completed'] += 1
                p.need(h.astype('<f8').tobytes() == a['H'][ix,:48].astype('<f8').tobytes(), 'original full hidden words')
                contingency[tuple(actions[name][-1] for name in ('parent','q','b','qb'))] += 1
        p.need(counts['Actor_completed'] == 307936 and counts['hidden_completed'] == 76984, 'complete fixed Actor workload')
        p.need(bytes(actions['q']) == qold_actions and scores['q'].tobytes() == qold_scores, 'full Q byte replay')
        result['head_norm2_exact'] = {name:str(x) for name,x in norm2.items()}
        result['action_contingency_parent_q_b_qb'] = [{'actions':list(k),'count':v} for k,v in sorted(contingency.items())]
        result['changed_actions_from_parent'] = {name:sum(x!=y for x,y in zip(actions[name],actions['parent'])) for name in ORDER}
        result['all_parent_actions_and_original_Q_bytes_reproduced'] = True
        result['all_hidden48_and_orthogonal_score_channels_equal'] = True
        result['actual_BAD_counts'] = {name:{law:int(mask[np.arange(76984),np.frombuffer(bytes(actions[name]),dtype='u1')].sum())
                                         for law,mask in a['bad'].items()} for name in ORDER}
        counts['BAD_classifications'] = 76984*4*2
        result['actions'],result['scores'] = {},{}
        for name in ORDER:
            result['actions'][name] = p.save('actions/'+name+'.u8',bytes(actions[name]),True)
            raw = scores[name].tobytes()
            result['scores'][name] = {'uncompressed':p.pin(raw),'artifact':p.save('scores/'+name+'.f64le.gz',raw,True)}
        barrier = p.load(ar/cfg['evaluation_complete']['file'],cfg['evaluation_complete'])
        p.need(barrier['all_batches_complete'] and barrier['worlds'] == 177,'all original comparisons complete')
        prior_rows = {Path(e['file']).name.removesuffix('.json.gz'):e for e in barrier['records']}
        rows = []
        for case in d['cases']:
            phase_budget(counts)
            world = p.load(dr/case['world']['file'],case['world'])
            old = p.load(ar/prior_rows[case['name']]['file'],prior_rows[case['name']])
            qname = 'worlds/'+case['name']+'.json.gz'
            qold = p.load(qr/qname,qprior['artifacts_before_result'][qname])
            start,n = case['start'],case['states']
            row = {'name':case['name'],'split':case['split'],'states':n,'laws':{}}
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
                    p.need(F(vals[name]['value']) <= F(old['laws'][lawname][upper]['value']), 'same-law mean DP bound')
                oldparent = p.summary_pmf(old['laws'][lawname]['e6'],core)
                oldq = p.summary_pmf(qold['laws'][lawname][Q_PRIOR],core)
                p.need(same_pmf(vals['parent'],oldparent) and same_pmf(vals['q'],oldq), 'full parent and Q PMF replay')
                vals['adam'] = p.summary_pmf(old['laws'][lawname][ADAM],core)
                counts['saved_PMFs_validated'] += 3
                row['laws'][lawname] = vals
            rows.append(row)
            p.save('worlds/'+case['name']+'.json.gz',row)
        p.need(len(rows) == 177 and counts['PMF_completed'] == 1416,'complete fixed four-arm PMFs')
        phase_budget(counts)
        stats = statistics(rows)
        result['statistics'] = p.save('ALL_COMPARISONS.json.gz',stats)
        result['comparison_display'] = {law:{name:{k:v['display'] for k,v in vals.items()}
            for name,vals in content['endpoints'].items()} for law,content in stats.items()}
        result['NDU_joint_interaction_display'] = {law:{k:v['display'] for k,v in content['NDU_joint_interaction'].items()}
                                                   for law,content in stats.items()}
        after = numeric.profile(np)
        p.save('NUMERIC_PROFILE_AFTER.json',after)
        p.need(after == before, 'whole numerical profile unchanged')
        result['runtime_hash_bytes_completed'] = numeric.HASH_BYTES_COMPLETED
        result['runtime_hash_bytes_precharged'] = numeric.HASH_BYTES_CHARGED
        result['completed'] = True
        result['classification'] = 'COMPLETE_FOUR_ARM_DEVELOPMENT_AUDIT'
        result['production_adoption'] = False
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),completed=False)
    finally:
        finalize(result,counts)
    return 0 if result['completed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
