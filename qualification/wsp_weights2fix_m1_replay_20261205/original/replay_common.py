"""Pinned-author replay with a ZIP streaming adapter; no optimizer or search."""
from pathlib import Path
import copy
import hashlib
import json
import sys
import time
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def enc(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def check_pin(pin):
    raw = Path(pin['path']).read_bytes()
    assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], pin['path']
    return raw


def bind_inputs(root, plan):
    for pin in plan['inputs']:
        check_pin(pin)
    capture = json.loads(check_pin(plan['capture_result']))
    dependency = json.loads(check_pin(plan['dependency_result']))
    assert capture['status'] == 'PASS_PUBLIC_DATA_AND_AUTHOR_BYTES_CAPTURED'
    assert dependency['status'] == 'PASS_ISOLATED_PUBLIC_OPENCV'
    data = root / 'capture_v3'
    pins = list(plan['inputs'])
    for item in capture['members']:
        pins.append({'path': str(data / item['retained_name']), 'bytes': item['bytes'], 'sha256': item['sha256']})
    for item in capture['sources']:
        pins.append({'path': str(data / 'author' / item['path']), 'bytes': item['bytes'], 'sha256': item['sha256']})
    for item in dependency['files']:
        pins.append({'path': str(root / item['path']), 'bytes': item['bytes'], 'sha256': item['sha256']})
    unique = {}
    for pin in pins:
        if pin['path'] in unique:
            assert unique[pin['path']] == pin
        unique[pin['path']] = pin
    for pin in unique.values():
        check_pin(pin)
    sys.path[:0] = [str(root / 'dependencies'), str(data / 'author/code/crack500')]
    import cv2
    import numpy as np
    import torch
    import yaml
    from pipeline import data as author_data
    from pipeline import metrics as author_metrics
    from pipeline import models as author_models
    from weights2fix import core, edits
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    assert torch.__version__ == plan['versions']['torch']
    assert np.__version__ == plan['versions']['numpy'] and cv2.__version__ == plan['versions']['opencv']
    assert yaml.__version__ == plan['versions']['pyyaml']
    assert Path(cv2.__file__).is_relative_to(root / 'dependencies')
    assert Path(author_data.__file__).resolve() == (data / 'author/code/crack500/pipeline/data.py').resolve()
    assert core.SPLIT_SEED == {'val': 0, 'train': 1, 'test': 2}
    return {'capture': capture, 'dependency': dependency, 'data_root': data,
            'pins': list(unique.values()), 'np': np, 'cv2': cv2, 'torch': torch,
            'yaml': yaml, 'author_data': author_data, 'author_metrics': author_metrics,
            'author_models': author_models, 'core': core, 'edits': edits}


def state_manifest(model):
    records = []
    for name, value in model.state_dict().items():
        array = value.detach().cpu().contiguous().numpy()
        records.append({'name': name, 'shape': list(array.shape), 'dtype': str(array.dtype),
                        'bytes': array.nbytes, 'sha256': sha(array.tobytes())})
    return {'sha256': sha(enc(records)), 'tensors': records,
            'parameters': sum(p.numel() for p in model.parameters())}


