"""One fixed <=16-world generation or evaluation batch. Never draws or fits."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import time
START = time.monotonic()
import resource
import signal
import sys
import traceback
from pathlib import Path
from collections import defaultdict
from fractions import Fraction as F
import prospective_common as c


def generate(I, models, rows, root, counts, np, expected_worlds):
    own = I.planning['OwnTableLaw'](I.Actor(models['e6']), I.ctx)
    cases = []
    for row in rows:
        public = row['public']
        mapping = I.planning['enumerate_states'](I.ctx, public, True, 5461)
        states = sorted(mapping.values(), key=lambda state: state['tick'])
        indices = {c.encoded(state).decode().strip(): i for i, state in enumerate(states)}
        assert indices[c.encoded(I.ctx.initial(public)).decode().strip()] == 0
        masks = [I.ctx.legal(public, state) for state in states]
        laws = {}
        for name, law in (('learned', own), ('independent', I.ctx.law)):
            oracle = I.ctx.Oracle(public, law, models['e6']['confusion'])
            raw = I.law_graph(I.ctx, public, states, indices, oracle)
            laws[name] = {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in raw.items()}
            counts['graph_calls'] += 1
        world = dict(public=public, states=states, masks=masks, root=0, raw_laws=laws)
        counts['graph_states'] += len(states)
        if expected_worlds:
            assert c.encoded(world) == c.encoded(expected_worlds[row['name']])
            counts['development_world_identity_checks'] += 1
        entry = c.create(root, 'graphs/'+row['name']+'.json.gz', world)
        cases.append(dict(name=row['name'], split=row['split'], signature=row['signature'],
                          states=len(states), world=entry))
    return cases


def evaluate(I, models, cases, root, counts, np, expected_actions):
    import value_core as core
    import exact_graph as graph
    import root_eval
    actors = {name:I.Actor(model) for name, model in models.items()}
    records = []
    for case in cases:
        world = c.load(root/case['world']['file'], case['world'])
        actions = {}
        representation_belief = {}
        for name, actor in actors.items():
            values = []
            audit = []
            for state, mask in zip(world['states'], world['masks']):
                prediction = actor.predict(world['public'], state)
                audit.append([prediction[k] for k in ('belief','logit','mass','bank')])
                values.append(int(np.argmax(np.where(mask, prediction['q'], -np.inf))))
                counts['full_Actor_predict_calls'] += 1
            actions[name] = bytes(values)
            representation_belief[name] = c.pin(c.encoded(audit))
            if expected_actions:
                assert actions[name] == expected_actions[case['name']][name]
                counts['development_complete_action_checks'] += 1
        assert all(representation_belief[name] == representation_belief['e6'] for name in ('target012','adam_matched','adam_old'))
        row = dict(name=case['name'], split=case['split'], states=len(world['states']), representation_belief=representation_belief,
            actions={name:dict(hex=action.hex(), **c.pin(action)) for name, action in actions.items()}, laws={})
        laws, posteriors, optimum, optimal_actions = {}, {}, {}, {}
        for law_name in ('learned','independent'):
            raw = world['raw_laws'][law_name]
            posteriors[law_name] = [F(x) for x in raw['posterior']]
            laws[law_name] = graph.posterior_canonical(core.parse_law(raw, world['states'], world['masks']), posteriors[law_name])
            optimal_actions[law_name], details = graph.max_dp(laws[law_name])
            optimum[law_name] = F(details['values'][0])
            counts['optimal_DPs'] += 1
        for law_name in ('learned','independent'):
            law = laws[law_name]
            parent_values, _, _, _ = core.evaluate_policy(law, actions['e6'], set())
            counts['parent_full_DPs'] += 1
            candidates = dict(actions, C_own=optimal_actions['learned'])
            if law_name == 'independent':
                candidates['C_independent'] = optimal_actions[law_name]
            cache = {}
            row['laws'][law_name] = {}
            for name, action in candidates.items():
                if action in cache:
                    summary = cache[action]
                    counts['complete_policy_reuses'] += 1
                else:
                    summary = root_eval.evaluate(law, action, actions['e6'], parent_values, counts, core.bounded)
                    pmf = graph.complete_pmf(law, posteriors[law_name], action, set())
                    assert F(summary['value']) == pmf['mean'] <= optimum[law_name]
                    assert F(summary['calls']) == pmf['calls'] == pmf['continuation']+1
                    assert -3 <= pmf['mean'] <= 1 and 1 <= pmf['calls'] <= 7
                    assert all(-3 <= value <= 1 for value in pmf['payoff'])
                    summary = dict(summary, cvar95=str(pmf['cvar95']), fees=str(pmf['fees']), completion=str(pmf['terminal_certificate_calls']),
                        pmf=[dict(payoff=str(v), mass=str(m)) for v,m in sorted(pmf['payoff'].items())])
                    cache[action] = summary
                    counts['binary_PMFs'] += 1
                row['laws'][law_name][name] = summary
        records.append(c.create(root, 'evaluation/'+case['name']+'.json.gz', row))
    return records


def main():
    c.limits()
    job = c.load(Path(sys.argv[1]))
    protocol_path = Path(job['protocol']['file'])
    p = c.load(protocol_path, job['protocol'])
    assert p['schema'] == 'hepta-neuron-confirmation1024-v1'
    root = Path(p['output_root']).resolve()
    assert root.is_dir() and job['phase'] in ('generation','evaluation')
    assert 1 <= len(job['items']) <= 16
    for name, identity in p['code_files'].items():
        c.read(Path(__file__).resolve().parent/name, identity)
    result = dict(schema='hepta-neuron-prospective-batch-v1', completed=False,
        phase=job['phase'], request_id=job['request_id'], protocol=c.pin(c.read(protocol_path)),
        entropy_calls=0, parameter_updates=0, new_worlds_created_by_worker=0)
    counts = defaultdict(int)
    try:
        import numpy as np
        assert np.__version__ == p['runtime']['numpy'] and sys.version == p['runtime']['python']
        I, wrapper, models = c.interfaces(p['materials'], p['materials_manifest'], np)
        expected_worlds, expected_actions = {}, {}
        if p['mode'] == 'development_fixture':
            fixture = c.load(p['fixture']['file'], p['fixture'])
            for item in fixture['cases']:
                name = item['name']
                expected_worlds[name] = c.load(item['world']['file'], item['world'])
                expected_actions[name] = {arm: bytes.fromhex(action) for arm,action in item['actions_hex'].items()}
        if job['phase'] == 'generation':
            c.load(root/'ALL_PUBLICS_BEFORE_GRAPHS.json', job['all_publics'])
            result['cases'] = generate(I, models, job['items'], root, counts, np, expected_worlds)
        else:
            barrier = c.load(root/'ALL_GRAPHS_BEFORE_ACTOR.json', job['graph_barrier'])
            assert barrier['complete'] and len(barrier['cases']) == p['sample']['worlds']
            expected = {entry['name']:entry for entry in barrier['cases']}
            assert all(item == expected[item['name']] for item in job['items'])
            result['records'] = evaluate(I, models, job['items'], root, counts, np, expected_actions)
        result['completed'] = True
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(CPU_seconds=time.process_time(), wall_seconds=time.monotonic()-START,
            counts=dict(counts), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            affinity=sorted(os.sched_getaffinity(0)), python=sys.version,
            limits=dict(CPU_soft=45,CPU_hard=46,wall=60,AS_bytes=1024**3,file_bytes=4*1024**2))
        c.create(root, job['result'], result)
    print(c.encoded({k:result[k] for k in ('completed','phase','CPU_seconds','wall_seconds','counts')}).decode(), end='', flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
