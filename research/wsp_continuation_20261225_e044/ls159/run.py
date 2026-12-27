"""Freeze -> fit/select on learned law -> seal -> sample unseen evaluation worlds."""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import numpy as np
import context
import worlds as w
import fit_core

HERE = Path(__file__).resolve().parent
CHECKPOINT_SHA = 'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, obj):
    raw = (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if path.suffix == '.gz':
        raw = gzip.compress(raw, mtime=0)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def source_pins():
    return {str(p.relative_to(HERE)): pin(p.read_bytes()) for p in sorted(HERE.rglob('*.py'))}


def freeze(root, checkpoint, execution_numpy=None):
    raw = checkpoint.read_bytes()
    assert len(raw) == 172222 and pin(raw)['sha256'] == CHECKPOINT_SHA
    model = json.loads(gzip.decompress(raw))
    root.mkdir(parents=True, exist_ok=False)
    evaluation_only = {'raw': model.pop('nominal_raw'), 'n_grid': model['n_grid']}
    model_pin = save(root/'MODEL.private.json.gz', model)
    eval_pin = save(root/'EVALUATION_LAW.private.json', evaluation_only)
    protocol = {'schema': 'hepta-ls159-restricted-terminal-e044-v1', 'sources': source_pins(),
        'checkpoint': pin(raw), 'model': model_pin, 'evaluation_law': eval_pin,
        'domain': w.DOMAIN, 'train_worlds': 32, 'selection_worlds': 16, 'test_worlds': 64,
        'train_seed': int.from_bytes(os.urandom(16), 'big'), 'selection_seed': int.from_bytes(os.urandom(16), 'big'),
        'test_seed_creation': 'only after candidates and selected labels are sealed',
        'sampling': 'independent declared product-distribution draws; duplicates retained; no old blacklist claim',
        'eta': '1', 'ridge': '1/65536', 'radius': '708199901541993/1125899906842624',
        'alpha_menu': [0.25, 0.5, 1.0], 'adam_steps': 4096,
        'selection': 'learned law only; max pooled J among candidates passing all three E6 budgets; E6 fallback',
        'report_all': ['e6', 'belief_only', 'zero159', 'direct_raw', 'adam_raw', 'direct49_raw', 'selected_direct', 'selected_adam'],
        'independent_law': 'original IndependentLaw at checkpoint nominal_raw; shared learned confusion',
        'graph_arithmetic': 'original F64 Oracle words; exact rational row normalization; canonical sum of F64 edge fees',
        'teacher': 'only terminal action selected by actual fixed F64 decoder, plus legal WAIT READ REPAIR',
        'objective': 'mean - pooled CVaR95(loss)/4 - inclusive_calls/100; task read/repair/latency priced; hardware and offline resource prices unpriced',
        'statistics': {'bootstrap_replicates': 4000, 'bootstrap_seed': 20261225044,
                       'bootstrap_unit': 'paired entire world conditional PMF',
                       'bootstrap_interval': 'pointwise percentile95; no simultaneous or population superiority claim',
                       'exact_point': 'equal-world pooled PMF CVaR, not mean of conditional CVaR',
                       'contrasts': [['direct_raw','adam_raw'],['direct_raw','e6'],['adam_raw','e6'],['selected_direct','selected_adam']],
                       'bounds': 'distribution-free Hoeffding for paired mean/calls only; payoff[-3,1],calls[1,7]'},
        'runtime': {'preparation_python': platform.python_version(), 'preparation_numpy': np.__version__,
                    'numpy': execution_numpy or np.__version__, 'threads': 1},
        'caps': {'train_augmented_states': 200000, 'per_world_states': 5461, 'output_bytes': 64<<20},
        'production_adoption': False}
    ident = save(root/'PROTOCOL.json', protocol)
    print(json.dumps({'phase': 'frozen', 'protocol': ident}), flush=True)


def checked(root):
    p = load(root/'PROTOCOL.json')
    assert p['sources'] == source_pins(), 'source differs from frozen protocol'
    assert pin((root/'MODEL.private.json.gz').read_bytes()) == p['model']
    assert p['runtime']['numpy'] == np.__version__
    model = load(root/'MODEL.private.json.gz')
    assert 'nominal_raw' not in model
    return p, model


def pmf_record(pmf):
    return {'calls': str(pmf['calls']), 'mean': str(pmf['mean']), 'fees': str(pmf['fees']),
            'completion': str(pmf['completion']),
            'payoff': [[str(r), str(p)] for r, p in sorted(pmf['payoff'].items())]}


def world_record(world):
    return {'public':world['public'],'states':world['states'],'masks':world['law']['masks'],
            'edges':[[None if row is None else [[str(p),j,str(c)] for p,j,c in row]
                       for row in state] for state in world['law']['edges']],
            'posterior':[str(p) for p in world['posterior']], 'out':world['out'].tolist(),
            'phi':world['phi'].tolist(), 'e6':world['e6'].hex(),
            'augmented_keys':[[i,str(f)] for i,f in world['augmented']['keys']],
            'teacher':world['teacher'].hex(), 'unrestricted':world['unrestricted'].hex(),
            'restricted_value':str(world['restricted_value']), 'unrestricted_value':str(world['unrestricted_value'])}


def train(root):
    started, cpu = time.monotonic(), time.process_time()
    p, model = checked(root)
    ctx, actor, own, enumeration = context.load_model_context(model)
    eta, ridge, radius = F(p['eta']), F(p['ridge']), F(p['radius'])
    counts = Counter()
    gram, rhs, constant = np.zeros((3,53,53)), np.zeros((3,53)), 0.0
    train_public = w.sample(p['train_seed'], p['train_worlds'], 'train')
    save(root/'TRAIN_PUBLICS.json', train_public)
    teacher_records = []
    for number, public in enumerate(train_public):
        world = w.prepare(ctx, actor, own, enumeration, public, model, eta, counts)
        if number == 0:
            save(root/'FIRST_TRAIN_WORLD.private.json.gz',world_record(world))
        assert counts['augmented_states'] <= p['caps']['train_augmented_states']
        legal = np.asarray([world['law']['masks'][i][1:4] for i, _ in world['augmented']['keys']])
        weight = 1.0/(p['train_worlds']*int(legal.sum()))
        for a in range(3):
            ix = np.flatnonzero(legal[:,a])
            x = world['phi'][ix]
            y = np.asarray([float(world['targets'][n][a]-F(float(world['out'][world['augmented']['keys'][n][0],a]))) for n in ix])
            gram[a] += weight*(x.T@x)
            rhs[a] += weight*(x.T@y)
            constant += weight*float(y@y)
        teacher_records.append({'world': number, 'states': len(world['states']), 'augmented': len(world['phi']),
            'restricted_value': str(world['restricted_value']), 'unrestricted_value': str(world['unrestricted_value']),
            'normalization_max': world['normalization_max']})
        print(json.dumps({'phase': 'train_graph', 'completed': number+1}), flush=True)
    gram = (gram+gram.transpose(0,2,1))/2
    for block in gram:
        block += float(ridge)*np.eye(53)
    np.savez(root/'COMPILED_QUADRATIC.npz', gram=gram, rhs=rhs, constant=constant)
    direct, adam, proof = fit_core.solve(np, gram, rhs, constant, radius, ridge)
    short_g, short_b = gram.copy(), rhs.copy()
    short_g[:, :49, 49:] = short_g[:, 49:, :49] = 0.0
    short_g[:, 49:, 49:] = float(ridge)*np.eye(4)
    short_b[:, 49:] = 0.0
    direct49, info49 = fit_core.direct(np, short_g, short_b, radius)
    assert np.all(direct49[:,49:] == 0)
    for name, delta in [('direct_raw',direct), ('adam_raw',adam), ('direct49_raw',direct49)]:
        assert sum((F(float(x))**2 for x in delta.flat), F(0)) <= radius**2
        (root/(name+'.f64le')).write_bytes(np.asarray(delta,dtype='<f8').tobytes())
    save(root/'FIT_DETAILS.private.json.gz', {'proof': proof, 'direct49': info49, 'worlds': teacher_records})
    fit_cpu, fit_wall = time.process_time()-cpu, time.monotonic()-started
    menu = {method+'_'+str(alpha): delta*alpha for method,delta in [('direct',direct),('adam',adam)] for alpha in p['alpha_menu']}
    pmfs = {label: [] for label in ['e6', *menu]}
    val = w.sample(p['selection_seed'], p['selection_worlds'], 'selection')
    save(root/'SELECTION_PUBLICS.json', val)
    for number, public in enumerate(val):
        world = w.prepare(ctx, actor, own, enumeration, public, model, eta, counts, teacher=False)
        for label in pmfs:
            act = w.actions(world, None if label=='e6' else menu[label], 'e6' if label=='e6' else 'residual')
            pmfs[label].append(w.evaluate(world, act))
        print(json.dumps({'phase': 'selection_graph', 'completed': number+1}), flush=True)
    metrics = {label:w.pool(rows,eta) for label,rows in pmfs.items()}
    base = metrics['e6']
    chosen, decisions = {}, {}
    for method in ('direct','adam'):
        selected = 'e6'
        for label in menu:
            if not label.startswith(method+'_'):
                continue
            m = metrics[label]
            gates = {'mean':m['mean']>=base['mean'], 'risk':m['pooled_CVaR95']<=base['pooled_CVaR95'], 'calls':m['calls']<=base['calls']}
            decisions[label] = gates
            if all(gates.values()) and m['J']>metrics[selected]['J']:
                selected = label
        chosen[method] = selected
        if selected != 'e6':
            (root/('selected_'+method+'.f64le')).write_bytes(np.asarray(menu[selected],dtype='<f8').tobytes())
    receipt = {'selected':chosen,'decisions':decisions,'selection_metrics':{k:w.summary.display(v) for k,v in metrics.items()},
        'candidate_files':{x.name:pin(x.read_bytes()) for x in sorted(root.glob('*.f64le'))},
        'fit_details':pin((root/'FIT_DETAILS.private.json.gz').read_bytes()),
        'quadratic':pin((root/'COMPILED_QUADRATIC.npz').read_bytes()), 'counts':dict(counts),
        'fit_CPU_seconds':fit_cpu, 'fit_wall_seconds':fit_wall,
        'total_CPU_seconds':time.process_time()-cpu, 'total_wall_seconds':time.monotonic()-started,
        'gradient_calls':{'direct':0,'adam':4096,'encoder':0}, 'independent_law_loaded':False,
        'test_worlds_generated':0, 'production_adoption':False}
    save(root/'CANDIDATES_SEALED.json', receipt)
    print(json.dumps({'phase':'sealed','selected':chosen,'counts':dict(counts)}),flush=True)


def evaluate(root, expected_seal):
    started, cpu = time.monotonic(), time.process_time()
    p, model = checked(root)
    seal_raw = (root/'CANDIDATES_SEALED.json').read_bytes()
    assert pin(seal_raw)['sha256'] == expected_seal
    sealed = json.loads(seal_raw)
    delta = {}
    for name, ident in sealed['candidate_files'].items():
        raw = (root/name).read_bytes()
        assert pin(raw)==ident
        delta[name.removesuffix('.f64le')] = np.frombuffer(raw,dtype='<f8').reshape(3,53)
    ctx, actor, own, enumeration = context.load_model_context(model)
    assert pin((root/'EVALUATION_LAW.private.json').read_bytes()) == p['evaluation_law']
    evaluation = load(root/'EVALUATION_LAW.private.json')
    independent = context.load_independent(evaluation['raw'], evaluation['n_grid'])
    seed = int.from_bytes(os.urandom(16),'big')
    save(root/'TEST_RANDOMNESS_AFTER_SEAL.json', {'seed':seed,'seal_sha256':expected_seal})
    publics = w.sample(seed,p['test_worlds'],'test')
    save(root/'TEST_PUBLICS.json',publics)
    eta, counts = F(p['eta']), Counter()
    labels = p['report_all']
    outcomes = {law:{label:[] for label in labels} for law in ('learned','independent')}
    audits, records = [], []
    for number, public in enumerate(publics):
        world = w.prepare(ctx,actor,own,enumeration,public,model,eta,counts,teacher=False)
        _, eval_law, eval_posterior, correction = w.graph(ctx,actor,independent,enumeration,public,model,world['states'])
        ev = (eval_law,eval_posterior)
        actions = {}
        for label in labels:
            if label=='e6' or label.startswith('selected_') and sealed['selected'][label[9:]]=='e6':
                actions[label] = w.actions(world,None,'e6')
            elif label=='belief_only':
                actions[label] = w.actions(world,None,'belief')
            elif label == 'zero159':
                actions[label] = w.actions(world,np.zeros((3,53)))
            else:
                assert label in delta, 'missing sealed nonzero candidate: '+label
                actions[label] = w.actions(world,delta[label])
        case = {'world':number,'laws':{},'actions':{k:pin(v) for k,v in actions.items()}}
        for law, evaluator in [('learned',None),('independent',ev)]:
            case['laws'][law] = {}
            for label in labels:
                pmf = w.evaluate(world,actions[label],evaluator)
                outcomes[law][label].append(pmf)
                case['laws'][law][label] = pmf_record(pmf)
        records.append(case)
        audits.append({'world':number,'physical_states':len(world['states']),'augmented_states':len(world['phi']),
                       'normalization_max':max(world['normalization_max'],correction)})
        print(json.dumps({'phase':'test','completed':number+1}),flush=True)
    metrics = {law:{label:w.summary.display(w.pool(rows,eta)) for label,rows in groups.items()} for law,groups in outcomes.items()}
    save(root/'TEST_PMF_RECORDS.private.json.gz',records)
    result = {'completed':True,'seal_sha256':expected_seal,'metrics':metrics,'counts':dict(counts),
        'test_worlds':p['test_worlds'],'world_audits':audits,'selected':sealed['selected'],
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
        'source_pins':source_pins(),'new_market_data':False,'production_adoption':False,
        'scope':'new IID finite-world benchmark with real E6 checkpoint; independent nominal CTMC is not real market truth'}
    save(root/'RESULT.json',result)
    print(json.dumps({'phase':'completed','CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds']}),flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=['freeze','train','evaluate'])
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--checkpoint',type=Path)
    parser.add_argument('--seal-sha256')
    parser.add_argument('--execution-numpy')
    args=parser.parse_args()
    {'freeze':lambda:freeze(args.root,args.checkpoint,args.execution_numpy),'train':lambda:train(args.root),
     'evaluate':lambda:evaluate(args.root,args.seal_sha256)}[args.phase]()
