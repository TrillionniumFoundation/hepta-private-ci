"""Replay the captured frozen PRICE head and exact actual Pocket4 adapters."""
import hashlib
import json
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from weight_artifact import f32_layout

PARENT_SHA = '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'
CHILD_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
KEY_A, KEY_B = 'model.scorer.3.A', 'model.scorer.3.B'
REPLAY_ATOL = 2e-5

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2, sort_keys=True)+'\n').encode()
    with path.open('xb') as handle:
        handle.write(raw)

def load_adapter(path, expected=None):
    raw = Path(path).read_bytes()
    if expected is not None and sha(raw) != expected:
        raise ValueError('adapter differs from actual checkpoint identity')
    result = {}
    for name, spec in f32_layout(raw).items():
        array = np.frombuffer(raw[spec['begin']:spec['end']], dtype='<f4').copy().reshape(spec['shape'])
        if not np.isfinite(array).all():
            raise ValueError('nonfinite adapter tensor')
        result[name] = torch.from_numpy(array)
    return result

def verify_pins(pins):
    for path, digest in pins.items():
        if sha(Path(path).read_bytes()) != digest:
            raise ValueError('input changed: '+path)

def input_arguments(parser):
    for name in ('capture', 'binding', 'parent', 'child', 'output'):
        parser.add_argument('--'+name, required=True)
    return parser

def read_inputs(capture, binding, parent, child):
    capture, binding = Path(capture), Path(binding)
    manifest_path = capture/'DOWNLOAD_MANIFEST.private.json'
    manifest = json.loads(manifest_path.read_text())
    pins = {}
    for entry in manifest['files']:
        path = capture/entry['name']
        raw = path.read_bytes()
        if len(raw) != entry['size'] or sha(raw) != entry['sha256']:
            raise ValueError('capture identity differs: '+entry['name'])
        pins[str(path.resolve())] = sha(raw)
    target_path, feature_path = binding/'CPU_INPUTS.json', binding/'FEATURES.json'
    targets = json.loads(target_path.read_text())
    if sha(feature_path.read_bytes()) != targets['captured_features']['sha256']:
        raise ValueError('original capture manifest differs')
    rows = targets['targets']
    if len(rows) != 32 or [r['index'] for r in rows] != list(range(32)):
        raise ValueError('actual sample index contract differs')
    labels = torch.tensor([r['target_class'] for r in rows], dtype=torch.int64)
    if not ((labels >= 0) & (labels < 7)).all():
        raise ValueError('labels outside seven-option contract')
    allowed = {e['name'] for e in manifest['files']}
    def read(name, shape):
        if name not in allowed:
            raise ValueError('tensor absent from manifest')
        a = np.frombuffer((capture/name).read_bytes(), dtype='<f4').copy().reshape(shape)
        if not np.isfinite(a).all():
            raise ValueError('nonfinite captured tensor')
        return torch.from_numpy(a)
    data = {'h1': torch.stack([read('row-%02d-scorer1-input.f32.bin'%i, (7,768)) for i in range(32)]),
            'recorded_parent': torch.stack([read('row-%02d-parent-logits.f32.bin'%i, (7,)) for i in range(32)]),
            'recorded_child': torch.stack([read('row-%02d-child-logits.f32.bin'%i, (7,)) for i in range(32)]),
            'w1': read('parent-scorer-1.base.weight.bin', (768,768)),
            'b1': read('parent-scorer-1.base.bias.bin', (768,)),
            'w3': read('parent-scorer-3.base.weight.bin', (1,768)),
            'b3': read('parent-scorer-3.base.bias.bin', (1,)), 'labels': labels,
            'parent': load_adapter(parent, PARENT_SHA), 'child': load_adapter(child, CHILD_SHA)}
    for path in (manifest_path, target_path, feature_path, Path(parent), Path(child)):
        pins[str(path.resolve())] = sha(path.read_bytes())
    return data, pins

def forward_hidden(data, adapter, indices):
    x = data['h1'][indices]
    first = F.linear(x, data['w1'], data['b1'])
    delta = F.linear(F.linear(x, adapter['model.scorer.1.A']), adapter['model.scorer.1.B'])
    first.index_add_(-1, torch.arange(4), delta)
    return F.gelu(first, approximate='none')

def forward_tail(data, adapter, hidden):
    return (F.linear(hidden, data['w3'], data['b3']) +
            F.linear(F.linear(hidden, adapter[KEY_A]), adapter[KEY_B])).squeeze(-1)

def forward(data, adapter, indices):
    return forward_tail(data, adapter, forward_hidden(data, adapter, indices))

def metrics(logits, labels):
    logp = torch.log_softmax(logits.double(), -1)
    value = logp[torch.arange(len(labels)), labels]
    mean, variance = value.mean(), value.var(unbiased=False)
    onehot = F.one_hot(labels, 7).double()
    return {'rows': len(labels), 'correct': int((logits.argmax(-1) == labels).sum()),
            'accuracy': float((logits.argmax(-1) == labels).double().mean()),
            'ce': float(-mean), 'brier': float(((logp.exp()-onehot)**2).sum(-1).mean()),
            'logscore_ndu_beta_0_1': float(mean-.1*torch.sqrt(1+variance)),
            'financial_return_ndu_measured': False}

def with_delta(data, delta):
    parent = data['parent']
    result = {key: value.clone() for key, value in parent.items()}
    b = parent[KEY_B].double().item()
    if b == 0:
        raise ValueError('fixed scalar B is zero; edit coordinates unavailable')
    result[KEY_A] = (parent[KEY_A].double()+delta.reshape(1,-1)/b).float()
    return result

def effective(data, adapter):
    return data['w3']+adapter[KEY_B]@adapter[KEY_A]

def budget(data, adapter):
    parent = data['parent']
    old = effective(data, parent).double()
    delta = effective(data, adapter).double()-old
    first = data['w1'].clone()
    first[:4] += parent['model.scorer.1.B']@parent['model.scorer.1.A']
    norm = float(torch.linalg.vector_norm(delta))
    relative = norm/float(torch.linalg.vector_norm(old))
    global_relative = norm/float(torch.sqrt((first.double()**2).sum()+(old**2).sum()))
    return {'effective_delta_norm': norm, 'relative_layer': relative,
            'global_relative_conservative': global_relative,
            'effective_coordinates_allowed': 768,
            'factor_words_changed': int((adapter[KEY_A] != parent[KEY_A]).sum()),
            'within_profile': relative <= .005 and global_relative <= .0025}