def make_models(context, restore_budget=None, edit_trace=None):
    torch, np = context['torch'], context['np']
    run = context['data_root'] / 'author/networks/crack500/m1'
    cfg = context['yaml'].safe_load((run / 'config.yaml').read_bytes())
    assert cfg['model']['type'] == 'custom' and cfg['model']['file'] == 'litecrack3.py'
    # Resolve the author's same custom source absolutely, avoiding cwd-dependent lookup.
    resolved = copy.deepcopy(cfg)
    resolved['model']['file'] = str(run / 'litecrack3.py')
    torch.random.default_generator.manual_seed(0)
    model = context['author_models'].build_model(resolved, str(run), pretrained_override=False)
    state = torch.load(run / 'model.pt', map_location='cpu', weights_only=True)
    model.load_state_dict(state, strict=True)
    model.eval()
    assert all(value.device.type == 'cpu' for value in model.state_dict().values())
    assert all(value.dtype == torch.float32 and torch.isfinite(value).all() for value in model.state_dict().values())
    before = state_manifest(model)
    assert before['parameters'] == 157117
    submission_path = context['data_root'] / 'author/edit_logs/crack500/w2f_adapt/m1_single_v3_t02__lowlight__agent_r0/submission.json'
    submission = json.loads(submission_path.read_bytes())
    assert submission['version'] == 10 and len(submission['edits']) == 10
    assert all(isinstance(edit, str) for edit in submission['edits'])
    edited = copy.deepcopy(model)
    edit_receipts = [] if edit_trace is None else edit_trace
    start, cpu = time.perf_counter(), time.process_time()
    for ordinal, edit in enumerate(submission['edits']):
        t = time.perf_counter()
        record = {'ordinal': ordinal, 'source_sha256': sha(edit.encode()), 'status': 'STARTED'}
        edit_receipts.append(record)
        try:
            response = context['edits'].replay(edited, edit, size=448)
            record.update(status='RETURNED', result=response, wall_seconds=time.perf_counter() - t,
                          state_sha256=state_manifest(edited)['sha256'])
        finally:
            if restore_budget is not None:
                restore_budget()
        assert response['ok'], response
    timing = {'edit_wall_seconds': time.perf_counter() - start, 'edit_cpu_seconds': time.process_time() - cpu}
    after = state_manifest(edited)
    assert after['parameters'] == before['parameters'] + 6
    old, new = model.state_dict(), edited.state_dict()
    assert set(new) - set(old) == {'stem.0.0.bias'} and not set(old) - set(new)
    changed = []
    for name in old:
        a, b = old[name].detach().numpy(), new[name].detach().numpy()
        assert a.shape == b.shape and a.dtype == b.dtype == np.float32
        count = int(np.count_nonzero(a.view(np.uint32) != b.view(np.uint32)))
        if count:
            changed.append({'name': name, 'words': count, 'total_words': a.size})
    assert {item['name'] for item in changed} <= {'head.2.bias', 'up1.conv.0.weight'}
    assert all(value.dtype == torch.float32 and torch.isfinite(value).all() for value in new.values())
    assert state_manifest(model) == before, 'baseline was mutated'
    return model, edited, {'original': before, 'edited': after, 'edits': edit_receipts,
                           'existing_changed_tensors': changed, 'new_f32_parameters': 6,
                           'new_parameter_name': 'stem.0.0.bias', **timing}


class ZipSplit:
    def __init__(self, context, split):
        self.context, self.split = context, split
        root = context['data_root']
        self.pairs = [tuple(line.split()) for line in (root / f'{split}.txt').read_text().splitlines() if line.split()]
        assert all(len(pair) == 2 for pair in self.pairs)
        expected = context['author_data'].read_pairs(str(root), f'{split}.txt')
        assert expected == [(str(root / a), str(root / b)) for a, b in self.pairs]
        self.archive = zipfile.ZipFile(root / f'{split}crop.zip')
        self.members = {(item['split'], item['name']): item for item in context['capture']['zip_members']}

    def bytes(self, name):
        raw = self.archive.read(name)
        expected = self.members[self.split, name]
        assert len(raw) == expected['bytes'] and sha(raw) == expected['sha256']
        return raw

    def image(self, index):
        cv2, np = self.context['cv2'], self.context['np']
        raw = self.bytes(self.pairs[index][0])
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        assert image is not None
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return cv2.resize(image, (448, 448), interpolation=cv2.INTER_LINEAR)

    def mask(self, index):
        cv2, np = self.context['cv2'], self.context['np']
        raw = self.bytes(self.pairs[index][1])
        mask = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        assert mask is not None
        mask = cv2.resize(mask, (448, 448), interpolation=cv2.INTER_NEAREST)
        return (mask > 127).astype(np.uint8)

    def close(self):
        self.archive.close()


def lowlight(context, image, split, full_list_index):
    # Same author's lowlight branch, preserving full-list index across streamed batches.
    cv2, np = context['cv2'], context['np']
    rng = np.random.default_rng([context['core'].SPLIT_SEED[split], full_list_index])
    f = 255.0 * (image.astype(np.float32) / 255.0) ** 1.8 * 0.45
    f = f + rng.normal(0.0, 6.0, f.shape)
    f = np.clip(f, 0, 255).astype(np.uint8)
    ok, compressed = cv2.imencode('.jpg', np.ascontiguousarray(f[:, :, ::-1]), [cv2.IMWRITE_JPEG_QUALITY, 70])
    assert ok
    return cv2.imdecode(compressed, cv2.IMREAD_COLOR)[:, :, ::-1]


def recheck(context):
    for pin in context['pins']:
        check_pin(pin)
