"""Freeze one norm diagnostic without numerical execution."""
from pathlib import Path
import ast
import copy
import hashlib
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OLD = ROOT / 'rank4_candidate_v75'


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(name, obj):
    with (HERE / name).open('x') as handle:
        json.dump(obj, handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write('\n')


q = copy.deepcopy(json.loads((OLD / 'PROTOCOL_FROZEN.json').read_bytes()))
q['schema'] = 'hepta.fixed-dual-actual-parent-norm-protocol.v1'
q['key'] = 'wsp601614-pocket4-fixed-dual-actual-parent-norm-workspace-v75'
q['candidate_actual_root'] = str(OLD / 'actual')
q['head_original_root'] = str(ROOT / 'original_head_archive_v75/head_original_words')
paths = {Path(item['path']) for item in q['bound_files']}
paths.update(HERE / n for n in ('norm_worker.py', 'local_entry.py', 'build_protocol.py', 'METHOD_BEFORE_EXECUTION_ZH.md'))
paths.update(OLD / n for n in ('SOURCE_FREEZE.json', 'PROTOCOL_FROZEN.json'))
paths.update(OLD / 'actual' / n for n in ('RESULT.json', 'TERMINAL.json', 'OUTPUT_INDEX.json',
    'CURRENT_RESPONSE_EXACT.json', 'PARENT_RESPONSE_EXACT.json', 'SVD_VT.f64le', 'SVD_S.f64le', 'CANDIDATE_RANK4.safetensors'))
paths.update(Path(q['head_original_root']).glob('*.f32le'))
paths.add(ROOT / 'original_head_archive_v75/HEAD_ORIGINAL_RETRIEVAL.json')
q['bound_files'] = [pin(p) for p in sorted(paths)]
q['operation_caps'] = {'exact_integer_product_terms': 3713217, 'numpy_matmul_calls': 3,
                       'numpy_matmul_scalar_product_terms': 2044416, 'svd_calls': 0}
q['operation_count_scope'] = 'listed exact product/square terms and NumPy matrix scalar product terms, not total arithmetic or FLOPs; rational arithmetic, roots, casts and hashing included in actual time'
q['execution']['task_pycache_prefix'] = str(HERE / 'unused_pycache')
q['scientific_contract'] = {
    'target': 'E K = R; E = base_four_rows + ideal_D - actual_parent_effective_four_rows; R = (base-parent)K + [parent_BA_G,current_BA_N]',
    'K_shape': [768, 504], 'K_order': 'ACT280 then PRICE224',
    'witness_count': 1, 'witness_rule': 'Y = (F64(exact R) @ saved_VT.T / saved_s**2) @ saved_VT; no alternative',
    'exact_verification': 'saved F64 witness interpreted as exact dyadic; numerator and denominator computed with original F32 K and exact R using integers',
    'approximate_contract_epsilon': '1/1000', 'approximate_norm_bounds': 'ceil integer square roots produce conservative rational bound',
    'exact_norm_reference': 'full actual parent F32 stored weight arrays, not ideal B_parent A_parent',
    'candidate_count': 0, 'existing_candidate_count_analyzed': 1, 'candidate_rank': 4,
    'actual_CPU_products': 'NumPy F32 B@A once then F32 frozen-base addition once',
    'CPU_reference_is_Pocket4_ROCm': False,
    'rounding_bridge_conditions': 'ordinary nearest-even F32 with gradual underflow, no overflow, no reduced-precision products; <=8 rounds per dot plus one base add',
    'ideal_universal_bound_is_machine_universal_bound': False,
    'coarse_candidate_checks': 'ideal_squared>1 and rounding_squared<1e-6 and budget_squared<.01',
    'diagnosis_after_observed_candidate': True, 'retroactive_test_or_scoring_change': False,
    'layer_relative_limit': '1/200', 'global_relative_limit': '1/400',
    'new_HIA': 0, 'new_data': 0, 'new_full_model_forward': 0, 'new_training': 0, 'new_svd': 0,
    'production_mutation': 0, 'production_loader_compatible': False, 'quality_qualification': False,
    'no_alternative_solver_witness_or_retry': True}
q['history']['prior_candidate_reexecuted'] = False
q['history']['original_head_retrieval'] = 'same-version Library outer/nested archive, all eleven frozen manifest hashes matched; no device resampling'
q['output']['journal_fsync'] = 'each explicit operation boundary and final close'
for p in (HERE / 'norm_worker.py', HERE / 'local_entry.py'):
    ast.parse(p.read_text(), filename=str(p))
assert 4*768*504 + 4*504*768 + 2016+3072+1+2016+768*768+768+512+12288+3072+3072 == q['operation_caps']['exact_integer_product_terms']
assert 2*4*504*504 + 4*4*768 == q['operation_caps']['numpy_matmul_scalar_product_terms']
write('PROTOCOL_FROZEN.json', q)
write('SOURCE_FREEZE.json', {'schema': 'hepta.fixed-dual-source-freeze.v1',
    'wrapper': {k: v for k, v in pin(HERE / 'local_entry.py').items() if k != 'path'},
    'protocol': {k: v for k, v in pin(HERE / 'PROTOCOL_FROZEN.json').items() if k != 'path'},
    'state': 'FROZEN_SOURCES_NO_NUMERICAL_EXECUTION', 'source_AST_checks': 2,
    'static_integer_count_checks': 2, 'science_calls': 0})
print(json.dumps({'protocol': pin(HERE / 'PROTOCOL_FROZEN.json'), 'source_bound_files': len(paths), 'new_scientific_execution': 0}))
