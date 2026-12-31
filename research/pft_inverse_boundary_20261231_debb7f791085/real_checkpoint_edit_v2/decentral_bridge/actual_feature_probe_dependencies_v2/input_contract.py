"""Bind the fixed-feature experiment to a completed real checkpoint extraction."""

import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np


PARENTS = ('configured_parent', 'latest_retained')
COUNTS = {'training': 32, 'protection': 16, 'development': 1}
LAYERS = ['scorer.1', 'scorer.3', 'act_head.2']
SCORER_MASK = ['model.scorer.1.A', 'model.scorer.1.B',
               'model.scorer.3.A', 'model.scorer.3.B']
RESIDENT_MASK = ['model.act_head.2.A', 'model.act_head.2.B'] + SCORER_MASK


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def strict_json(raw):
    def unique(pairs):
        result = {}
        for name, value in pairs:
            if name in result:
                raise ValueError('Duplicate JSON field')
            result[name] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def binding(array):
    if array.dtype != np.uint8 or array.ndim != 1 or array.size > 131200:
        raise ValueError('Invalid binding representation')
    result = strict_json(array.tobytes())
    if not isinstance(result, dict) or canonical(result) != array.tobytes():
        raise ValueError('Noncanonical binding representation')
    return result


def verified_npz(root, filename, protocol):
    spec = protocol['artifacts'][filename]
    path = Path(root)/filename
    raw = path.read_bytes()
    if len(raw) != spec['bytes'] or hashlib.sha256(raw).hexdigest() != spec['sha256']:
        raise ValueError('Frozen artifact bytes differ: '+filename)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) > 100 or len({x.filename for x in infos}) != len(infos):
            raise ValueError('Duplicate or excessive NPZ entries')
        if sum(x.file_size for x in infos) > 32*1024*1024:
            raise ValueError('NPZ unpacked array budget exceeded')
    with np.load(io.BytesIO(raw), allow_pickle=False) as values:
        result = {name: values[name] for name in values.files}
    for name, value in result.items():
        if value.dtype.kind in 'fc' and (value.dtype.kind == 'c' or not np.isfinite(value).all()):
            raise ValueError('Nonfinite or complex input: '+name)
    return result


def array_contract(values, key, shape, dtype):
    value = values[key]
    if value.shape != shape or value.dtype != np.dtype(dtype):
        raise ValueError('Stored array shape or dtype differs: '+key)
    if value.dtype.kind == 'f' and not np.isfinite(value).all():
        raise ValueError('Stored float array is nonfinite: '+key)
    return value


