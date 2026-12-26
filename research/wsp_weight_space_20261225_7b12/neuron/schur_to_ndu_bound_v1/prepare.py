"""Freeze finite certificate audit without running its algebra or any model."""
from pathlib import Path
import ast
import hashlib
import json
import os
import zipfile


ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1]
ORIGINAL = BASE / 'root/neurocrispr_e6_v1'
NDU = BASE / 'root/ndu_source_f622'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def raw_json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def put(name, value):
    raw = value if type(value) is bytes else raw_json(value)
    with (ROOT / name).open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(raw)


def main():
    if (ROOT / 'RUN_INTENT.json').exists() or (ROOT / 'run').exists():
        raise ValueError('cannot prepare over an execution')
    original_freeze = json.loads((ORIGINAL / 'SOURCE_FREEZE.json').read_bytes())
    for name, expected in original_freeze['sources'].items():
        if pin((ORIGINAL / name).read_bytes()) != expected:
            raise ValueError('original frozen scientific source changed')
    archive_root = Path(original_freeze['archive_root'])
    deploy = archive_root / 'materials/source_closure/selected/event/inputs/original_sources/joint_deploy.py'
    task = deploy.with_name('joint_task.py')
    for path in [deploy, task]:
        relative = str(path.relative_to(archive_root))
        if pin(path.read_bytes()) != original_freeze['original_sources'][relative]:
            raise ValueError('original Actor/task source identity')
    source_map = {'schema': 'hepta-schur-to-ndu-source-map-v1',
        'actual_completed_experiment': {'source': {'path': str(ORIGINAL / 'study.py'), **pin((ORIGINAL / 'study.py').read_bytes())},
            'freeze': pin((ORIGINAL / 'SOURCE_FREEZE.json').read_bytes()),
            'result': {'path': str(ORIGINAL / 'run/RESULT.json'), **pin((ORIGINAL / 'run/RESULT.json').read_bytes())},
            'aggregates': {'path': str(ORIGINAL / 'run/AGGREGATES.json'), **pin((ORIGINAL / 'run/AGGREGATES.json').read_bytes())}},
        'original_head': {'path': str(deploy), **pin(deploy.read_bytes()),
            'functions': ['NumpyPolicy.sigmoid', 'NumpyPolicy.predict'],
            'map': 'STOP0; three raw continuation logits; belief=clipped sigmoid(logit4); SUBMIT scores +/- (2p-1).'},
        'original_task': {'path': str(task), **pin(task.read_bytes()),
            'functions': ['validate_public', 'legal', 'successor', 'evaluate_terminal'],
            'scope': 'Each continuation advances tick; root has at most7 calls. Generic validation requires nonnegative finite fees,not a universal fee<=2.'},
        'NDU_revision': 'f622f20194c13ee831f7376ad4ae4e8c430f9033',
        'NDU_sources': {name: {'path': str(NDU / name), **pin((NDU / name).read_bytes())}
                        for name in ['NDU_FBSDE_SPEC.md', 'RECURSIVE_UTILITY.md', 'sngr_graph_shadow.rs']},
        'NDU_boundary': 'Spec is not implementation; recursive path is clipped additive discount; shadow graph is additive chance/max. General nonlinear Lipschitz hypotheses remain unmeasured.',
        'preparation_model_DP_gradient_solver_calls': [0] * 4}
    put('SOURCE_MAP.json', source_map)
    order = ['parent_f64', 'parent_f32_roundtrip']
    for size in [1, 4, 8]:
        for method in ['uncompensated', 'compensated']:
            for precision in ['f64', 'f32_roundtrip']:
                order.append(method + '_r%d_' % size + precision)
    members = {}
    raw_members = {}
    for name in ['SELECTION.json', 'CANDIDATES_FROZEN_BEFORE_AUDIT.json'] + ['patches/' + a + '.private.json' for a in order]:
        raw = (ORIGINAL / 'run' / name).read_bytes()
        raw_members[name] = raw; members[name] = pin(raw)
    with (ROOT / 'INPUT.private.zip').open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name, raw in raw_members.items():
                z.writestr(name, raw)
        stream.flush(); os.fsync(stream.fileno())
    with zipfile.ZipFile(ROOT / 'INPUT.private.zip') as z:
        for name, expected in members.items():
            if pin(z.read(name)) != expected:
                raise ValueError('input archive retention mismatch')
    protocol = {'schema': 'hepta-schur-to-ndu-saved-matrix-protocol-v1',
        'request_id': 'wsp25-7b12-schur-to-ndu-saved-matrix-v1',
        'state': 'frozen_before_synthetic_or_saved_matrix_algebra',
        'task': 'Exact local-to-global sufficient-bound audit; not a new quality candidate or model evaluation.',
        'arm_order': order, 'reference': 'parent_f64', 'input_members': members,
        'original_model_raw_sha256': original_freeze['model_raw']['sha256'],
        'saved_matrix_semantics': 'Exact rational interpretation of each saved finite F64 word; not exact recomputation from the unavailable calibration feature matrix.',
        'matrix_contract': {'dimension': 48, 'head_rows': 4, 'fixed_lower': '2^-21 * min(diagonal(G_saved))',
            'exact_symmetry_required': True, 'certificate': 'Exact LDL of H_saved - fixed_lower*I with all pivots positive,then exact reconstruction.',
            'failure': 'Stop and preserve failure; no new lower,regularization,precision or candidate.'},
        'parameter_difference': 'Exact subtraction of candidate and parent F64 words; no rounded D intermediate.',
        'energy': 'Four exact row quadratic forms; total is their sum.',
        'uniform_domain': '|h_i|<=1,exact common h,bias,mask; leverage<=48/fixed_lower.',
        'score_map_squared_row_factors': ['1', '1', '1', '1/4'],
        'belief_squared_row_factor': '1/16', 'square_root_upper_grid_bits': 80,
        'unavailable': ['per-state h/leverage','per-state gaps','occupancy coverage','F64/exp whole-domain error','parent critic error versus nonlinear NDU Q*','nonlinear generator Lipschitz constants'],
        'known_not_claimed': ['new behavior improvement','quality gate adoption','fresh confirmation','stochastic FBSDE implementation','real price optimality'],
        'qualification': {'positive_factor_fixture': 1, 'invalid_factor_fixtures': 3,
            'Cauchy_feature_rows': 5, 'row_equality_fixtures': 1, 'sqrt_fixtures': 5,
            'small_MSE_counterexample': 1, 'nonlinear_finite_scalar_comparisons': 75,
            'true_Q_regret_fixture': 1, 'uncalibrated_flip_fixture': 1, 'synthetic_coupling_risk_J_fixtures': 4},
        'saved_matrix_expected': {'factorizations': 1, 'positive_pivots': 48,
            'LDL_summation_terms': 18424, 'factor_reconstruction_terms': 19600,
            'head_energy_records': 14, 'energy_summation_terms': 129024, 'root_enclosures': 14},
        'resources': {'backend': 'local_exact_scalar_audit_no_neural_or_graph_execution',
            'child_CPU_soft_hard_seconds': [30, 35], 'launcher_CPU_soft_hard_seconds': [5, 40],
            'child_wall_seconds': 40, 'outer_wall_seconds': 50, 'address_space_bytes': 2 * 1024**3,
            'single_CPU': True, 'max_fraction_bits_after_each_completed_scalar_operation': 65536,
            'max_stored_artifact_bytes': 4 * 1024**2, 'max_immutable_artifact_bytes': 12 * 1024**2,
            'max_live_summary_bytes': 4 * 1024**2, 'max_logical_json_bytes': 32 * 1024**2,
            'stdout_stderr_each_process_file_cap_bytes': 4 * 1024**2,
            'counts_are_completed_terms_not_hardware_FLOPs': True},
        'execution': {'single_attempt': True, 'automatic_retry': False, 'require_review_before_dispatch': True,
            'require_Library_source_backup_before_dispatch': True, 'success': 'all14 frozen arms plus exact SPD reconstruction and saved artifact hashes; otherwise incomplete.'},
        'new_original_Actor_DP_gradient_world_entropy_native_solver_calls': [0] * 7}
    put('PROTOCOL.json', protocol)
    names = ['bound_core.py', 'qualification.py', 'driver.py', 'run_once.py', 'prepare.py',
             'MATHEMATICS.zh.md', 'SOURCE_MAP.json', 'PROTOCOL.json', 'INPUT.private.zip']
    for name in names:
        if name.endswith('.py'):
            ast.parse((ROOT / name).read_text())
    freeze = {'schema': 'hepta-schur-to-ndu-source-freeze-v1',
              'files': {name: pin((ROOT / name).read_bytes()) for name in names},
              'synthetic_and_saved_matrix_executions': 0,
              'scientific_algorithms_imported_or_run_during_preparation': False}
    put('SOURCE_FREEZE.json', freeze)
    source_name = 'Hepta_Schur_To_NDU_Bound_Source_v1_20261225_7b12.private.zip'
    with (ROOT / source_name).open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name in names + ['SOURCE_FREEZE.json']:
                z.writestr(name, (ROOT / name).read_bytes())
        stream.flush(); os.fsync(stream.fileno())
    receipt = {'schema': 'hepta-preparation-receipt-v1', 'source_archive': {'file': source_name, **pin((ROOT / source_name).read_bytes())},
               'source_freeze': pin((ROOT / 'SOURCE_FREEZE.json').read_bytes()),
               'protocol': pin((ROOT / 'PROTOCOL.json').read_bytes()),
               'input_archive': pin((ROOT / 'INPUT.private.zip').read_bytes()),
               'input_members': len(members), 'new_algebra_model_DP_gradient_calls': [0] * 4}
    put('BUILD_RECEIPT.json', receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
