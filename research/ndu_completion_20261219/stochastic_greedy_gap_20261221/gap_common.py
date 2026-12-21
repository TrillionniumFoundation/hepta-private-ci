"""Identity gates for a posthoc analysis of already-closed probability laws."""
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS = (1103, 2207, 3301)
POLICIES = ('initial_dynamic', 'actor_only', 'generator_only', 'joint')
COMPARATORS = ('actor_only', 'generator_only', 'static_T', 'initial_dynamic')
SPANS = dict(quality=1.0, utility=1.04208, macs=8416.0,
             text_accuracy=1.0, foreground_mse=1.0)
SOURCES = ('THEORY_ZH.md', 'PROTOCOL_ZH.md', 'gap_common.py', 'analyze.py')
TOLERANCE = 2e-12
MANIFESTS = dict(export='64d0600714464c38128a040238134c49ec5d8c6779f2e67ed4257b29ef6aaf43',
    score='f4bf6be91a52b22de9c535209795475d21dd586a66822357bc3d10e22e628a69',
    execution='1e3d06e78134852c6cd4f8dffd311a10055a7175ae603107ba70524ab650d305')
RECEIPTS = dict(export='08387bd95ad93c0054c39cc6084e476a25bc97607093195dd025b0acf5d5470b',
                score='b83dc886008dd782d955e84ea7de2f43616b68597fdb7bffc936cd4f528d964c')

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(path):
    value = path.read_bytes()
    return dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())

def dump(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')

def members(folder):
    paths = sorted(folder.rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'Symlink in sealed data')
    return {str(p.relative_to(folder)): identity(p) for p in paths
            if p.is_file() and p != folder / 'MANIFEST.json'}

def closed(folder, sha):
    require(identity(folder / 'MANIFEST.json')['sha256'] == sha, 'Manifest changed')
    saved = json.loads((folder / 'MANIFEST.json').read_bytes())
    require(saved == members(folder), 'Closed inventory changed')
    return saved

def arrays(path):
    with np.load(path, allow_pickle=False) as saved:
        return {name: saved[name].copy() for name in saved.files}

def save_arrays(path, data):
    with path.open('xb') as stream:
        np.savez_compressed(stream, **data)

def source_gate(sha):
    require(identity(HERE / 'SOURCE_FREEZE.json')['sha256'] == sha, 'Source freeze changed')
    freeze = json.loads((HERE / 'SOURCE_FREEZE.json').read_bytes())
    actual = {name: identity(HERE / name) for name in SOURCES}
    require(freeze['sources'] == actual and freeze['posthoc'] is True, 'Analysis source changed')
    return actual

def score_values(folder, seed, policy, mode, ids):
    saved = arrays(folder / 'per_input' / f'{seed}_{policy}_{mode}.npz')
    require(np.array_equal(saved['id'], ids), 'Input ordering changed')
    for metric in SPANS:
        value = saved[metric]
        require(value.dtype == np.float64 and value.shape == (359,)
                and np.isfinite(value).all(), 'Invalid retained metric')
    return {metric: saved[metric] for metric in SPANS}