def validate_parent(parent, data, heads, protocol):
    observed = binding(data['binding_json'])
    expected = protocol['parents'][parent]
    if hashlib.sha256(canonical(observed)).hexdigest() != expected['binding_sha256']:
        raise ValueError('Feature binding identity differs')
    checks = {
        'baseline': parent, 'candidate_id': expected['candidate_id'],
        'adapter_sha256': expected['adapter_sha256'], 'base_id': protocol['base_id'],
        'input_sha256': protocol['input_sha256'], 'source_sha256': protocol['source_sha256'],
        'feature_extractor_sha256': protocol['feature_extractor_sha256'],
        'admission_receipt_sha256': protocol['admission_receipt_sha256'],
        'dtype': 'float32', 'device': 'cpu',
        'input_profile': 'LEGACY_RAW_CAUSAL_QUOTES_V1',
    }
    for name, value in checks.items():
        if observed.get(name) != value:
            raise ValueError('Scientific binding differs: '+name)
    if (observed.get('independent_evaluation_qualified') is not False or
            observed.get('development_labels_read') is not False):
        raise ValueError('Development data scope changed')
    if binding(heads['binding_json']).get(parent) != observed:
        raise ValueError('Head weights and features belong to different extractions')
    mask = SCORER_MASK if parent == 'configured_parent' else RESIDENT_MASK
    prefix = parent+'__'
    if observed['parent_tensor_mask'] != mask or heads[prefix+'parent_tensor_mask'].tolist() != mask:
        raise ValueError('Parent adapter mask changed')
    if heads[prefix+'parent_layer_names'].tolist() != LAYERS:
        raise ValueError('Norm inventory order changed')
    norms = array_contract(heads, prefix+'parent_layer_base_squared', (3,), 'float64')
    if np.any(norms <= 0) or not np.array_equal(norms, np.array([
            observed['norm_reference']['layers'][layer]['base_squared'] for layer in LAYERS])):
        raise ValueError('Norm inventory is not the restored parent norm report')
    if observed['norm_reference']['global_relative_l2'] != 0:
        raise ValueError('Parent norm reference already contains an edit')
    profile = observed['profile']
    if profile['per_layer_relative_limit'] != .005 or profile['global_relative_limit'] != .0025:
        raise ValueError('Restored parent norm policy changed')
    for key, shape in {'scorer3_A': (1, 768), 'scorer3_B': (1, 1),
            'scorer1_A': (2, 768), 'scorer1_B': (4, 2),
            'act_head2_A': (1, 64), 'act_head2_B': (2, 1),
            'parent_scorer3_merged_weight': (1, 768)}.items():
        array_contract(heads, prefix+key, shape, 'float32')
    seen = set()
    for role, count in COUNTS.items():
        for suffix, shape in {'features': (count, 7, 768), 'logits': (count, 7),
                'pooled': (count, 768), 'action_logits': (count, 2),
                'action_input': (count, 772), 'action_prelinear': (count, 256),
                'scorer1_input': (count, 7, 768), 'scorer1_preactivation': (count, 7, 4),
                'scorer1_base_preactivation': (count, 7, 4)}.items():
            array_contract(data, role+'_'+suffix, shape, 'float32')
        offsets = array_contract(data, role+'_token_offsets', (count+1,), 'int64')
        positions = array_contract(data, role+'_marker_pos', (count, 7), 'int64')
        mask = array_contract(data, role+'_marker_mask', (count, 7), 'bool')
        qtype = array_contract(data, role+'_qtype', (count,), 'int64')
        tokens = data[role+'_token_ids_flat']
        if (tokens.dtype != np.int64 or tokens.ndim != 1 or np.any(tokens < 0)
                or offsets[0] != 0 or offsets[-1] != len(tokens)
                or np.any(np.diff(offsets) < 7) or np.any(np.diff(offsets) > 1024)
                or not mask.all() or np.any(qtype != 0)
                or np.any(positions < 0) or np.any(positions >= np.diff(offsets)[:, None])):
            raise ValueError('Actual tokenization structure differs')
        row_ids = data[role+'_row_id']
        if (row_ids.shape != (count,) or row_ids.dtype.kind != 'U' or
                row_ids.tolist() != observed['partition_row_ids'][role]):
            raise ValueError('Partition row order differs from actual extraction')
        if len(set(row_ids.tolist())) != count or seen.intersection(row_ids.tolist()):
            raise ValueError('Rows overlap or repeat across construction partitions')
        seen.update(row_ids.tolist())
        raw = data[role+'_raw_input_json']
        if raw.dtype != np.uint8 or raw.ndim != 1 or hashlib.sha256(raw.tobytes()).hexdigest() != protocol['input_sha256'][role]:
            raise ValueError('Original input bytes differ')
        if role != 'training':
            if any(k.startswith(role+'_') and ('label' in k or 'target' in k) for k in data):
                raise ValueError('Protection/development labels are prohibited')
            for row in strict_json(raw.tobytes()):
                if set(row) != {'sample_id', 'horizon_sec', 'anchor_ms', 'state', 'question'}:
                    raise ValueError('Protection/development data contains extra fields')
    labels = array_contract(data, 'training_labels', (32,), 'int64')
    raw_training = strict_json(data['training_raw_input_json'].tobytes())
    if not np.array_equal(labels, [row['target_class'] for row in raw_training]):
        raise ValueError('Construction labels differ from frozen original data')
    if np.any(labels < 0) or np.any(labels >= 7):
        raise ValueError('Construction class outside choice range')
    return observed


def validate_heads(heads):
    shapes = {'base_scorer3_weight': (1, 768), 'base_scorer3_bias': (1,),
        'base_scorer1_weight_rows': (4, 768), 'base_scorer1_bias_rows': (4,),
        'base_act_head0_weight': (256, 772), 'base_act_head0_bias': (256,),
        'base_act_head2_weight': (2, 256), 'base_act_head2_bias': (2,)}
    for name, shape in shapes.items():
        array_contract(heads, name, shape, 'float32')
    rows = array_contract(heads, 'scorer1_rows', (4,), 'int64')
    if rows.tolist() != [0, 1, 2, 3]:
        raise ValueError('Editable first-layer row scope differs')
    if set(binding(heads['binding_json'])) != set(PARENTS):
        raise ValueError('Head bundle must bind exactly two actual parents')
