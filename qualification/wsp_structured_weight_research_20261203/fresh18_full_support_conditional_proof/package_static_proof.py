"""Create-only byte/metadata evidence for a source-level theorem, not science."""
from pathlib import Path
import hashlib
import json
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
start_cpu, start_wall = time.process_time(), time.perf_counter()
SEM = Path('/tmp/wsp-20a6-neuron/fresh128_native_v1/reference/original/source/tools/hcsn/wsp_20261122_next')
NATIVE = Path('/tmp/wsp-20a6-runtime/strict_source/crates/weight-program-native')
REVIEWED = Path('/tmp/wsp-20a6-runtime/integration_source/crates/weight-program-native')
CTMC = Path('/tmp/wsp-20a6-neuron/ctmc_physical_chain_v1')
MODEL = Path('/tmp/wsp-20a6-runtime/qualification/producer_semantics_20261202/original_v6_recovered/common/models/fit_11/ORIGINAL/KEEP/MODEL.json')

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def write(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with (ROOT / name).open('xb') as f:
        f.write(raw)
    return raw

paths = {
    'THEOREM_FOR_REVIEW_ZH.md': ROOT/'THEOREM_FOR_REVIEW_ZH.md',
    'package_static_proof.py': Path(__file__).resolve(),
    'FRESH18_V2_ORIGINAL_PROTOCOL.json': Path('/tmp/wsp-20a6-literature-recovery/fresh18_design_v2_lossless_dyadic/PROTOCOL_FOR_REVIEW.json'),
    'FRESH128_ORIGINAL_PROTOCOL.json': Path('/tmp/wsp-20a6-neuron/fresh128_native_v1/PROTOCOL_FOR_REVIEW.json'),
    'fresh128_native.py': Path('/tmp/wsp-20a6-neuron/fresh128_native_v1/fresh128_native.py'),
    'SOURCE_AUTHORITY.json': Path('/tmp/wsp-20a6-neuron/fresh128_native_v1/reference/original/SOURCES.json'),
    'CTMC_ACTUAL_RESULT.json': CTMC/'actual_v1/scientific/RESULT.json',
    'CTMC_ACTUAL_SUMMARY.json': CTMC/'safe_publication/SUMMARY.json',
    'CTMC_ORIGINAL_PROTOCOL.json': CTMC/'PROTOCOL_FROZEN.json',
    'KEEP_MODEL.private.json': MODEL,
}
for name in ('checked_replay', 'joint_deploy', 'joint_task', 'legacy_task', 'planning', 'run_head_edit'):
    paths['semantic/'+name+'.py'] = SEM/'semantic'/(name+'.py')
for name in ('data_contract', 'own_context', 'public_sampling', 'value_graph'):
    paths['vendor/'+name+'.py'] = SEM/'vendor'/(name+'.py')
native_members = [
    'src/full_network_hidden.rs', 'src/full_network_views.rs',
    'kernels/tanh/src/lib.rs', 'kernels/tanh/src/coefficients.rs',
    'kernels/exp/src/lib.rs', 'kernels/exp/src/constants.rs',
]
equal = {}
for name in native_members:
    paths['native_source/'+name] = NATIVE/name
    equal[name] = (NATIVE/name).read_bytes() == (REVIEWED/name).read_bytes()
if not all(equal.values()):
    raise ValueError('strict source differs from fully read integration copy')
raws = {name: path.read_bytes() for name, path in paths.items()}
if pin(raws['KEEP_MODEL.private.json'])['sha256'] != 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b':
    raise ValueError('original model identity')
ctmc = json.loads(raws['CTMC_ACTUAL_RESULT.json'])
if ctmc['status'] != 'COMPLETE_ALL12_WITHIN_FIXED_INTERVAL_GATES' or ctmc['all_gates_pass'] is not True or len(ctmc['tables']) != 12:
    raise ValueError('completed all12 CTMC receipt required')
model = json.loads(raws['KEEP_MODEL.private.json'])
old_proto = json.loads(raws['FRESH128_ORIGINAL_PROTOCOL.json'])
literal = {
    'scope': 'Decode existing metadata/literal words only; no matrix, scientific function, new bound verification or sampler call',
    'domains': old_proto['domains'],
    'prior_distances': old_proto['prior_distances'],
    'stored_confusion_f64_words': [[struct.pack('>d', x).hex() for x in row] for row in model['confusion']],
    'stored_confusion_decimal_roundtrip': model['confusion'],
    'coordinates': model['coordinates'],
    'stored_table_prior_receipt_records': [
        {'drive': t['drive'], 'duration': t['duration'],
         'minimum': next(g['minimum'] for g in t['gates'] if g['name'] == 'stored_entries_nonnegative'),
         'row_mass_defect': next(g['value'] for g in t['gates'] if g['name'] == 'stored_table_row_mass_defect')}
        for t in ctmc['tables']
    ],
}
raws['LITERAL_PRIOR_RECEIPT_METADATA.json'] = write('LITERAL_PRIOR_RECEIPT_METADATA.json', literal)
binding = {
    'schema': 'hepta-fresh18-support-static-bindings-v1',
    'status': 'PURE_THEOREM_FOR_REVIEW_NOT_NEW_SCIENCE',
    'strict_sources_identical_to_fully_read_integration_sources': equal,
    'files': {name: dict(path=str(paths[name]), **pin(raw)) for name, raw in raws.items() if name in paths},
    'literal_metadata': pin(raws['LITERAL_PRIOR_RECEIPT_METADATA.json']),
}
raws['SOURCE_BINDING.json'] = write('SOURCE_BINDING.json', binding)
scope = {
    'schema': 'hepta-fresh18-support-static-scope-v1',
    'status': 'REVIEW_REQUIRED_NO_CI_ENABLED',
    'original_fresh18_v2_modified': False,
    'new_entropy_worlds_NN_DP_optimizer_or_policy_evaluations': 0,
    'scientific_module_imports_or_function_calls': 0,
    'new_interval_or_constant_verifier_executions': 0,
    'new_model_or_target_implementation': False,
    'proof': 'Conditional full-support probability/X/value domain; proposed fixed-Rust total primitive policy; unconditional coverage with full-domain failure report',
    'arbitrary_BLAS_domain_proved': False,
    'NumPy_native_all_input_word_parity_proved': False,
    'native_tanh_abs_le_1_all_input_proved': False,
    'OS_or_wall_always_completes_claim': False,
    'conditional_on_completion_95pct_coverage_claim': False,
    'metadata_cost_through_snapshot': {'CPU_seconds': time.process_time()-start_cpu,
        'wall_seconds': time.perf_counter()-start_wall,
        'scope': 'This metadata packager after imports through scope construction only, excludes static review and final archive/hash work'},
}
raws['STATIC_SCOPE.json'] = write('STATIC_SCOPE.json', scope)
full_path = ROOT/'Fresh18_Support_Theorem_COMPLETE_FOR_REVIEW_v1.zip'
with zipfile.ZipFile(full_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name, raw in sorted(raws.items()):
        z.writestr(name, raw)
safe_names = ['THEOREM_FOR_REVIEW_ZH.md', 'SOURCE_BINDING.json', 'STATIC_SCOPE.json', 'LITERAL_PRIOR_RECEIPT_METADATA.json', 'package_static_proof.py']
safe = ROOT/'safe_publication'
safe.mkdir(exist_ok=False)
for name in safe_names:
    with (safe/name).open('xb') as f:
        f.write(raws[name])
safe_path = ROOT/'Fresh18_Support_Theorem_SAFE_FOR_REVIEW_v1.zip'
with zipfile.ZipFile(safe_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name in sorted(safe_names):
        z.writestr(name, raws[name])
archives = {}
for path in (full_path, safe_path):
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if z.read(name) != raws[name]:
                raise ValueError('archive byte mismatch')
    archives[path.name] = dict(path=str(path), **pin(path.read_bytes()))
write('ARCHIVE_BINDING.json', archives)
print(json.dumps({'archives': archives, 'theorem': pin(raws['THEOREM_FOR_REVIEW_ZH.md']), 'scope': pin(raws['STATIC_SCOPE.json'])}, sort_keys=True))
