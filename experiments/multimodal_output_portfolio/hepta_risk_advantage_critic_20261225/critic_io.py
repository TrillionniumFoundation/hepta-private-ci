"""Pinned generator/data admission and complete linear-critic serialization."""
import json
from pathlib import Path
import numpy as np
import risk_critic as critic
from frozen_dependencies import HERE, core, data, study, sha, source_identity

GENERATORS = {
    17: '890b2ea09ac03cae54b40483a964ed30d855dcb6704c1954f4eef95a07904147',
    71: 'ceadbf65e924e1a169020b959b784ee79e3c7ce52309631e22b4b1acc88ce35a'}
SPLITS = {'critic': (512, 1024), 'validation': (1024, 1280)}


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def identity(seed):
    if seed not in GENERATORS or isinstance(seed, bool):
        raise ValueError('Undeclared generator seed')
    return {'profile': 'hepta.risk-advantage-critic.v1', 'seed': seed,
            'generator_sha256': GENERATORS[seed], 'inputs_sha256': data.INPUT_SHA,
            'source_identity': source_identity(), 'protocol_sha256': sha(HERE/'PROTOCOL.json')}


def qualification(path, digest):
    if sha(path) != digest:
        raise ValueError('Qualification byte identity differs')
    value = json.loads(Path(path).read_text())
    if (value.get('schema') != 'hepta.risk-advantage.qualification.v1'
            or value.get('passed') is not True or value.get('source_identity') != source_identity()):
        raise ValueError('Complete source lacks the retained qualification')
    return digest


def generator(path, seed):
    if seed not in GENERATORS:
        raise ValueError('Undeclared generator')
    restored = study.load_checkpoint(path, study.run_identity('warm', 'joint', seed), GENERATORS[seed])
    state, mean, original_identity, history, seconds, provenance = restored
    if state.step != 240 or len(history) != 240:
        raise ValueError('Generator fine-tuning is incomplete')
    return state.parameters, mean, {'checkpoint_sha256': GENERATORS[seed],
            'original_run_identity': original_identity, 'fine_tuning_updates': 240,
            'original_direct_pretraining_updates': 240, 'fine_tuning_optimizer_seconds': seconds,
            'original_provenance': provenance}


def load_split(path, split):
    if split not in SPLITS or sha(path) != data.INPUT_SHA:
        raise ValueError('Undeclared split or input bytes')
    with np.load(path, allow_pickle=False) as archive:
        order = archive['order'].copy()
        if (order.shape != (1797,) or order.dtype.kind not in 'iu'
                or sorted(order.tolist()) != list(range(1797))):
            raise ValueError('Invalid frozen split permutation')
        start, stop = SPLITS[split]
        indices = order[start:stop]
        pixels, labels = archive['pixels'], archive['labels']
        if pixels.shape != (1797, 64) or labels.shape != (1797,):
            raise ValueError('Invalid data archive extent')
        fit_pixels = pixels[order[:512]].astype(np.float64)
        targets = pixels[indices].astype(np.float64)/16
        selected_labels = labels[indices].copy()
    if (not np.isfinite(fit_pixels).all() or np.any(fit_pixels < 0) or np.any(fit_pixels > 16)
            or not np.isfinite(targets).all() or np.any(targets < 0) or np.any(targets > 1)
            or selected_labels.dtype.kind not in 'iu' or np.any(selected_labels < 0) or np.any(selected_labels > 9)):
        raise ValueError('Invalid admitted data values')
    return {'observed': np.where(core.VISIBLE, targets, 0.), 'targets': targets,
            'labels': selected_labels, 'indices': indices,
            'mean': np.where(core.VISIBLE, fit_pixels.mean(axis=0)/16, 0.)}


def save_model(path, model, binding):
    critic.validate(model)
    metadata = {'schema': 'hepta.risk-advantage.linear-model.v1', 'kind': model.kind,
                'fit_rows': model.fit_rows, 'binding': binding}
    arrays = {name: getattr(model, name) for name in ('mean', 'scale', 'coefficient', 'intercept')}
    arrays['metadata_json'] = np.array(json.dumps(metadata, sort_keys=True, allow_nan=False))
    with Path(path).open('xb') as f:
        np.savez_compressed(f, **arrays)
    return {'file': Path(path).name, 'sha256': sha(path), 'metadata': metadata}


def load_model(path, record):
    if sha(path) != record['sha256']:
        raise ValueError('Critic file bytes differ')
    with np.load(path, allow_pickle=False) as archive:
        names = ('mean', 'scale', 'coefficient', 'intercept')
        if set(archive.files) != set(names) | {'metadata_json'}:
            raise ValueError('Critic array layout differs')
        metadata = json.loads(str(archive['metadata_json'].item()))
        if metadata != record['metadata'] or metadata['schema'] != 'hepta.risk-advantage.linear-model.v1':
            raise ValueError('Critic metadata binding differs')
        model = critic.Critic(metadata['kind'], *(archive[name].copy() for name in names), metadata['fit_rows'])
    critic.validate(model)
    return model


def archive_manifest(folder):
    folder = Path(folder)
    records = {p.relative_to(folder).as_posix(): {'bytes': p.stat().st_size, 'sha256': sha(p)}
               for p in sorted(folder.rglob('*')) if p.is_file()}
    write_json(folder/'FILE_MANIFEST.json', {'schema': 'hepta.risk-advantage.files.v1', 'files': records})
    return sha(folder/'FILE_MANIFEST.json')
