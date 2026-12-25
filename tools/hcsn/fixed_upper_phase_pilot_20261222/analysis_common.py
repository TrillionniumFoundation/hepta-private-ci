"""Pinned read-only access to the five completed phase pilot artifacts."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
SEEDS = (11, 29, 47, 71, 101)
COMMIT = '584d0060d1eb6c97df0f05bbf76b2685d8fb9352'
PROTOCOL_SHA = '4befadfe60e0246ac78ab2f23a97ce3209b152a6b3f9727556907483ae834303'
RUNNER_SHA = 'ca69a31573ab403ba7345e7a03f2d456d58dd00c03d8558103ec6e11a9138920'
BASE_AUDITOR_SHA = '6d337122126056f582d2ce80f115d33f7f740a1a6afcaf9c4933e8fcd8b25bac'
ARTIFACTS = {
    "11": "664a83f2e87855c108c288beaa277e4a4195e56786cf906ea36bd0ece1f0ff0f",
    "29": "d71513fc1d9ae836041dc27f82a6337d46214d6601354ccc97adfbd19d2b8314",
    "47": "6f799c6907e80b104d5db2ceb640a636e759afa42e62946cee7955fda47967cb",
    "71": "463f169a1abe1ed5d235ae9b10ed7bf9d28a816cff0f4ad9ddfa425c37eace0b",
    "101": "277ed3fbce8f5c8487481c61ec248c90d8e244419514b10bced5d54c3857d113"
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


path = BASE/'fixed_upper_pilot_20261222/audit_results.py'
if sha(path.read_bytes()) != BASE_AUDITOR_SHA:
    raise ValueError('independent archive/algebra helper changed')
loader = importlib.util.spec_from_file_location('phase_saved_archive_helpers', path)
base = importlib.util.module_from_spec(loader)
sys.modules[loader.name] = base
loader.loader.exec_module(base)


def protocol():
    raw = (HERE/'PROTOCOL.json').read_bytes()
    if sha(raw) != PROTOCOL_SHA:
        raise ValueError('original phase protocol changed')
    spec = base.strict_json(raw)
    expected = {**spec['dependencies'], 'fixed_upper_phase_pilot_20261222/PROTOCOL.json': PROTOCOL_SHA,
                'fixed_upper_phase_pilot_20261222/run_seed.py': RUNNER_SHA}
    if not all(sha((BASE/name).read_bytes()) == value for name, value in expected.items()):
        raise ValueError('original qualified phase source changed')
    return spec, expected


def load_seed(seed):
    if seed not in SEEDS:
        raise ValueError('unregistered phase seed')
    spec, source_ids = protocol()
    path = HERE/'results'/('PHASE_SEED_'+str(seed)+'.zip')
    if path.stat().st_size > base.LIMIT:
        raise ValueError('phase archive exceeds 16 MiB')
    raw = path.read_bytes()
    if sha(raw) != ARTIFACTS[str(seed)]:
        raise ValueError('original phase artifact identity changed')
    members = base.read_zip(raw)
    if set(members) != {'RESULTS.json', 'TRACE.json', 'PARAMETERS.npz', 'OUTPUTS.npz'}:
        raise ValueError('unexpected phase artifact members')
    result = base.strict_json(members['RESULTS.json'])
    trace = base.strict_json(members['TRACE.json'])
    parameters = base.read_npz(members['PARAMETERS.npz'])
    outputs = base.read_npz(members['OUTPUTS.npz'])
    if result['status'] != 'completed' or result['seed'] != seed:
        raise ValueError('the candidate requires each original completed fixed seed')
    if result['frozen_commit'] != COMMIT or result['protocol_sha256'] != PROTOCOL_SHA:
        raise ValueError('original phase frozen identity differs')
    if result['source_sha256'] != source_ids:
        raise ValueError('original phase source map differs')
    if result['output_sha256'] != {k: sha(v) for k, v in members.items() if k != 'RESULTS.json'}:
        raise ValueError('original phase payload integrity differs')
    manifest_raw = (BASE/'fixed_upper_pilot_20261222/data/DATA_MANIFEST.json').read_bytes()
    if sha(manifest_raw) != base.MANIFEST_SHA or result['data_manifest'] != base.strict_json(manifest_raw):
        raise ValueError('original public data provenance differs')
    for name, descriptor in result['input_arrays'].items():
        value = outputs[name]
        if list(value.shape) != descriptor['shape'] or str(value.dtype) != descriptor['dtype']:
            raise ValueError('saved public input shape/dtype differs')
        if sha(np.ascontiguousarray(value).tobytes()) != descriptor['sha256']:
            raise ValueError('saved public input bytes differ')
    return dict(seed=seed, artifact_sha256=sha(raw), protocol=spec, result=result,
                trace=trace, parameters=parameters, outputs=outputs)


def common_identity():
    return dict(phase_commit=COMMIT, phase_protocol_sha256=PROTOCOL_SHA,
                phase_runner_sha256=RUNNER_SHA, original_artifacts=ARTIFACTS,
                helper_sha256=sha(Path(__file__).read_bytes()), base_auditor_sha256=BASE_AUDITOR_SHA)
