"""Two-stage, predeclared actual-checkpoint head editing versus Adam comparison.

fit: use only the fixed train/development rows and seal every candidate.
evaluate: verify the seal, then evaluate the fixed historical test population.
No production worker, model selection authority, or trading endpoint is used.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'trader_repo/research/neuron_learning'))
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from safetensors import safe_open
from safetensors.torch import load_file, save_file
from laya_cell.integrity import digest, read_json, sha_file
from laya_cell.model import RowLoRALinear
from laya_cell.dataset import rows_for_training, CAUSAL_STATE_FIELDS
from laya_cell.resident_training_v3 import timed_rows, primary_rows
from laya_cell.resident_row_accounting import row_id
from laya_cell import resident_price_calibration_v3 as calibration

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
PROTOCOL = read_json(ROOT / 'Laya_Experiment_Protocol.json')
assert PROTOCOL['protocol_sha256'] == digest({k: v for k, v in PROTOCOL.items() if k != 'protocol_sha256'})
assert sha_file(ROOT / 'dataset.json') == PROTOCOL['dataset_sha256']
assert sha_file(ROOT / 'parent.safetensors') == PROTOCOL['parent_sha256']
assert sha_file(ROOT / 'public_base/model.safetensors') == PROTOCOL['base_sha256']
assert sha_file(ROOT / 'child.safetensors') == PROTOCOL['existing_child_sha256']
CHILD = read_json(ROOT / 'candidate.json')
assert CHILD['adapter_sha256'] == PROTOCOL['existing_child_sha256']
DATA = read_json(ROOT / 'dataset.json', 8*1024**2)
ROWS, _ = rows_for_training(DATA, CHILD['window'])
ROWS = primary_rows(timed_rows(ROWS, DATA))
assert ROWS == read_json(ROOT / 'eligible_rows.json', 8*1024**2)
INDEX = {row_id(row): i for i, row in enumerate(ROWS)}
SPLIT = {name: [INDEX[key] for key in PROTOCOL[name]['row_ids']]
         for name in ('training', 'development', 'test')}
FIT_DIRECTORY = ROOT / 'laya_weight_comparison'
CALLS = {'scorer_batch_forwards': 0, 'scorer_sample_forwards': 0, 'backward_calls': 0,
         'solver_calls': 0, 'calibration_closed_form_fits': 0,
         'attempted_optimizer_steps': 0, 'applied_optimizer_steps': 0}


def dump_new(path, value):
    with Path(path).open('x') as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + '\n')


def load_features(required):
    data = {}
    receipts = []
    for start in sorted({index//32*32 for index in required}):
        path = ROOT / 'feature_chunks' / f'features-{start:04d}.safetensors'
        receipt = read_json(path.with_suffix('.json'))
        assert sha_file(path) == receipt['sha256']
        assert receipt['start'] == start and receipt['encoder_forwards'] == receipt['rows'] == 32
        tensors = load_file(str(path))
        for local, entry in enumerate(receipt['row_records']):
            i = start + local
            row = ROWS[i]
            state = {key: row['state'][key] for key in CAUSAL_STATE_FIELDS}
            assert entry['index'] == i and entry['row_id'] == row_id(row)
            assert entry['input_digest'] == digest({'state': state, 'question': row['question']})
            assert not entry['truncation']['truncated']
            data[i] = {key: value[local:local+1] for key, value in tensors.items()}
        receipts.append({'start': start, 'sha256': receipt['sha256'],
                         'receipt_sha256': sha_file(path.with_suffix('.json'))})
    assert set(required) <= set(data)
    return data, receipts


PARENT_ADAPTER = load_file(str(ROOT / 'parent.safetensors'))
BASE_SCORER = {}
with safe_open(str(ROOT / 'public_base/model.safetensors'), framework='pt', device='cpu') as source:
    for key in source.keys():
        if key.startswith('scorer.'):
            BASE_SCORER[key.removeprefix('scorer.')] = source.get_tensor(key).float()
    action_weight = source.get_tensor('act_head.2.weight').float()
if 'model.act_head.2.A' in PARENT_ADAPTER:
    action_weight[:, :64] += PARENT_ADAPTER['model.act_head.2.B'] @ PARENT_ADAPTER['model.act_head.2.A']
ACTION_NORM_SQUARED = float(action_weight.double().square().sum())


def new_scorer(adapter=PARENT_ADAPTER):
    scorer = nn.Sequential(nn.LayerNorm(768), nn.Linear(768, 768), nn.GELU(), nn.Linear(768, 1))
    scorer.load_state_dict(BASE_SCORER, strict=True)
    scorer.requires_grad_(False)
    scorer[1] = RowLoRALinear(scorer[1], [0, 1, 2, 3], 2, 20261007)
    scorer[3] = RowLoRALinear(scorer[3], [0], 1, 20261008)
    parameters = dict(scorer.named_parameters())
    with torch.no_grad():
        for name, value in adapter.items():
            if name.startswith('model.scorer.'):
                parameters[name.removeprefix('model.scorer.')].copy_(value)
    scorer.eval()
    return scorer


PARENT = new_scorer()
REFERENCE = {index: PARENT[index].full_effective_weight().detach().double().clone() for index in (1, 3)}
DENOMINATOR = sum(float(value.square().sum()) for value in REFERENCE.values()) + ACTION_NORM_SQUARED


def norm_report(scorer):
    layers = {}
    numerator = 0.
    for index in (1, 3):
        effective = scorer[index].full_effective_weight().detach().double()
        value = float((effective-REFERENCE[index]).square().sum())
        relative = math.sqrt(value/float(REFERENCE[index].square().sum()))
        layers[str(index)] = {'effective_delta_l2': math.sqrt(value), 'relative_l2': relative}
        numerator += value
    relative = math.sqrt(numerator/DENOMINATOR)
    return {'global_relative_l2': relative, 'layers': layers,
            'within_profile': relative <= .0025 and all(v['relative_l2'] <= .005 for v in layers.values())}


def adapter_state(scorer):
    state = {name: value.detach().clone() for name, value in PARENT_ADAPTER.items()}
    for name, value in scorer.named_parameters():
        if name.endswith(('.A', '.B')):
            state['model.scorer.'+name] = value.detach().clone()
    return state


def predict(scorer, data, indices, state_mean=None):
    values = []
    with torch.no_grad():
        for index in indices:
            source = data[index]
            features = source['features'] if state_mean is None else state_mean
            value = scorer(features).squeeze(-1).float().masked_fill(~source['marker_mask'], -1e4)
            assert torch.isfinite(value).all()
            values.append(value)
            CALLS['scorer_batch_forwards'] += 1
            CALLS['scorer_sample_forwards'] += 1
    return torch.cat(values).double().numpy()


def probabilities(logits):
    # The production PRICE path computes softmax in float32, then records values.
    return torch.from_numpy(logits).float().softmax(-1).double().numpy()


def fit_calibration(probs):
    """The original v3 closed-form formula; fitted to the fixed training set only."""
    raw = np.asarray([calibration._probabilities(row.tolist()) for row in probs])
    labels = np.asarray([ROWS[i]['target_class'] for i in SPLIT['training']])
    prior = (np.bincount(labels, minlength=7)+1)/(len(labels)+7)
    if np.array_equal(raw, np.broadcast_to(raw[0], raw.shape)):
        mean = raw[0].copy()
        numerator = denominator = 0.
    else:
        mean = raw.mean(axis=0)
        residual = raw-mean
        numerator = float((residual*(np.eye(7)[labels]-prior)).sum())
        denominator = float((residual*residual).sum())
        if np.all(labels == labels[0]):
            numerator = 0.
    maximum = calibration._maximum_weight(prior.tolist(), mean.tolist())
    weight = min(maximum, max(0., numerator/denominator)) if denominator > 0 else 0.
    CALLS['calibration_closed_form_fits'] += 1
    return {'formula': calibration.SCHEMA, 'source_sha256': sha_file(Path(calibration.__file__)),
            'prior': prior.tolist(), 'mean': mean.tolist(), 'model_weight': weight,
            'maximum': maximum, 'numerator': numerator, 'denominator': denominator,
            'fit_row_ids_digest': digest(PROTOCOL['training']['row_ids']), 'training_rows': len(labels)}


def calibrated(probs, profile):
    raw = np.asarray([calibration._probabilities(row.tolist()) for row in probs])
    prior = np.asarray(profile['prior'])
    if profile['model_weight'] == 0:
        return np.tile(prior, (len(probs), 1))
    values = prior-profile['model_weight']*np.asarray(profile['mean'])+profile['model_weight']*raw
    assert np.isfinite(values).all() and (values >= 0).all()
    return values/values.sum(axis=1, keepdims=True)


def metrics(probs, indices):
    labels = np.asarray([ROWS[index]['target_class'] for index in indices])
    brier = ((probs-np.eye(7)[labels])**2).sum(axis=1)
    ce = -np.log(np.maximum(probs[np.arange(len(labels)), labels], 1e-300))
    correct = probs.argmax(axis=1) == labels
    return {'rows': len(indices), 'brier': float(brier.mean()), 'cross_entropy': float(ce.mean()),
            'correct': int(correct.sum()), 'accuracy': float(correct.mean()),
            'predicted_counts': np.bincount(probs.argmax(axis=1), minlength=7).tolist()}, brier


def compile_final_delta(delta):
    scorer = new_scorer()
    with torch.no_grad():
        scalar = float(scorer[3].B.item())
        if abs(scalar) >= 1e-12:
            scorer[3].A.add_((delta/scalar).float().reshape(1, -1))
        else:
            prior = (scorer[3].B.double() @ scorer[3].A.double()).flatten()
            scorer[3].B.fill_(1.)
            scorer[3].A.copy_((prior+delta).float().reshape(1, -1))
    assert norm_report(scorer)['within_profile']
    return scorer


def fit():
    if (FIT_DIRECTORY / 'CANDIDATE_SEAL.json').exists():
        raise RuntimeError('Candidates already sealed; do not repeat fitting')
    FIT_DIRECTORY.mkdir(exist_ok=True)
    started = time.monotonic()
    required = SPLIT['training'] + SPLIT['development']
    data, inputs = load_features(required)
    implementation = {'script_sha256': sha_file(Path(__file__)), 'protocol_sha256': PROTOCOL['protocol_sha256'],
        'feature_chunks': inputs, 'torch': str(torch.__version__), 'numpy': str(np.__version__),
        'adam_order': 'Seeded random permutation each epoch, every training row exactly once per epoch',
        'primary_selection': 'Raw development Brier, frozen independently by family',
        'secondary_selection': 'Train-only v3 calibrated development Brier, separately sealed by family',
        'calibration_clarification_frozen_before_fitting': True,
        'norm_denominator': 'Parent effective scorer.1 + scorer.3 + unchanged act_head.2',
        'source_rows_rebuilt_from_pinned_dataset': True, 'new_full_encoder_forwards': 0}
    dump_new(FIT_DIRECTORY / 'IMPLEMENTATION.json', implementation)
    parent_logits = predict(PARENT, data, required)
    original = torch.cat([data[i]['parent_logits'] for i in required]).double().numpy()
    parity = float(np.max(np.abs(parent_logits-original)))
    assert parity <= 1e-5 and np.array_equal(parent_logits.argmax(1), original.argmax(1))
    candidates = []
    def add(name, family, scorer, details):
        before = dict(CALLS)
        began = time.monotonic()
        state = adapter_state(scorer)
        path = FIT_DIRECTORY / (name+'.safetensors')
        if path.exists():
            raise RuntimeError('No overwrite: '+str(path))
        save_file(state, str(path))
        train_probs = probabilities(predict(scorer, data, SPLIT['training']))
        dev_probs = probabilities(predict(scorer, data, SPLIT['development']))
        train_metrics, _ = metrics(train_probs, SPLIT['training'])
        dev_metrics, _ = metrics(dev_probs, SPLIT['development'])
        calibration_profile = fit_calibration(train_probs)
        calibrated_train, _ = metrics(calibrated(train_probs, calibration_profile), SPLIT['training'])
        calibrated_dev, _ = metrics(calibrated(dev_probs, calibration_profile), SPLIT['development'])
        record = {'name': name, 'family': family, 'file': path.name, 'sha256': sha_file(path),
            'train': train_metrics, 'development': dev_metrics, 'norm': norm_report(scorer),
            'calibration': calibration_profile, 'calibrated_train': calibrated_train,
            'calibrated_development': calibrated_dev,
            'changed_registered_scalars': sum(int((state[k] != PARENT_ADAPTER[k]).sum()) for k in state),
            'details': details, 'evaluation_wall_seconds': time.monotonic()-began,
            'evaluation_calls': {key: CALLS[key]-before[key] for key in CALLS}}
        assert record['norm']['within_profile']
        candidates.append(record)
        print(json.dumps({'candidate': name, 'development': dev_metrics, 'norm': record['norm']}), flush=True)
    add('keep', 'keep', PARENT, {'fits': 0})
    train = SPLIT['training']
    hidden = torch.cat([data[i]['last_input'] for i in train]).double()
    hidden = hidden-hidden.mean(dim=1, keepdim=True)
    design = hidden.reshape(-1, 768)
    logits = torch.cat([data[i]['parent_logits'] for i in train]).double()
    logits = logits-logits.mean(dim=1, keepdim=True)
    labels = torch.tensor([ROWS[i]['target_class'] for i in train])
    target = (F.one_hot(labels, 7).double()-1/7)*math.log(24)
    residual = (target-logits).reshape(-1)
    gram = design @ design.T
    ridge = float(torch.trace(gram)/len(gram))*.01
    assert ridge > 0
    solve_started = time.monotonic()
    delta = design.T @ torch.linalg.solve(gram+torch.eye(len(gram), dtype=torch.float64)*ridge, residual)
    CALLS['solver_calls'] += 1
    solve_seconds = time.monotonic()-solve_started
    raw_delta_norm = float(torch.linalg.vector_norm(delta))
    assert raw_delta_norm > 0 and torch.isfinite(delta).all()
    radius = .999*min(.005*float(torch.linalg.vector_norm(REFERENCE[3])), .0025*math.sqrt(DENOMINATOR))
    radii = []
    for factor in (.25, .5, 1.):
        actual_radius = min(raw_delta_norm, radius*factor)
        radii.append(actual_radius)
        scorer = compile_final_delta(delta * (actual_radius/raw_delta_norm))
        add('direct_last_'+str(factor), 'direct_last', scorer,
            {'ridge': ridge, 'raw_delta_norm': raw_delta_norm, 'effective_requested_l2': actual_radius,
             'radius_multiplier': factor, 'shared_solver_calls': 1, 'shared_solver_seconds': solve_seconds,
             'supervised_closed_form_fit': True, 'backward_calls': 0})
    for seed in (1701, 1702, 1703):
        generator = torch.Generator().manual_seed(seed)
        direction = torch.randn(768, dtype=torch.float64, generator=generator)
        direction /= torch.linalg.vector_norm(direction)
        for factor, actual_radius in zip((.25, .5, 1.), radii):
            add(f'random_last_{seed}_{factor}', 'random_last', compile_final_delta(direction*actual_radius),
                {'seed': seed, 'radius_multiplier': factor, 'effective_requested_l2': actual_radius,
                 'solver_calls': 0, 'backward_calls': 0})
    for family in ('adam_last', 'adam_price'):
        for seed in (1701, 1702, 1703):
            scorer = new_scorer()
            for name, value in scorer.named_parameters():
                value.requires_grad_(name.endswith(('.A', '.B')) and (family == 'adam_price' or name.startswith('3.')))
            parameters = [value for value in scorer.parameters() if value.requires_grad]
            optimizer = torch.optim.AdamW(parameters, lr=.0001, weight_decay=0.)
            generator = torch.Generator().manual_seed(seed)
            trace = []
            began = time.monotonic()
            for epoch in range(4):
                order = torch.randperm(len(train), generator=generator).tolist()
                for offset in range(0, len(train), 2):
                    indices = [train[order[i]] for i in range(offset, offset+2)]
                    values = torch.cat([data[i]['features'] for i in indices])
                    mask = torch.cat([data[i]['marker_mask'] for i in indices])
                    labels = torch.tensor([ROWS[i]['target_class'] for i in indices])
                    saved = {name: value.detach().clone() for name, value in scorer.named_parameters() if value.requires_grad}
                    saved_optimizer = copy.deepcopy(optimizer.state_dict())
                    optimizer.zero_grad(set_to_none=True)
                    logits = scorer(values).squeeze(-1).float().masked_fill(~mask, -1e4)
                    loss = F.cross_entropy(logits, labels)
                    CALLS['scorer_batch_forwards'] += 1
                    CALLS['scorer_sample_forwards'] += len(indices)
                    loss.backward()
                    CALLS['backward_calls'] += 1
                    torch.nn.utils.clip_grad_norm_(parameters, 1., error_if_nonfinite=True)
                    optimizer.step()
                    CALLS['attempted_optimizer_steps'] += 1
                    norm = norm_report(scorer)
                    applied = norm['within_profile']
                    if applied:
                        CALLS['applied_optimizer_steps'] += 1
                    else:
                        with torch.no_grad():
                            for name, value in scorer.named_parameters():
                                if value.requires_grad:
                                    value.copy_(saved[name])
                        optimizer.load_state_dict(saved_optimizer)
                    trace.append({'epoch': epoch+1, 'row_ids': [row_id(ROWS[i]) for i in indices],
                                  'ce': float(loss.detach()), 'applied': applied, 'norm_before_rollback': norm})
            name = f'{family}_{seed}'
            dump_new(FIT_DIRECTORY / (name+'-trace.json'), trace)
            add(name, family, scorer, {'seed': seed, 'optimizer_steps': 64,
                'applied_steps': sum(step['applied'] for step in trace), 'backward_calls': 64,
                'training_wall_seconds': time.monotonic()-began})
    selected, calibrated_selected = {}, {}
    keep = candidates[0]
    for family in ('direct_last', 'random_last', 'adam_last', 'adam_price'):
        choices = [keep] + [item for item in candidates if item['family'] == family]
        selected[family] = min(choices, key=lambda item: item['development']['brier'])['name']
        calibrated_selected[family] = min(choices, key=lambda item: item['calibrated_development']['brier'])['name']
    seal = {'schema': 'hepta.laya.candidate-seal.v1', 'protocol_sha256': PROTOCOL['protocol_sha256'],
            'implementation_sha256': sha_file(FIT_DIRECTORY / 'IMPLEMENTATION.json'),
            'script_sha256': sha_file(Path(__file__)), 'candidates': candidates, 'selected': selected,
            'calibrated_selected': calibrated_selected,
            'parent_replay_max_logit_error': parity, 'parent_replay_bit_exact': bool(np.array_equal(parent_logits, original)),
            'costs': CALLS, 'wall_seconds': time.monotonic()-started,
            'test_labels_or_predictions_used_for_selection': False}
    seal['seal_digest'] = digest(seal)
    dump_new(FIT_DIRECTORY / 'CANDIDATE_SEAL.json', seal)
    print(json.dumps({'sealed': seal['seal_digest'], 'selected': selected, 'costs': CALLS,
                      'wall_seconds': seal['wall_seconds']}), flush=True)


def evaluate():
    started = time.monotonic()
    seal_path = FIT_DIRECTORY / 'CANDIDATE_SEAL.json'
    seal = read_json(seal_path)
    assert seal['seal_digest'] == digest({k: v for k, v in seal.items() if k != 'seal_digest'})
    assert seal['protocol_sha256'] == PROTOCOL['protocol_sha256']
    assert seal['script_sha256'] == sha_file(ROOT / 'compare_laya_weights_fit_frozen.py')
    amendment = read_json(ROOT / 'Laya_Pretest_Temporal_Amendment.json')
    assert amendment['amendment_digest'] == digest({k: v for k, v in amendment.items() if k != 'amendment_digest'})
    assert amendment['original_protocol_sha256'] == PROTOCOL['protocol_sha256']
    assert amendment['test_labels_predictions_or_metrics_examined_before_amendment'] is False
    threshold = max(ROWS[i]['outcome_available_at_ms'] for i in SPLIT['development']) + 300000
    amended = [i for i in SPLIT['test'] if ROWS[i]['anchor_ms'] > threshold]
    assert [row_id(ROWS[i]) for i in amended] == amendment['amended_test_row_ids']
    SPLIT['test'] = amended
    feature_manifest = read_json(ROOT / 'Laya_Feature_Manifest.json', 2*1024**2)
    assert feature_manifest['manifest_digest'] == digest({k: v for k, v in feature_manifest.items() if k != 'manifest_digest'})
    assert feature_manifest['protocol_sha256'] == PROTOCOL['protocol_sha256']
    assert feature_manifest['dataset_sha256'] == PROTOCOL['dataset_sha256']
    assert feature_manifest['parent_sha256'] == PROTOCOL['parent_sha256']
    assert feature_manifest['encoder_forwards'] == len(ROWS) == 512
    data, inputs = load_features(list(range(len(ROWS))))
    assert {item['start']: item['sha256'] for item in inputs} == {
        item['start']: item['sha256'] for item in feature_manifest['chunks']}
    for item in read_json(FIT_DIRECTORY / 'IMPLEMENTATION.json')['feature_chunks']:
        assert item in inputs
    evaluation_source = read_json(ROOT / 'Laya_Evaluation_Source_Seal.json')
    assert evaluation_source['source_seal_digest'] == digest({k: v for k, v in evaluation_source.items() if k != 'source_seal_digest'})
    assert evaluation_source['amendment_digest'] == amendment['amendment_digest']
    assert evaluation_source['evaluation_script_sha256'] == sha_file(Path(__file__))
    for item in evaluation_source['critical_runtime_sources']:
        assert sha_file(Path(item['path'])) == item['sha256']
    indices = SPLIT['test']
    parent_probs = probabilities(predict(PARENT, data, indices))
    parent_metrics, parent_loss = metrics(parent_probs, indices)
    parent_calibrated_metrics, parent_calibrated_loss = metrics(
        calibrated(parent_probs, seal['candidates'][0]['calibration']), indices)
    blocks = np.asarray([ROWS[i]['anchor_ms']//1_800_000 for i in indices])
    unique_blocks = np.unique(blocks)
    rng = np.random.default_rng(20261128)
    draws = []
    for _ in range(1000):
        chosen = rng.choice(unique_blocks, len(unique_blocks), replace=True)
        draws.append(np.concatenate([np.flatnonzero(blocks == block) for block in chosen]))
    def compare_loss(loss, reference=parent_loss):
        delta = loss-reference
        boot = np.asarray([delta[index].mean() for index in draws])
        return {'brier_difference_from_parent': float(delta.mean()),
                'nominal_95pct_block_bootstrap': np.quantile(boot, [.025, .975]).tolist(),
                'blocks': len(unique_blocks), 'block_minutes': 30, 'draws': 1000,
                'historical_exploratory_not_promotion_p_value': True}
    outcomes = []
    for candidate in seal['candidates']:
        path = FIT_DIRECTORY / candidate['file']
        assert sha_file(path) == candidate['sha256']
        scorer = new_scorer(load_file(str(path)))
        probs = probabilities(predict(scorer, data, indices))
        measurement, loss = metrics(probs, indices)
        calibrated_measurement, calibrated_loss = metrics(calibrated(probs, candidate['calibration']), indices)
        outcomes.append({'name': candidate['name'], 'family': candidate['family'],
                         'selected_on_development': candidate['name'] in seal['selected'].values(),
                         'calibrated_selected_on_development': candidate['name'] in seal['calibrated_selected'].values(),
                         'test': measurement, 'paired': compare_loss(loss),
                         'calibrated_test': calibrated_measurement,
                         'calibrated_paired': compare_loss(calibrated_loss, parent_calibrated_loss),
                         'prediction_sha256': hashlib.sha256(probs.astype('<f8').tobytes()).hexdigest()})
    train_labels = np.asarray([ROWS[i]['target_class'] for i in SPLIT['training']])
    prior = (np.bincount(train_labels, minlength=7)+1)/(len(train_labels)+7)
    for name, value in (('train_prior', prior), ('uniform', np.ones(7)/7)):
        probs = np.tile(value, (len(indices), 1))
        measurement, loss = metrics(probs, indices)
        outcomes.append({'name': name, 'family': 'non_weight_baseline', 'test': measurement, 'paired': compare_loss(loss)})
    state_mean = torch.cat([data[i]['features'] for i in SPLIT['training']]).mean(dim=0, keepdim=True)
    same_question = len({digest(row['question']) for row in ROWS}) == 1
    ablated_probs = probabilities(predict(PARENT, data, indices, state_mean))
    measurement, loss = metrics(ablated_probs, indices)
    outcomes.append({'name': 'train_option_representation_mean_parent', 'family': 'input_intervention_not_weight_edit',
                     'all_rows_same_question': same_question,
                     'test': measurement, 'paired': compare_loss(loss)})
    actual_child = new_scorer(load_file(str(ROOT / 'child.safetensors')))
    child_probs = probabilities(predict(actual_child, data, indices))
    measurement, loss = metrics(child_probs, indices)
    outcomes.append({'name': 'actual_later_child_descriptive_only', 'family': 'later_training_not_causal_competitor',
                     'test': measurement, 'paired': compare_loss(loss)})
    known_ids = [record['training_row_id'] for record in CHILD['final_price_raw_forward_receipts']]
    known_indices = [INDEX[key] for key in known_ids]
    expected = np.asarray([record['raw_probs'] for record in CHILD['final_price_raw_forward_receipts']])
    replay = probabilities(predict(actual_child, data, known_indices))
    parent_by_id = {entry['training_row_id']: entry['raw_probs'] for entry in CHILD['parent_price_forward_receipts']}
    expected_parent = np.asarray([parent_by_id[key] for key in known_ids])
    replay_parent = probabilities(predict(PARENT, data, known_indices))
    parity = {'cpu_torch': str(torch.__version__), 'recorded_live_torch': CHILD['torch_version'],
        'child_max_probability_error': float(np.abs(replay-expected).max()),
        'parent_max_probability_error': float(np.abs(replay_parent-expected_parent).max()),
        'child_argmax_agreement': int((replay.argmax(1) == expected.argmax(1)).sum()),
        'parent_argmax_agreement': int((replay_parent.argmax(1) == expected_parent.argmax(1)).sum()),
        'rows': len(known_ids), 'same_backend_bit_equality_not_claimed': True}
    hidden = torch.cat([data[i]['last_input'] for i in SPLIT['training']]).double()
    centered = hidden-hidden.mean(dim=1, keepdim=True)
    singular = torch.linalg.svdvals(centered.reshape(-1, 768)).numpy()
    threshold = singular[0]*1e-6
    target_rank = int((singular > threshold).sum())
    # Real-arithmetic linear-head sensitivity diagnostic. This is not an FP32 certificate.
    htest = torch.cat([data[i]['last_input'] for i in indices]).double().numpy()
    raw_logits = np.concatenate([data[i]['parent_logits'].numpy() for i in indices])
    prediction = raw_logits.argmax(axis=1)
    radius = min(.005*float(torch.linalg.vector_norm(REFERENCE[3])), .0025*math.sqrt(DENOMINATOR))
    protected = []
    for i, winner in enumerate(prediction):
        margins = raw_logits[i, winner]-raw_logits[i]
        maxima = radius*np.linalg.norm(htest[i, winner]-htest[i], axis=1)
        protected.append(all(margins[j] > maxima[j] for j in range(7) if j != winner))
    result = {'schema': 'hepta.laya.historical-weight-comparison-result.v1',
        'protocol_sha256': PROTOCOL['protocol_sha256'], 'seal_digest': seal['seal_digest'],
        'pretest_temporal_amendment_digest': amendment['amendment_digest'],
        'evaluation_source_seal_digest': evaluation_source['source_seal_digest'],
        'fit_source_sha256': seal['script_sha256'], 'evaluation_source_sha256': sha_file(Path(__file__)),
        'feature_manifest_digest': feature_manifest['manifest_digest'],
        'split_counts': {name: len(values) for name, values in SPLIT.items()},
        'chosen_before_test': seal['selected'], 'parent': parent_metrics, 'outcomes': outcomes,
        'calibrated_chosen_before_test': seal['calibrated_selected'],
        'calibrated_parent': parent_calibrated_metrics,
        'live_receipt_numerical_comparison': parity,
        'representation': {'train_centered_option_matrix_shape': [len(hidden)*7, 768],
            'rank_at_relative_threshold_1e_6': target_rank, 'singular_values': singular.tolist(),
            'option_centering_maximum_rank': len(hidden)*6,
            'retained_singular_condition_number': float(singular[0]/singular[target_rank-1]) if target_rank else None,
            'rank_does_not_prove_generalization': True,
            'final_readout_only_radius': radius,
            'test_rows_with_margin_above_real_arithmetic_last_head_bound': int(sum(protected)),
            'numerical_fp32_or_first_scorer_layer_certificate': False},
        'test_evaluation_costs': CALLS, 'test_evaluation_wall_seconds': time.monotonic()-started,
        'new_encoder_forwards_during_fit_or_test': 0,
        'full_model_persisted_feature_rows': feature_manifest['encoder_forwards'],
        'full_model_forward_attempt_bounds': feature_manifest['encoder_forward_attempt_bounds'],
        'raw_and_train_only_calibrated_endpoints_reported_separately': True, 'historical_exploratory': True,
        'financial_profit_global_NDU_or_production_promotion_proven': False}
    result['result_digest'] = digest(result)
    dump_new(FIT_DIRECTORY / 'RESULT.json', result)
    print(json.dumps({key: value for key, value in result.items() if key not in ('representation', 'outcomes')}), flush=True)
    for item in outcomes:
        print(json.dumps(item), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('fit', 'evaluate'))
    args = parser.parse_args()
    if args.phase == 'fit':
        raise RuntimeError('Fit source and candidates are frozen; this revision only implements the disclosed pre-test correction')
    {'fit': fit, 'evaluate': evaluate}[args.phase]()
