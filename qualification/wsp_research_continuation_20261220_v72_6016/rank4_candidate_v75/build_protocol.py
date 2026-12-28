"""Freeze source and data identities only; never import a numerical dependency."""
import ast
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'rank4_workspace_v75'


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    with (HERE / name).open('x') as handle:
        json.dump(value, handle, sort_keys=True, indent=2, ensure_ascii=False)
        handle.write('\n')


for name in ('candidate_worker.py', 'local_entry.py'):
    ast.parse((HERE / name).read_text(), filename=name)
old = json.loads((PRIOR / 'frozen/PROTOCOL_FROZEN.json').read_bytes())
paths = [HERE / 'local_entry.py', HERE / 'candidate_worker.py', HERE / 'build_protocol.py',
         PRIOR / 'frozen/PROTOCOL_FROZEN.json', PRIOR / 'actual/RESULT.json', PRIOR / 'actual/TERMINAL.json']
paths += [PRIOR / 'inputs' / item['name'] for item in old['inputs'].values()]
paths += [PRIOR / 'frozen' / item['name'] for item in old['sources'].values()]
for item in old['inputs'].values():
    actual = pin(PRIOR / 'inputs' / item['name'])
    assert all(actual[key] == item[key] for key in ('bytes', 'sha256'))
protocol = {
    'schema': 'pocket4.fixed-rank4-candidate-protocol.v1',
    'key': 'wsp601614-pocket4-rank4-single-svd-candidate-workspace-v75',
    'state': 'FROZEN_SOURCES_NO_NUMERICAL_EXECUTION',
    'original_source_root': str(PRIOR / 'frozen'),
    'original_input_root': str(PRIOR / 'inputs'),
    'original_protocol': str(PRIOR / 'frozen/PROTOCOL_FROZEN.json'),
    'prior_rank_result': str(PRIOR / 'actual/RESULT.json'),
    'prior_rank_terminal': str(PRIOR / 'actual/TERMINAL.json'),
    'python_executable': pin(Path(sys.executable).resolve()),
    'bound_files': [pin(path) for path in sorted(set(paths))],
    'scientific_contract': {
        'K_shape': [768, 504], 'K_order': 'ACT280 then PRICE224',
        'current_profile_rank': 2, 'isolated_candidate_rank': 4,
        'fixed_B': 'horizontal concatenation of original current B and parent B',
        'baseline_F': 'vertical concatenation of current A and two zero rows',
        'exact_real_delta_target': 'T = [[-A_current G, 0], [A_parent G, 0]]',
        'solver': 'one untruncated full_matrices=False SVD K=U diag(s) VT; delta=(T VT.T / s) U.T',
        'target_rounding': 'A_current K and A_parent K from exact integer F32 products, then one binary64 conversion',
        'numpy_rank_threshold': 'max(K.shape)*eps64*s_max for descriptive reporting only; never used for truncation',
        'no_alternative_solver_or_retry': True, 'candidate_count': 1,
        'F32_storage': 'round candidate F64 A once to F32; retain original B words in fixed join',
        'exact_reference': 'finite F32 x -> integer 2^149*x; inner products scaled 2^-298, outer responses 2^-447',
        'exact_contract': 'candidate B A G equals parent B A G and candidate B A N equals current B A N',
        'exact_nonzero_residual': 'reported honestly; no tolerance substituted for exact equality',
        'CPU_F32_reference': 'NumPy two products on each original 7x768 sample, four predeclared variants',
        'variants': ['current_rank2', 'parent_rank2', 'expanded_current_rank4', 'candidate_rank4'],
        'CPU_reference_is_Pocket4_ROCm': False, 'base_weight_and_bias_evaluated': False,
        'production_norm_gate_evaluated': False, 'production_loader_compatible': False,
        'packets': ['BASELINE_RANK4.safetensors', 'CANDIDATE_RANK4.safetensors'],
        'other_four_factors': 'all original current words and shapes unchanged',
        'original_parameters': 2379, 'expanded_parameters': 3923,
        'new_full_model_forward': 0, 'new_training': 0, 'new_HIA': 0, 'new_data': 0,
        'production_mutations': 0, 'quality_qualification': False},
    'operation_caps': {'svd_calls': 1, 'exact_integer_product_terms': 3112704,
        'numpy_matmul_calls': 589, 'numpy_matmul_scalar_product_terms': 531657984},
    'operation_count_scope': 'explicit matrix scalar product terms; not total arithmetic or FLOPs; SVD internals, casts and reductions separately uncounted but included in actual time',
    'execution': {'scope': 'isolated current workspace process, not HeptaRuntime cloud qualification',
        'CPU_cooperative_seconds': 40, 'CPU_soft_hard_seconds': [45, 46],
        'wall_cooperative_seconds': 55, 'alarm_seconds': 60,
        'outer_TERM_seconds': 65, 'outer_KILL_grace_seconds': 2,
        'AS_bytes': 1073741824, 'FSIZE_bytes': 4194304, 'NOFILE': 64,
        'CORE_bytes': 0, 'single_CPU': True, 'nice': 15,
        'network': False, 'new_subprocesses': False, 'dependency_installations': 0,
        'task_pycache_prefix': str(HERE / 'unused_pycache'),
        'task_pycache_prefix_must_be_absent_and_writes_disabled': True},
    'output': {'each_file_bytes': 4194304, 'nonjournal_total_bytes': 16777216,
        'nonjournal_file_count': 48, 'journal_bytes': 1048576, 'journal_events': 2048,
        'journal_fsync': 'SVD boundaries and final close; complete unbuffered writes for other events',
        'hard_termination_can_leave_partial_evidence': True},
    'history': {'old_cloud_outcomes_reclassified': False, 'old_modular_rank_reexecuted': False}
}
assert 8*504*768 + (4*2+4*2+4*4)*504 == 3112704
terms = 2*768*504*504 + 504**3
terms += 4*504*504 + 4*504*768
terms += 4*(4*768*504)
terms += (4*4*768 + 4*2*768 + 4*4*768 + 4*4*504)
terms += 2*72*7*(768*2+2*4) + 2*72*7*(768*4+4*4)
assert terms == 531657984
save('PROTOCOL_FROZEN.json', protocol)
wrapper, frozen = pin(HERE/'local_entry.py'), pin(HERE/'PROTOCOL_FROZEN.json')
save('SOURCE_FREEZE.json', {'schema': 'rank4-single-svd-source-freeze-v75',
    'wrapper': {key: wrapper[key] for key in ('bytes','sha256')},
    'protocol': {key: frozen[key] for key in ('bytes','sha256')},
    'worker': pin(HERE/'candidate_worker.py'), 'numerical_executions': 0,
    'parse_checks': 2, 'independent_count_formula_checks': 2})
print(json.dumps({'protocol': frozen, 'wrapper': wrapper,
                  'worker': pin(HERE/'candidate_worker.py'), 'numerical_executions': 0}))
