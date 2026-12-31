"""Pinned original artifacts and source checks for a separately frozen trial."""
import hashlib
import json
from pathlib import Path
import numpy as np

EXPECTED = {
    'input': 'e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592',
    'input_manifest': 'd5100e2448079a733856c23e1a584c63e2b8979d19a3f0f1d186a8ce6aaf1fa4',
    'protocol': '0609046a97db2bb0aff7c5ab42ff213382f828871a74ff0614d53d3cd6c1b239',
    'source_manifest': 'ee21f45ea84ede19bf63448487365e7158e3fdf54a838f6bbae4f562c1cd483d',
    'seal': '1b0b2b811e6233bab1b5ab0abba6c6554f945c7be254edb66c1805087d3164f3',
    'candidate': '45c1ea6c5aaa838b2c709e85dbbaab25ccd04129b92a3d514248bf82ea48e80c',
    'analytic': 'e698ea5a5e3697c9ce0dadb83aef0fe3c3d763f79706df6661b82b50fc728b19',
    'result': 'ed0b71c82ee5249d91d657635b47e115231dc4f4898a98314e453224a3b369ee',
    'candidate_manifest': '6616a9e00a3eae306dd9ffbf357574f88650264e69018e0ed488caac68f75733'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def record(path):
    return {'name': path.name, 'bytes': path.stat().st_size, 'sha256': sha(path)}


def array_records(values):
    return {name: {'shape': list(a.shape), 'dtype': str(a.dtype),
        'sha256': hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}
        for name, a in sorted(values.items())}


def bind(args, executing_modules):
    if args.freeze.is_symlink() or sha(args.freeze) != args.freeze_sha256:
        raise ValueError('new freeze identity mismatch')
    freeze = json.loads(args.freeze.read_text())
    if freeze['schema'] != 'hepta.rank2-direct.freeze.v1' or freeze['parent'] != EXPECTED:
        raise ValueError('new freeze parent/schema mismatch')
    if freeze['qualification']['passed'] is not True:
        raise ValueError('synthetic qualification required')
    paths = {'new_freeze': args.freeze, 'input': args.input,
        'input_manifest': args.original_source/'GELU_INPUT_MANIFEST.json',
        'protocol': args.original_source/'JOINT_SCALE_PROTOCOL.json',
        'source_manifest': args.original_source/'JOINT_SCALE_SOURCE_MANIFEST.json'}
    for key, suffix in [('seal', 'CONSTRUCTION_SEAL.json'),
        ('candidate', 'CANDIDATE.private.npz'), ('analytic', 'ANALYTIC.private.npz'),
        ('result', 'CONSTRUCTION_RESULTS.json'), ('candidate_manifest', 'CANDIDATE_MANIFEST.json')]:
        paths[key] = args.construction/('JOINT_SCALE_'+suffix)
    for key, expected in EXPECTED.items():
        if paths[key].is_symlink() or sha(paths[key]) != expected:
            raise ValueError('fixed parent bytes changed: '+key)
    for label, root, rows in [('new_source', Path(__file__).parent, freeze['files']),
        ('parent_source', args.original_source,
         json.loads(paths['source_manifest'].read_text())['files'])]:
        seen = set()
        for item in rows:
            rel = Path(item['path'])
            if rel.is_absolute() or '..' in rel.parts or str(rel) in seen:
                raise ValueError('unsafe/repeated source path')
            seen.add(str(rel))
            path = root/rel
            if path.is_symlink() or path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
                raise ValueError('source mismatch: '+label+':'+str(rel))
            paths[label+':'+str(rel)] = path
    listed = {p.resolve() for p in paths.values()}
    if any(Path(module.__file__).resolve() not in listed for module in executing_modules):
        raise ValueError('executing module not frozen')
    return freeze, paths
