"""Prepare one runtime-import amendment; preserve all first-attempt bytes."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
OLD = ROOT / 'generation'
NEW = ROOT / 'generation_v2'
REMOTE_OLD = '/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/generation'
REMOTE = REMOTE_OLD + '_v2'


def sha(b): return hashlib.sha256(b).hexdigest()


def enc(x): return (json.dumps(x, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def put(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f: f.write(body)


old_lock_bytes = (OLD / 'SOURCE_LOCK.json').read_bytes()
assert sha(old_lock_bytes) == 'b5c5df4cbd9c3769d2875509fa1d0729f761b3c5eb401c3949398276cd5daed7'
old_lock = json.loads(old_lock_bytes)
files = {}
for name, info in old_lock['files'].items():
    body = (OLD / name).read_bytes()
    assert len(body) == info['bytes'] and sha(body) == info['sha256']
    files[name] = body
needle = b'    import torch\n    from torch import nn\n'
assert files['run_generation.py'].count(needle) == 1
files['run_generation.py'] = files['run_generation.py'].replace(needle,
    b'    import torch\n    # Trusted runtime initialization precedes candidate-only audit hooks.\n    import torch._dynamo\n    from torch import nn\n')
ast.parse(files['run_generation.py'])
files['RUNTIME_IMPORT_AMENDMENT.json'] = enc({
    'schema': 'msp-bw01-runtime-import-amendment-v1',
    'prior_source_lock_sha256': sha(old_lock_bytes),
    'prior_job_id': '1a282e11506-774e-d13', 'prior_terminal_state': 'failed', 'prior_exit_code': 1,
    'prior_failure_sha256': '14c3054b49679f524006c5b81f0874b74538f1348e74f2fec288a3c8de096ed7',
    'prior_raw_stderr_sha256': '4cbb17aa36eafe285466f12ea06ce3d182bdd18b2540c32a1ebb8cb048ceeb21',
    'reason': 'Official ZeroGradientAudit intercepts torch.enable_grad during lazy Torch Dynamo/FSDP module initialization at the first direct encoder call.',
    'change': 'Import the already pinned torch._dynamo before installing any candidate audit hooks. No model or calibration forward is added by this import.',
    'unmodified_official_sources': True, 'same_protocol_bytes': True,
    'candidate_or_hyperparameter_changes': False, 'evaluation_or_scoring_bodies_read': False,
    'prior_candidate_generation': 'Original no-op arm completed. Official direct failed before feature forward returned and before solve; no LoRA step ran.',
    'scope': 'Host compatibility amendment; not a change to the released editor, solver, training reference, audit, checkpoint, or calibration.',
})
lock = dict(old_lock)
lock['files'] = {n: {'bytes': len(b), 'sha256': sha(b)} for n, b in sorted(files.items())}
lock['runtime_import_amendment'] = 'RUNTIME_IMPORT_AMENDMENT.json'
lock_bytes = enc(lock)
files['SOURCE_LOCK.json'] = lock_bytes
NEW.mkdir()
for name, body in files.items(): put(NEW / name, body)
payload = enc({'files': {n: b.decode() for n, b in sorted(files.items())}})
put(ROOT / 'generation_v2_payload.json', payload)
old_manifest = json.loads((ROOT / 'GENERATION_MANIFEST.json').read_bytes())
prep = json.loads((ROOT / 'prepare_source_request.json').read_bytes())
prep['idempotency_key'] = 'wsp-r22-msp-bw01-source-prepare-ef7f2d66edc9-v2'
prep['stdin'] = payload.decode()
prep['args'][-1] = prep['args'][-1].replace(REMOTE_OLD, REMOTE).replace(old_manifest['payload_sha256'], sha(payload)).replace(old_manifest['source_lock_sha256'], sha(lock_bytes))
gen = json.loads((ROOT / 'generation_request.json').read_bytes())
gen['idempotency_key'] = 'wsp-r22-msp-bw01-generate-ef7f2d66edc9-v2'
gen['cwd'] = REMOTE
gen['args'][-1] = gen['args'][-1].replace(REMOTE_OLD, REMOTE).replace(old_manifest['runner_sha256'], sha(files['run_generation.py'])).replace(old_manifest['source_lock_sha256'], sha(lock_bytes))
prep_bytes, gen_bytes = enc(prep), enc(gen)
put(ROOT / 'prepare_source_v2_request.json', prep_bytes)
put(ROOT / 'generation_v2_request.json', gen_bytes)
put(ROOT / 'prepare_source_v2_bootstrap.py', prep['args'][-1].encode())
put(ROOT / 'generation_v2_bootstrap.py', gen['args'][-1].encode())
manifest = {'schema': 'msp-bw01-generation-request-manifest-v2',
    'status_at_freeze': 'PREPARED_NOT_SUBMITTED', 'files': len(files),
    'source_lock_sha256': sha(lock_bytes), 'runner_sha256': sha(files['run_generation.py']),
    'protocol_sha256': sha(files['EXPERIMENT_PROTOCOL.json']),
    'payload_bytes': len(payload), 'payload_sha256': sha(payload),
    'source_preparation_request_sha256': sha(prep_bytes), 'generation_request_sha256': sha(gen_bytes),
    'model_generation_key': gen['idempotency_key'], 'main_arms': 4, 'serialization_diagnostics': 2,
    'training_steps': 1000, 'all_candidates_retained': True,
    'prior_failed_job': '1a282e11506-774e-d13', 'runtime_amendment_only': True}
put(ROOT / 'GENERATION_V2_MANIFEST.json', enc(manifest))
print(json.dumps(manifest, indent=2, sort_keys=True))
