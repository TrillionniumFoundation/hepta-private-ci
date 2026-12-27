"""Actual Actor and full payoff distributions for the single eligible endpoint."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key] = '1'
import copy
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
from collections import Counter,defaultdict
from fractions import Fraction as F

CPU,WALL = time.process_time(),time.monotonic()
assert len(sys.argv) == 3
cfgraw = Path(sys.argv[1]).read_bytes()
assert len(cfgraw) < 1048576 and hashlib.sha256(cfgraw).hexdigest() == sys.argv[2]
cfg = json.loads(cfgraw)
assert cfg['schema'] == 'wsp-rn32-margin-single-target-v1'
source_root = Path(__file__).resolve().parent
for name,identity in cfg['code_files'].items():
    q = source_root/name
    assert not q.is_symlink() and q.stat().st_nlink == 1
    raw = q.read_bytes()
    assert len(raw) == identity['bytes'] and hashlib.sha256(raw).hexdigest() == identity['sha256']
sys.path.insert(0,str(source_root))
import repair_common_v1 as c
import frozen_precision_v91 as p

NEW = 'target012_quantization_guard_RN32'
RAW_RN = 'target012_q147_RN32_read_f64'
ADAM = 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'


def statistics(rows,names):
    result = {}
    for law in ('learned','independent'):
        exact,values = {},{}
        for name in names:
            vals = [r['laws'][law][name] for r in rows]
            values[name] = vals
            pool = defaultdict(F)
            for value in vals:
                for atom in value['pmf']:
                    pool[F(atom['payoff'])] += F(atom['mass'])/177
            p.need(sum(pool.values(),F(0)) == 1,'pooled unit mass')
            exact[name] = {
                'mean':sum((F(v['value']) for v in vals),F(0))/177,
                'calls':sum((F(v['calls']) for v in vals),F(0))/177,
                'pooled_CVaR95_loss':p.pooled_tail(pool),
            }
        answer = {name:{k:p.scalar(v) for k,v in data.items()} for name,data in exact.items()}
        comparisons = {}
        for base in ('e6','target_012',RAW_RN,ADAM):
            delta = [F(v['value'])-F(b['value']) for v,b in zip(values[NEW],values[base])]
            risk_delta = [F(v['cvar95'])-F(b['cvar95']) for v,b in zip(values[NEW],values[base])]
            comparisons[base] = {
                'mean_delta':p.scalar(exact[NEW]['mean']-exact[base]['mean']),
                'calls_delta':p.scalar(exact[NEW]['calls']-exact[base]['calls']),
                'pooled_CVaR95_loss_delta':p.scalar(exact[NEW]['pooled_CVaR95_loss']-exact[base]['pooled_CVaR95_loss']),
                'positive_mean_roots':sum(v>0 for v in delta),
                'negative_mean_roots':sum(v<0 for v in delta),
                'zero_mean_roots':sum(v==0 for v in delta),
                'worst_root_mean_delta':p.scalar(min(delta)),
                'roots_with_CVaR95_increase':sum(v>0 for v in risk_delta),
                'maximum_per_world_CVaR95_increase':p.scalar(max(risk_delta)),
                'mean_per_world_CVaR95_delta':p.mean_bounds(risk_delta),
            }
        quality = exact[NEW]['mean'] > exact['e6']['mean'] and exact[NEW]['calls'] <= exact['e6']['calls'] \
            and exact[NEW]['pooled_CVaR95_loss'] <= exact['e6']['pooled_CVaR95_loss']
        result[law] = {'endpoints':answer,'new_candidate_comparisons':comparisons,'quality_gate_vs_E6':bool(quality)}
    return result


def main():
    np = c.initialize(cfg,'evaluation',90,120)
    counts = Counter()
    result = {'schema':'wsp-rn32-margin-actual-end-to-end-v1','completed':False,'eligible':False,
              'classification':'UNRESOLVED','configuration_sha256':sys.argv[2],
              'new_worlds':0,'confirmation_worlds_read':0,'neural_gradient_steps':0,'solver_calls':0,
              'production_writes':0,'information_matched_Adam_comparison':False,
              'scope':'same original177; Q147 RN32 storage, original F64 Actor arithmetic'}
    try:
        p.save('CONFIGURATION.json',cfgraw,True)
        for name,identity in cfg['code_files'].items():
            p.save('source/'+name,p.read(source_root/name,identity),True)
        sr = Path(cfg['output_root'])/'solve'
        solve = p.load(sr/'RESULT.json',cfg['solve_result'])
        final = p.load(sr/'FINALIZATION.json',cfg['solve_finalization'])
        p.need(final['completed'] and final['eligible'] and final['science_after_RESULT'] is False
               and {k:final['result'][k] for k in ('bytes','sha256')} == cfg['solve_result'], 'complete within-budget solve receipt')
        p.need(not (sr/'LATE_FINALIZATION_FAILURE.json').exists(), 'no late budget failure')
        p.need(final['whole_process_CPU_seconds'] <= 20 and final['wall_seconds_from_program_start'] <= 30, 'original solve process budget')
        p.need(solve['completed'] and solve['eligible'] and solve['classification'] == 'PENDING_ACTUAL_ACTOR_PMF', 'only eligible unique solve')
        p.need(solve['configuration_sha256'] == cfg['solve_configuration_sha256'],'same frozen solve configuration')
        d,a = c.dataset(cfg,np)
        parent,parent_raw,manifest = c.parent(cfg,np)
        endpoint = solve['endpoint']
        candidate = p.load(sr/endpoint['RN32_read_F64_model']['file'],endpoint['RN32_read_F64_model'])
        p.need(p.pin(parent_raw) == {k:endpoint['parent_original'][k] for k in ('bytes','sha256')},'exact parent artifact')
        theta = np.column_stack((np.asarray(candidate['network']['w2'],dtype='<f8')[:3],np.asarray(candidate['network']['b2'],dtype='<f8')[:3]))
        norm2 = sum(((F(float(x))-F(float(y)))**2 for x,y in zip(theta.flat,a['theta0'].flat)),F(0))
        p.need(norm2 == F(endpoint['actual_parent_center_norm_squared_exact']) and norm2 <= F(cfg['radius_exact'])**2,'independent actual parent norm')
        restored = copy.deepcopy(candidate)
        restored['network']['w2'][:3] = parent['network']['w2'][:3]
        restored['network']['b2'][:3] = parent['network']['b2'][:3]
        p.need(p.encoded(restored) == p.encoded(parent),'all protected fields and complete inverse')
        cached = p.read(sr/endpoint['cached_actions']['file'],endpoint['cached_actions'])
        cached_scores = np.frombuffer(p.read(sr/endpoint['cached_scores']['file'],endpoint['cached_scores']),dtype='<f8').reshape(76984,6)
        mr,dr,ar = map(Path,(cfg['materials_root'],cfg['dataset_root'],cfg['original_run_root']))
        for name,identity in manifest.items():
            if name.startswith(('source_closure/','evaluator/')) or name == 'fresh_interfaces_4304.py':
                p.read(mr/name,identity)
        wrapper = p.module(mr/'fresh_interfaces_4304.py','v92_original_interfaces')
        I = wrapper.load_interfaces(np,root=mr/'source_closure')
        sys.path.insert(0,str(mr/'evaluator'))
        import value_core as core
        import exact_graph as graph
        actors = {'e6':I.Actor(parent),NEW:I.Actor(candidate)}
        actions = {name:bytearray() for name in actors}
        actual_scores = np.empty((76984,6),dtype='<f8')
        maximum_cached_score_delta = 0.
        for case in d['cases']:
            p.need(time.monotonic()-WALL < 110,'reserved evaluation finalization wall')
            world = p.load(dr/case['world']['file'],case['world'])
            start,n = case['start'],case['states']
            p.need(start == len(actions[NEW]) and len(world['states']) == n,'fixed state order')
            for i,state in enumerate(world['states']):
                ix = start+i
                mask = a['masks'][ix]
                for name,actor in actors.items():
                    q = np.asarray(actor.predict(world['public'],state)['q'],dtype='<f8')
                    counts['actual_full_Actor_predict_calls'] += 1
                    p.need(q.shape == (6,) and np.isfinite(q).all(),'finite actual six-action scores')
                    chosen = int(np.argmax(np.where(mask,q,-np.inf)))
                    actions[name].append(chosen)
                    if name == 'e6':
                        p.need(chosen == int(a['actions'][ix]),'original parent replay')
                    else:
                        p.need(chosen == cached[ix],'actual candidate action matches cached qualification')
                        actual_scores[ix] = q
                        maximum_cached_score_delta = max(maximum_cached_score_delta,float(np.max(np.abs(q[mask]-cached_scores[ix,mask]))))
                actor = actors['e6']
                mass,bank,pub = actor.represent(world['public'],state)
                h = np.tanh(actor.network['w1']@np.r_[pub,mass,bank]+actor.network['b1'])
                counts['extra_original_represent_calls'] += 1
                counts['extra_original_hidden_calls'] += 1
                p.need(h.astype('<f8').tobytes() == a['H'][ix,:48].astype('<f8').tobytes(),'all original hidden words match actual representation')
        p.need(counts['actual_full_Actor_predict_calls'] == 153968 and counts['extra_original_hidden_calls'] == 76984,'complete fixed actual workload')
        selected = np.frombuffer(bytes(actions[NEW]),dtype='u1')
        bad = {law:int(mask[np.arange(76984),selected].sum()) for law,mask in a['bad'].items()}
        counts['actual_BAD_classifications'] = 153968
        root_margin = min(float(actual_scores[12195,5]-actual_scores[12195,j]) for j in np.flatnonzero(a['masks'][12195]) if j != 5)
        actual_safe = not any(bad.values()) and selected[12195] == 5 and root_margin >= float(F(cfg['epsilon_exact']))
        result['actual_gate'] = {'all_parent_actions_match_original':True,'all_candidate_actions_match_cached':True,
            'all76984_hidden48_word_arrays_match':True,'root_action':int(selected[12195]),'root_margin':root_margin,
            'BAD_counts':bad,'parent_center_norm_squared_exact':str(norm2),'within_radius':True,
            'maximum_absolute_legal_cached_score_delta':maximum_cached_score_delta,'passed':bool(actual_safe)}
        result['actual_actions'] = p.save('ACTUAL_CANDIDATE_ACTIONS.u8',bytes(actions[NEW]),True)
        result['actual_scores'] = p.save('ACTUAL_CANDIDATE_SCORES.f64le',actual_scores.tobytes(),True)
        if not actual_safe:
            result.update(completed=True,classification='ACTUAL_GATE_FAILED',termination_reason='no_PMF_after_failed_gate')
            return 0
        barrier = p.load(ar/cfg['evaluation_complete']['file'],cfg['evaluation_complete'])
        p.need(barrier['all_batches_complete'] and barrier['worlds'] == 177,'original comparisons complete')
        prior_rows = {Path(e['file']).name.removesuffix('.json.gz'):e for e in barrier['records']}
        pr = Path(cfg['precision_output_root'])
        precision = p.load(pr/'RESULT.json',cfg['precision_result'])
        p.need(precision['completed'] and precision['baseline_replay_passed'],'completed storage negative control')
        baselines = cfg['comparison_baselines']
        p.need(baselines == ['e6','r3',ADAM,'direct_anchor_occupancy_r0.0001_a0.25','C_own','target_012'],'fixed comparison set')
        names = [*baselines,RAW_RN,NEW]
        rows = []
        for case in d['cases']:
            p.need(time.monotonic()-WALL < 110,'reserved PMF finalization wall')
            world = p.load(dr/case['world']['file'],case['world'])
            saved = p.load(ar/prior_rows[case['name']]['file'],prior_rows[case['name']])
            prior_path = 'worlds/'+case['name']+'.json.gz'
            rounded = p.load(pr/prior_path,precision['artifacts_before_result'][prior_path])
            start,n = case['start'],case['states']
            aa = bytes(actions[NEW][start:start+n])
            row = {'name':case['name'],'split':case['split'],'states':n,'candidate_actions':p.pin(aa),'laws':{}}
            for lawname in ('learned','independent'):
                rawlaw = world['raw_laws'][lawname]
                posterior = [F(x) for x in rawlaw['posterior']]
                law = graph.posterior_canonical(core.parse_law(rawlaw,world['states'],world['masks']),posterior)
                counts['original_law_parses'] += 1
                pmf = graph.complete_pmf(law,posterior,aa,set(),bucket_cap=10000)
                counts['new_complete_PMFs'] += 1
                p.need(1 <= pmf['calls'] <= 7 and pmf['calls'] == pmf['continuation']+1,'complete PMF calls')
                new = {'value':str(pmf['mean']),'calls':str(pmf['calls']),'cvar95':str(pmf['cvar95']),
                       'pmf':[{'payoff':str(v),'mass':str(m)} for v,m in sorted(pmf['payoff'].items())]}
                vals = {name:p.summary_pmf(saved['laws'][lawname][name],core) for name in baselines}
                vals[RAW_RN] = p.summary_pmf(rounded['laws'][lawname][RAW_RN],core)
                vals[NEW] = p.summary_pmf(new,core)
                counts['original_PMFs_validated'] += len(baselines)+1
                p.need(F(new['value']) >= F(vals['e6']['value']),'actual all-state safe implies root mean nondecrease')
                optimum_name = 'C_own' if lawname == 'learned' else 'C_independent'
                p.need(F(new['value']) <= F(saved['laws'][lawname][optimum_name]['value']), 'same-law exact optimal-DP upper bound')
                row['laws'][lawname] = vals
            rows.append(row)
            p.save('worlds/'+case['name']+'.json.gz',row)
        p.need(len(rows) == 177 and counts['new_complete_PMFs'] == 354,'complete fixed PMF workload')
        stats = statistics(rows,names)
        result['statistics'] = p.save('ALL_COMPARISONS.json.gz',stats)
        quality = all(v['quality_gate_vs_E6'] for v in stats.values())
        result.update(completed=True,eligible=quality,
                      classification='DEVELOPMENT_QUALITY_PASSED' if quality else 'DEVELOPMENT_QUALITY_FAILED',
                      quality_by_law={k:v['quality_gate_vs_E6'] for k,v in stats.items()},
                      comparison_display={law:{name:{k:v['display'] for k,v in data.items()} for name,data in value['endpoints'].items()} for law,value in stats.items()},
                      solve_result_binding=cfg['solve_result'],candidate_model_binding=endpoint['RN32_read_F64_model'],
                      production_adoption=False,independent_confirmation=False)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),eligible=False)
    finally:
        c.finalize(result,counts,CPU,WALL)
    return 0 if result['completed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
