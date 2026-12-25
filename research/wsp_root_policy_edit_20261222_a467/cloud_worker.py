"""Bounded fixed-input development qualification. No entropy or model fitting."""
import time
START_WALL = time.monotonic()
import os
for THREAD_KEY in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[THREAD_KEY] = '1'
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import signal
import sys
import traceback
import zipfile


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_json(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def unpack(path, target, expected):
    raw = Path(path).read_bytes()
    assert pin(raw) == expected
    target.mkdir(exist_ok=False)
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        assert len(entries) <= 400 and sum(x.file_size for x in entries) <= 32*1024**2
        for entry in entries:
            name = Path(entry.filename)
            assert not name.is_absolute() and '..' not in name.parts
            assert not entry.is_dir() and entry.file_size <= 4*1024**2
            output = target/name
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open('xb') as stream:
                stream.write(archive.read(entry.filename))
    return pin(raw)


def source_interfaces(root, np):
    source = root/'fresh_interfaces_4304.py'
    spec = importlib.util.spec_from_file_location('frozen_hepta_interfaces', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_interfaces(np, root=root/'source_closure')


def generation(I, models, cases, counts, np):
    actor = I.Actor(models['e6'])
    own = I.planning['OwnTableLaw'](actor, I.ctx)
    records = []
    for case in cases:
        expected = case['world']
        public = expected['public']
        state_map = I.planning['enumerate_states'](I.ctx, public, True, 5461)
        assert len(state_map) == len(expected['states']) == case['states']
        assert {encoded(s) for s in state_map.values()} == {encoded(s) for s in expected['states']}
        states = expected['states']
        indices = {encoded(s).decode().strip(): i for i, s in enumerate(states)}
        assert indices[encoded(I.ctx.initial(public)).decode().strip()] == 0
        assert [I.ctx.legal(public, state) for state in states] == expected['masks']
        graphs = {}
        for lname, law in [('learned', own), ('independent', I.ctx.law)]:
            oracle = I.ctx.Oracle(public, law, models['e6']['confusion'])
            graph = I.law_graph(I.ctx, public, states, indices, oracle)
            graph = {key: value.tolist() if isinstance(value, np.ndarray) else value
                     for key, value in graph.items()}
            assert encoded(graph) == encoded(expected['raw_laws'][lname]), (case['name'], lname, 'graph mismatch')
            graphs[lname] = pin(encoded(graph))
            counts['graph_calls'] += 1
        counts['graph_states'] += len(states)
        records.append(dict(name=case['name'], states=len(states), graphs=graphs))
    return records


def evaluation(I, models, cases, counts, np, root):
    from fractions import Fraction as F
    sys.path.insert(0, str(root/'evaluator'))
    import value_core as core
    import exact_graph as graph
    policies = {name: I.Actor(model) for name, model in models.items()}
    records = []
    for case in cases:
        world = case['world']
        actions = {}
        for name, actor in policies.items():
            result = []
            for state, mask in zip(world['states'], world['masks']):
                output = actor.predict(world['public'], state)
                result.append(int(np.argmax(np.where(mask, output['q'], -np.inf))))
                counts['full_Actor_predict_calls'] += 1
            actions[name] = bytes(result)
            assert actions[name] == case['actions'][name], (case['name'], name, 'actual Actor policy mismatch')
        row = dict(name=case['name'], states=len(world['states']),
                   actions={k: pin(v) for k, v in actions.items()}, laws={})
        laws, posteriors, optimal, opt_values = {}, {}, {}, {}
        for lname in ('learned', 'independent'):
            raw = world['raw_laws'][lname]
            posteriors[lname] = [F(x) for x in raw['posterior']]
            law = core.parse_law(raw, world['states'], world['masks'])
            laws[lname] = graph.posterior_canonical(law, posteriors[lname])
            optimal[lname], optimum = graph.max_dp(laws[lname])
            opt_values[lname] = F(optimum['values'][0])
            counts['optimal_DPs'] += 1
        for lname in ('learned', 'independent'):
            row['laws'][lname] = {}
            eval_actions = dict(actions, C_own=optimal['learned'])
            if lname == 'independent':
                eval_actions['C_independent'] = optimal[lname]
            cache = {}
            for name, action in eval_actions.items():
                if action in cache:
                    summary = cache[action]
                    counts['complete_policy_reuses'] += 1
                else:
                    value, hit, calls, cont = core.evaluate_policy(laws[lname], action, set())
                    pmf = graph.complete_pmf(laws[lname], posteriors[lname], action, set())
                    assert value[0] == pmf['mean'] and calls[0] == pmf['calls']
                    assert cont[0] == pmf['continuation'] and value[0] <= opt_values[lname]
                    summary = dict(value=str(value[0]), calls=str(calls[0]), cvar95=str(pmf['cvar95']),
                        pmf=[dict(payoff=str(v), mass=str(m)) for v, m in sorted(pmf['payoff'].items())])
                    cache[action] = summary
                    counts['canonical_DPs'] += 1
                    counts['binary_PMFs'] += 1
                row['laws'][lname][name] = summary
        records.append(row)
    return records


def main():
    from collections import defaultdict
    resource.setrlimit(resource.RLIMIT_CPU, (45, 46))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    def expired(*unused):
        raise TimeoutError('fixed qualification CPU/wall limit')
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(60)
    private = Path(os.environ.get('HEPTA_PRIVATE_INPUT_ROOT', sys.argv[1] if len(sys.argv) > 1 else '.')).resolve()
    job = read_json(private/'job.json')
    assert job['schema'] == 'hepta-neuron-development-qualification-v1'
    assert job['phase'] in ('generation', 'evaluation') and job['batch_size'] in (8, 16, 32)
    result = dict(schema='hepta-neuron-development-qualification-result-v1',
        completed=False, request_id=job['request_id'], phase=job['phase'], batch_size=job['batch_size'],
        new_worlds=0, entropy_calls=0, parameter_updates=0, production_adoption=False)
    counts, before = defaultdict(int), {}
    try:
        import numpy as np
        for name, expected in job['inputs'].items():
            before[name] = pin((private/name).read_bytes())
            assert before[name] == expected
        root, data = Path('materials').resolve(), Path('qualification_data').resolve()
        unpack(private/'materials.zip', root, job['inputs']['materials.zip'])
        unpack(private/'cases.zip', data, job['inputs']['cases.zip'])
        declared = read_json(root/'MATERIALS_MANIFEST.json')
        for name, expected in declared.items():
            assert pin((root/name).read_bytes()) == expected
        manifest = read_json(data/'INDEX.json')
        cases = []
        for item in manifest['cases'][:job['batch_size']]:
            case = dict(item, world=read_json(data/item['world']))
            assert pin((data/item['world']).read_bytes()) == item['world_identity']
            case['actions'] = {}
            for name, entry in item['actions'].items():
                raw = (data/entry['file']).read_bytes()
                assert pin(raw) == {k: entry[k] for k in ('bytes', 'sha256')}
                case['actions'][name] = raw
            cases.append(case)
        assert len(cases) == job['batch_size']
        family = read_json(root/'CONFIRMATION_MODELS.json')
        models = {}
        for name, entry in family['models'].items():
            assert pin((root/entry['file']).read_bytes()) == {k: entry[k] for k in ('bytes', 'sha256')}
            models[name] = read_json(root/entry['file'])
        I = source_interfaces(root, np)
        result['source_load_counts'] = I.context_counts
        result['numpy_version'], result['python_version'] = np.__version__, sys.version
        if job['phase'] == 'generation':
            result['records'] = generation(I, models, cases, counts, np)
        else:
            result['records'] = evaluation(I, models, cases, counts, np, root)
        assert all(pin((private/name).read_bytes()) == expected for name, expected in before.items())
        result['completed'] = True
    except BaseException as error:
        result['error'], result['traceback'] = repr(error), traceback.format_exc()
    finally:
        signal.alarm(0)
        result.update(counts=dict(counts), CPU_seconds=time.process_time(),
            wall_seconds=time.monotonic()-START_WALL,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            input_identities=before,
            limits=dict(CPU_soft=45, CPU_hard=46, wall=60, AS_bytes=1024**3, file_bytes=4*1024**2))
        raw = encoded(result)
        assert len(raw) < 4*1024**2
        with Path('result.json').open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps({k: result[k] for k in ('completed', 'phase', 'batch_size', 'CPU_seconds', 'wall_seconds', 'counts')}), flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
