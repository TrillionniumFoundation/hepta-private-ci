"""Execute genuine temporal compilation, PFT encoding and independent caller gates."""

import argparse
import copy
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
import pft_adapter as adapter

HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/b8510cbbf9fb/math_work/temporal_trajectory_compiler')
MAIN = Path('/workspace/scratch/b8510cbbf9fb/repo_audit/main_src/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs')
PINS = {
    'compiler.py': 'd53141c6fa6566fe09f614a6e6628a7857bde5899c8bd3e234f96ca6d901bc53',
    'upstream/numpy_oracle.py': '57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199',
    'upstream/neuron.py': 'fb9560c4d7d194a40c99e6728cd5a2f4c9161174c3db0b24dc0d76c30d8ac13c',
    'qualification/TARGETS.npz': '393161833167a99401b16438e9f7e24fa3227aefa851ecb19df7c3d33f53b74c',
    'qualification/TEACHER_FOR_VERIFICATION_ONLY.npz': '6a7cd5709133fd9dde1719651c8b853a098efc0afae5a1f4c97058633fcc4621',
    'qualification/HOLDOUT_16.npz': '9136da31567ea7e62936b9f2c3d5cb217441f4eb5e6d786cb2da3b4cb2d76915',
    'qualification/HOLDOUT_64.npz': 'c90623efea642815f1b1bc7fd6f9019a5f4b21e850fef7731a84aaa5cd0ad1ee',
}
POLICY = {'linear_absolute': 1e-10, 'linear_relative': 1e-10, 'rank_relative': 1e-12,
          'dual_absolute': 1e-9, 'dual_relative': 1e-9, 'boundary': 1e-8, 'logits': 1e-7, 'mass': 1e-10}


def write(path, value):
    path.write_bytes(adapter.canonical(value) + b'\n')


