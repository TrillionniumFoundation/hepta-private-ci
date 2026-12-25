"""Freeze evaluation plumbing and requests before fetching any scoring body."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
REMOTE = '/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1/evaluation'


def sha(b): return hashlib.sha256(b).hexdigest()


def enc(x): return (json.dumps(x, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def put(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f: f.write(b)


gen_bytes = (ROOT / 'recovered/GENERATION_RESULT.json').read_bytes()
assert sha(gen_bytes) == '7a981f19a09a1e996e0f4c5863829f1843e0853b2684e0ae12f0ddd92e21ccdc'
generation = json.loads(gen_bytes)
assert generation['status'] == 'COMPLETE_ALL_CANDIDATES_FROZEN'
original_protocol = json.loads((ROOT / 'EXPERIMENT_PROTOCOL.json').read_bytes())
protocol = {
    'schema': 'msp-bw01-evaluation-protocol-v1', 'task': 'B-W01',
    'dataset_revision': original_protocol['dataset_revision'], 'source_commit': original_protocol['source_commit'],
    'asset_index_sha256': original_protocol['asset_index_sha256'],
    'original_checkpoint_sha256': original_protocol['original_checkpoint_sha256'],
    'calibration_sha256': original_protocol['calibration_sha256'],
    'generation_result_sha256': sha(gen_bytes),
    'generation_source_lock_sha256': generation['source_lock_sha256'],
    'main_arms_in_order': original_protocol['main_arms_in_order'],
    'diagnostic_arms_in_order': original_protocol['diagnostic_arms_in_order'],
    'all_arms_in_order': [x['arm'] for x in generation['arms']],
    'candidate_files': [{k: a[k] for k in ('arm', 'candidate', 'candidate_identity_sha256')} for a in generation['arms']],
    'download_paths_in_order': [
        ['track_b/B-W01/evaluation_inputs.pt', 'evaluation_inputs.pt'],
        ['track_b/B-W01/scoring/native_raw_predictions.json', 'native_raw_predictions.json'],
        ['track_b/B-W01/scoring/native_report.json', 'native_report.json']],
    'download_identity': 'Pinned prior five-file API index: exact extent, Git blob or LFS SHA; no extra candidates or HTTP discovery',
    'execution': {'torch_version': '2.13.0+rocm7.14.0', 'numpy_version': '2.4.1',
                  'minimum_MemAvailable_bytes': 3221225472, 'threads': 1,
                  'memory_max_bytes': 2147483648, 'cpu_quota_percent': 50, 'nice': 19,
                  'download_supervisor_seconds': 120, 'evaluation_supervisor_seconds': 120,
                  'download_inner_alarm_seconds': 90, 'evaluation_inner_alarm_seconds': 90},
    'evaluation_rule': 'Load the six presealed candidates. No solver, optimizer, parameter search, or model selection. Each gets original ordered eight unit probes and 32 encoder retention inputs.',
    'original_functions': ['B-W01 adapter load/predict/auxiliary', 'legacy_cold._b1_metrics', 'phase_a_scoring.score_case/healthy_gap_recovery'],
    'explicit_ports': ['Same-node reference/retention assembly in legacy_cold._stage_verify',
                       'Native S_plus arithmetic from msp_b1_source.cold_score'],
    'numerical_scoring': 'Raw SSE, not MSE; same-node official float32 tied-delta healthy reference; original registry 0.95 recovery and exact 32x4 encoder-output retention. Native S_plus separately uses published E_base/E_ceiling.',
    'training_fairness': 'All candidates retain raw quality, numerical recovery and retention scores. LoRA used gradients and cannot pass the zero-gradient method eligibility leaf. Its finite 1000-step reference is not a mathematical gradient upper bound.',
    'diagnostic_eligibility': 'F32-delta arms are separately labeled serialization diagnostics; no formal zero-gradient eligibility or full cold certificate assigned.',
    'data_overlap': 'Sixteen .25/.75 axis calibration probes share the same eight directions with unit evaluation probes. Retention checks encoder code only; no fresh blind test or independent normal task.',
    'arithmetic': 'Main F64 source adaptation. Diagnostic delta is rounded F64->F32->F64 before adding original, still F64 inference.',
    'rank_bound_scope': 'Real arithmetic rank<=4 implies eight-unit reconstruction SSE>=4. Displayed F64 numbers are numerical diagnostics, not outward certificates.',
    'author_cold_harness_reproduced': False, 'physical_namespace_isolation_verified': False,
    'source_replay_at_evaluation': False,
    'nonblind': True, 'public_target_read_for_fitting': False,
    'publication': 'Publish sources, hashes, costs, scores and raw process logs. Original/candidate weights and auxiliary files containing arrays remain private.',
}
files = {'EVALUATION_PROTOCOL.json': enc(protocol),
         'download_evaluation.py': (ROOT / 'download_evaluation.py').read_bytes(),
         'run_evaluation.py': (ROOT / 'run_evaluation.py').read_bytes()}
old_http = (ROOT / 'download_calibration.py').read_text()
tree = ast.parse(old_http)
parts = []
function_names = {'sha', 'save', 'jsave', 'permitted', 'public_url', 'Redirect', 'get'}
for node in tree.body:
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        parts.append(ast.get_source_segment(old_http, node))
    elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'HOSTS' for t in node.targets):
        parts.append(ast.get_source_segment(old_http, node))
    elif getattr(node, 'name', '') in function_names:
        parts.append(ast.get_source_segment(old_http, node))
http = ('"""Exact bounded HTTPS helper functions reused from the recorded calibration intake."""\n' +
        '\n\n'.join(parts) + '\n\nROOT = None\nFETCHES = []\n').encode()
files['http_io.py'] = http
files['PROVENANCE.json'] = enc({'schema': 'msp-bw01-evaluation-plumbing-provenance-v1',
    'source_commit': protocol['source_commit'], 'generation_lock_sha256': generation['source_lock_sha256'],
    'official_module_bytes': 'Loaded from the complete verified generation_v2 vendor snapshot; unchanged.',
    'http_functions': 'AST source segments copied verbatim from download_calibration.py',
    'http_parent_sha256': sha(old_http.encode()),
    'new_host_plumbing': ['download_evaluation.py', 'run_evaluation.py'],
    'not_reproduced': ['Lab physical network namespace', 'Original cold source regeneration harness', '23-task benchmark', 'Editor Agent or provider decision trace'],
    'not_selected_on_scoring_bodies': True})
for name, body in files.items():
    if name.endswith('.py'): ast.parse(body, filename=name)
lock = {'schema': 'msp-bw01-evaluation-source-lock-v1',
        'status_at_freeze': 'BEFORE_EVALUATION_BODY_DOWNLOAD',
        'generation_result_sha256': sha(gen_bytes),
        'files': {n: {'bytes': len(b), 'sha256': sha(b)} for n,b in sorted(files.items())}}
lock_bytes = enc(lock); files['SOURCE_LOCK.json'] = lock_bytes
local = ROOT / 'evaluation'
local.mkdir()
for n,b in files.items(): put(local/n,b)
payload = enc({'files': {n:b.decode() for n,b in sorted(files.items())}})
put(ROOT/'evaluation_payload.json',payload)
prep = json.loads((ROOT/'prepare_source_v2_request.json').read_bytes())
old = json.loads((ROOT/'GENERATION_V2_MANIFEST.json').read_bytes())
prep['idempotency_key'] = 'wsp-r22-msp-bw01-eval-source-prepare-ef7f2d66edc9-v1'
prep['stdin'] = payload.decode()
prep['args'][-1] = prep['args'][-1].replace('/generation_v2', '/evaluation').replace(old['payload_sha256'],sha(payload)).replace(old['source_lock_sha256'],sha(lock_bytes)).replace("(ROOT/'vendor').mkdir(mode=0o700)\n",'')
put(ROOT/'prepare_evaluation_source_request.json',enc(prep))
put(ROOT/'prepare_evaluation_source_bootstrap.py',prep['args'][-1].encode())
base_request = json.loads((ROOT/'generation_v2_request.json').read_bytes())
manifest = {'schema':'msp-bw01-evaluation-requests-manifest-v1', 'status_at_freeze':'PREPARED_BEFORE_EVALUATION_BODY_DOWNLOAD',
    'source_lock_sha256':sha(lock_bytes),'protocol_sha256':sha(files['EVALUATION_PROTOCOL.json']),
    'payload_sha256':sha(payload),'payload_bytes':len(payload),'files':len(files),
    'generation_result_sha256':sha(gen_bytes), 'source_preparation_request_sha256':sha(enc(prep)), 'requests':{}}
for action, filename, suffix in [('intake','download_evaluation.py','eval-intake'),('evaluate','run_evaluation.py','evaluate')]:
    bootstrap = f'''from pathlib import Path
import hashlib,sys
root=Path({REMOTE!r})
source=(root/{filename!r}).read_bytes()
if hashlib.sha256(source).hexdigest()!={sha(files[filename])!r}:raise RuntimeError('evaluation program identity')
if hashlib.sha256((root/'SOURCE_LOCK.json').read_bytes()).hexdigest()!={sha(lock_bytes)!r}:raise RuntimeError('evaluation lock identity')
sys.argv=[str(root/{filename!r}),{sha(lock_bytes)!r}]
exec(compile(source,str(root/{filename!r}),'exec'),{{'__name__':'__main__','__file__':str(root/{filename!r})}})
'''
    req=dict(base_request)
    req.update(args=['-I','-B','-c',bootstrap],cwd=REMOTE,
               idempotency_key='wsp-r22-msp-bw01-'+suffix+'-ef7f2d66edc9-v1',timeout_seconds=120)
    if action=='intake': req['memory_max_bytes']=536870912; req.pop('env',None)
    rb=enc(req);put(ROOT/f'evaluation_{action}_request.json',rb)
    put(ROOT/f'evaluation_{action}_bootstrap.py',bootstrap.encode())
    manifest['requests'][action]={'idempotency_key':req['idempotency_key'],'request_sha256':sha(rb),'program_sha256':sha(files[filename])}
put(ROOT/'EVALUATION_MANIFEST.json',enc(manifest))
print(json.dumps(manifest,indent=2,sort_keys=True))