def read_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-root', type=Path, default=SOURCE)
    parser.add_argument('--main-contract', type=Path, default=MAIN)
    parser.add_argument('--output', type=Path, default=HERE / 'qualification_v6')
    args = parser.parse_args()
    began = time.perf_counter()
    output = args.output
    output.mkdir(exist_ok=False)
    frozen = output / 'source'
    for name, expected_hash in PINS.items():
        data = (args.source_root / name).read_bytes()
        assert adapter.digest(data) == expected_hash, name
        destination = frozen / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    contract = args.main_contract.read_bytes()
    assert adapter.digest(contract) == 'fe4fc56c8ae49c030440fe2cd36b42ac1eda1bda9bedb1eb8e1d52bdf1530945'
    (frozen / 'pft_boundary_candidate.rs').write_bytes(contract)
    text = contract.decode()
    # Check every field's wire position against the exact, unmodified Rust decoder.
    digest_fields = {name: int(index) for name, index in re.findall(r'(\w+): digests\[(\d+)\]', text)}
    count_fields = {name: int(index) for name, index in re.findall(r'(\w+): (?:Generation::new\()?counts\[(\d+)\]', text)}
    assert digest_fields == {name: i for i, name in enumerate(adapter.DIGESTS) if i}
    assert count_fields == {name: i for i, name in enumerate(adapter.COUNTS)}
    assert 'u64::from_be_bytes(raw)' in text and 'const DIGEST_COUNT: usize = 17;' in text and 'const COUNT_COUNT: usize = 8;' in text
    assert 'b"hepta.pft.boundary-handoff.v1\\0"' in text
    contract_identity = {'commit': '494689d10dde0883f9140b9ed6c42f1c97833fac',
                         'path': 'codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs',
                         'sha256': adapter.digest(contract), 'all_wire_positions_checked': True,
                         'rust_executed': False}
    write(output / 'MAIN_CONTRACT_IDENTITY.json', contract_identity)
    spec = importlib.util.spec_from_file_location('_pft_actual_compiler', frozen / 'compiler.py')
    compiler = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = compiler
    spec.loader.exec_module(compiler)
    train = read_arrays(frozen / 'qualification/TARGETS.npz')
    base = read_arrays(frozen / 'qualification/TEACHER_FOR_VERIFICATION_ONLY.npz')
    retained = {str(length): read_arrays(frozen / f'qualification/HOLDOUT_{length}.npz') for length in (16, 64)}
    costs = {'source_read': time.perf_counter() - began}
    parameter_layout = adapter.layout()
    graph = {'lower': 4, 'upper': 4, 'input_features': 5, 'output_classes': 10,
             'edges': [(i, i) for i in range(8)] + [(i, j) for i in range(4, 8) for j in range(4)],
             'messages': 'normalized current boundary only; own C/R expectations remain local'}
    dataset = {name: sha for name, sha in PINS.items() if name.endswith('.npz') and 'TEACHER' not in name}
    operation_id = 'hcsn-qvi-pft-qualification-20261208'
    request = {'operation_id': operation_id, 'source_pins': PINS, 'policy': POLICY,
               'adapter_sha256': adapter.digest((HERE / 'pft_adapter.py').read_bytes()),
               'metric_certificate_sha256': adapter.digest((HERE / 'metric_certificate.py').read_bytes()),
               'typed_model_format_sha256': adapter.digest(adapter.FORMAT_PATH.read_bytes()),
               'model_profiles': adapter._model_format.profile_digests(),
               'worker_runtime': {'numpy': np.__version__, 'python': platform.python_version(), 'dtype': 'float64'},
               'qualification_sha256': adapter.digest(Path(__file__).read_bytes()),
               'retention': 'autonomous output/boundary preservation relative to the supplied base on both retained contexts',
               'purpose': 'synthetic teacher reconstruction; no task-quality gain claim',
               'solver_owners': parameter_layout['owners']}
    expected = {'operation_id_digest': adapter.digest(operation_id.encode()), 'request_digest': adapter.pin(request),
                'training_code_digest': PINS['compiler.py'],
                'runtime_tuple_digest': adapter._model_format.profile_digests()['runtime_tuple_digest'],
                'graph_digest': adapter.pin(graph), 'variable_layout_digest': adapter.pin(parameter_layout),
                'variable_metric_digest': adapter.pin({'metric': 'identity in declared fit coordinates', 'block_diagonals': [[1.] * n for n in [10]*4 + [9]*4 + [90]], 'objective_reference': 'zero in fit coordinates', 'layout': parameter_layout}),
                'residual_metric_digest': adapter.pin({'metric': 'identity', 'controller_rows_including_initial_constraint': [769] * 8, 'head_rows': 24, 'head_outputs': 10}),
                'batch_measure_digest': adapter.pin({'training_sequences': 24, 'steps': 32, 'equation_weights': 'one per equation; no duplication', 'retention': [16, 64]}),
                'base_checkpoint_digest': adapter.digest(adapter.encode_model(base)), 'dataset_digest': adapter.pin(dataset),
                'boundary_digest': adapter.pin({'targets_npz': PINS['qualification/TARGETS.npz'], 'fields': ['boundaries', 'target_logits']}),
                'target_generation': 1, 'outer_step_budget': 9, 'logical_owners': 9, 'trainable_parameters': 166}
    assert re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', operation_id)
    write(output / 'EXPECTED_BINDING.json', expected)
    write(output / 'REQUEST.json', request)
    write(output / 'PARAMETER_LAYOUT.json', parameter_layout)
    write(output / 'MODEL_PROFILES.json', adapter._model_format.profile_digests())
    start = time.perf_counter()
    compiled = compiler.compile_parameters(train['inputs'], train['boundaries'], train['target_logits'])
    costs['compile'] = time.perf_counter() - start
    candidate = compiled['parameters']
    assert len(compiled['diagnostics']['systems']) == 9

    def recompute(values):
        for name, sha in PINS.items():
            if adapter.digest((frozen / name).read_bytes()) != sha:
                raise adapter.Rejected('source_or_dataset_identity')
        return adapter.science_checks(compiler, values,
            read_arrays(frozen / 'qualification/TARGETS.npz'),
            {str(length): read_arrays(frozen / f'qualification/HOLDOUT_{length}.npz') for length in (16, 64)},
            read_arrays(frozen / 'qualification/TEACHER_FOR_VERIFICATION_ONLY.npz'), POLICY)

    start = time.perf_counter()
    linear, forward = recompute(candidate)
    costs['independent_scientific_checks'] = time.perf_counter() - start
    start = time.perf_counter()
    payload = adapter.encode_model(candidate)
    evidence = {'solver_record': adapter.canonical(compiled['diagnostics']),
                'linear_check': adapter.canonical(linear), 'forward_check': adapter.canonical(forward)}
    costs['evidence_build'] = time.perf_counter() - start
    receipt = {'scope': 'measured-current-worker-scientific-pipeline', 'measured_seconds': costs,
               'elapsed_to_receipt': time.perf_counter() - began, 'source_pins': PINS,
               'compiler_inputs': ['inputs', 'boundaries', 'target_logits'], 'teacher_parameters_sent_to_compiler': False,
               'upstream_target_generation': {'status': 'inherited measured cost, separate host/run', 'seconds': 0.12082486399594927},
               'post_worker_cost': 'wire/checker/serialization and rejection tests measured in complete qualification CLOCK.json'}
    evidence['worker_receipt'] = adapter.canonical(receipt)
    record = adapter.prepare_record(expected, payload, evidence)
    handoff = adapter.encode_handoff(record)
    manifest = adapter.manifest_projection(expected, record, handoff, payload)
    start = time.perf_counter()
    accepted = adapter.gate(expected, handoff, evidence, payload, manifest, recompute)
    gate_seconds = time.perf_counter() - start
    assert adapter.decode_handoff(handoff) == record
    assert all(np.array_equal(candidate[name], adapter.decode_model(payload)[name]) for name in candidate)
    negatives = []

    def rejection(name, thunk, code):
        started = time.perf_counter()
        try:
            thunk()
        except adapter.Rejected as error:
            negatives.append({'name': name, 'code': str(error), 'expected': code,
                              'passed': str(error) == code, 'elapsed_seconds': time.perf_counter() - started})
        else:
            negatives.append({'name': name, 'passed': False, 'elapsed_seconds': time.perf_counter() - started})

    def check(new_payload=payload, new_evidence=evidence, new_record=None, new_expected=expected):
        changed = adapter.prepare_record(new_expected, new_payload, new_evidence) if new_record is None else new_record
        wire = adapter.encode_handoff(changed)
        proposal = adapter.manifest_projection(new_expected, changed, wire, new_payload)
        return adapter.gate(new_expected, wire, new_evidence, new_payload, proposal, recompute)

    rejection('trailing_wire_bytes', lambda: adapter.gate(expected, handoff + b'X', evidence, payload, manifest, recompute), 'handoff_length_or_magic')
    for field, value in [('target_generation', 0), ('logical_owners', 2**32), ('participating_owners', 2**32)]:
        rejection('native_count_range_' + field, lambda f=field, v=value: adapter.decode_handoff(adapter.encode_handoff(dict(record, **{f: v}))), 'handoff_count_range')
    wrong = dict(expected, request_digest='1' * 64)
    rejection('caller_request_mismatch', lambda: adapter.gate(wrong, handoff, evidence, payload, manifest, recompute), 'expected_binding')
    rejection('candidate_byte_substitution', lambda: adapter.gate(expected, handoff, evidence, payload[:-1] + bytes([payload[-1] ^ 1]), manifest, recompute), 'candidate_identity')
    missing = dict(manifest, lineage_digests=manifest['lineage_digests'][:-1])
    rejection('missing_handoff_lineage', lambda: adapter.gate(expected, handoff, evidence, payload, missing, recompute), 'manifest_projection')
    partial = dict(record, accounted_parameters=165)
    rejection('incomplete_parameter_coverage', lambda: check(new_record=partial), 'incomplete_solve')
    bad = {name: value.copy() for name, value in candidate.items()}; bad['raw_gains'][0, 0] = -1000.
    rejection('underflowed_effective_gain', lambda: adapter.encode_model(bad), 'nonpositive_represented_gain')
    bad = {name: value.copy() for name, value in candidate.items()}; bad['readout'][0, 0] = np.nan
    rejection('nonfinite_parameter', lambda: adapter.encode_model(bad), 'parameter_shape_or_finite:readout')
    bad = {name: value.copy() for name, value in candidate.items()}; bad['offset'] = bad['offset'][:-1]
    rejection('wrong_parameter_layout', lambda: adapter.encode_model(bad), 'parameter_shape_or_finite:offset')
    bad = {name: value.copy() for name, value in candidate.items()}; bad['offset'][0] += .01
    rejection('coherently_rehashed_wrong_science', lambda: check(new_payload=adapter.encode_model(bad)), 'readout_linear_residual_or_rank')
    mismatched_runtime = dict(expected, runtime_tuple_digest='1' * 64)
    rejection('coherently_rehashed_incompatible_native_runtime', lambda: check(new_expected=mismatched_runtime), 'model_runtime_profile')
    incomplete = dict(evidence, worker_receipt=adapter.canonical({'scope': 'measured-current-worker-scientific-pipeline', 'measured_seconds': {'compile': costs['compile']}}))
    rejection('missing_full_worker_cost', lambda: check(new_evidence=incomplete), 'cost_evidence')
    forged = dict(evidence, linear_check=adapter.canonical({'success': True}))
    rejection('rehashed_self_report_instead_of_checks', lambda: check(new_evidence=forged), 'scientific_record_mismatch')
    rejection('absent_retention_contexts', lambda: adapter.science_checks(compiler, candidate, train, {}, base, POLICY), 'missing_retention_contexts')
    conflict = copy.deepcopy(retained); conflict['16']['target_logits'][0, 0] += .001
    rejection('conflicting_retention_target', lambda: adapter.science_checks(compiler, candidate, train, conflict, base, POLICY), 'forward_or_retention_residual')
    path = frozen / 'qualification/TARGETS.npz'; original = path.read_bytes()
    try:
        path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        rejection('dataset_changed_after_admission', lambda: check(), 'source_or_dataset_identity')
    finally:
        path.write_bytes(original)
    # These controls change the numerical metric/certificate, not just hashes.
    from metric_certificate import certificate, MetricRejected
    def metric_check(diagonal=None, dual=None):
        try:
            return certificate(np.eye(2), np.array([1., 2.]), np.array([1., 2.]), POLICY, metric_diagonal=diagonal, supplied_dual=dual)
        except MetricRejected as error:
            raise adapter.Rejected(str(error)) from error
    rejection('indefinite_actual_variable_metric', lambda: metric_check(diagonal=[1., -1.]), 'metric_not_spd')
    rejection('zero_actual_variable_metric', lambda: metric_check(diagonal=[1., 0.]), 'metric_not_spd')
    rejection('wrong_actual_dual_stationarity', lambda: metric_check(dual=[1., 2.1]), 'metric_dual_stationarity')
    for name, data in evidence.items():
        (output / (name + '.json')).write_bytes(data)
    (output / 'candidate.bin').write_bytes(payload)
    (output / 'handoff.bin').write_bytes(handoff)
    write(output / 'MANIFEST_PROJECTION.json', manifest)
    write(output / 'DECODED_HANDOFF.json', adapter.decode_handoff(handoff))
    result = {'success': all(row['passed'] for row in negatives), 'positive': accepted,
              'negative_controls': negatives, 'main_contract': contract_identity,
              'minimum_represented_gain': float(np.logaddexp(0., candidate['raw_gains']).min()),
              'parameter_edit_linf_against_base': max(float(abs(candidate[name] - base[name]).max()) for name in candidate),
              'linear_checks': {'systems': [{k: v for k, v in row.items() if k != 'metric_certificate'} | {'metric_certificate': {k: v for k, v in row['metric_certificate'].items() if k != 'dual'}} for row in linear['systems']], 'initial_boundary_residual': linear['initial_boundary_residual']}, 'forward_checks': forward,
              'claim': 'Actual existing compiler result is encoded and scientifically rechecked; synthetic teacher reconstruction, not new task learning or production worker activation.'}
    write(output / 'RESULT.json', result)
    write(output / 'CLOCK.json', {'schema': 'hcsn.pft-adapter.full-clock.v1',
        'ended_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'worker_seconds': costs,
        'positive_caller_recheck_seconds': gate_seconds, 'negative_control_seconds': sum(row['elapsed_seconds'] for row in negatives),
        'complete_qualification_elapsed_seconds': time.perf_counter() - began,
        'includes': ['frozen-source read/copy', 'fresh actual compilation and its internal autonomous replay', 'independent residuals and autonomous train/retention replay', 'binary handoff/model encoding', 'positive caller recheck', 'all rejection controls', 'result serialization'],
        'excludes': ['historical synthetic target acquisition (reported separately)', 'production publication/activation (not executed)']})
    print(json.dumps({'success': result['success'], 'positive': accepted, 'rejections': len(negatives),
                      'failed_rejections': [row for row in negatives if not row['passed']],
                      'minimum_gain': result['minimum_represented_gain'],
                      'parameter_edit_linf': result['parameter_edit_linf_against_base'],
                      'complete_seconds': time.perf_counter() - began}), flush=True)
    if not result['success']:
        raise AssertionError('A required rejection did not occur')


if __name__ == '__main__':
    main()
