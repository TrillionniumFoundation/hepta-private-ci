"""Prepare the three preregistered matched readout arrays after source publication.

Only copies frozen parent features and the existing log-odds target. It never
imports Torch, loads a model, optimizes, or reads the prior candidate update.
--synthetic-check runs isolated metadata/control-flow tests without real NPZs.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import numpy as np
from matched_readout import array_sha256
from run_registered_arrays import (CASE_LENGTHS, NUMERICAL_MODULE_SHA, SOURCE,
    committed_bytes, read_case, sha256_file, validate_manifest, validate_source)

# The recovery storage may move, but historical receipt identities do not.
# Pinned bytes, Git objects, model hashes and exact original argv are all checked.
UPSTREAM = SOURCE.parent/'probability_resume_v2'
ORIGINAL_UPSTREAM_IDENTITY = Path('/workspace/scratch/4864fb75520e/repo/research/pft_boundary_solver_20261214/continuation_20261220/probability_resume_v2')
ORIGINAL_MODEL_IDENTITY = Path('/workspace/scratch/4864fb75520e/model_cache/pythia-14m')
METHOD = 'exact_logodds_minimum_energy'
UPSTREAM_COMMIT = '1613f69c3ae2d9f19f5a4d955e30f4aef9058893'
UPSTREAM_FREEZE_SHA = '5b036b6c7645312945e09a40f89ab4b33286df60896888d80346f2264fc02688'
UPSTREAM_INPUT_SHA = '012631f1a37f171431ae43dfaab762442f7b61552b0e3a255baa19e063360ff6'
PARENT_STATE = 'ebb22308c7b862665b14e718abd8c2e8d5552a48fbd00ce421dd05ea0aa19f51'
PINS = {
    'SOURCE_FREEZE.json': UPSTREAM_FREEZE_SHA,
    'INPUT_SELECTION.json': 'dfe97649db208a6bb1f91f214c620a1d311808b7a7facbf89031e4b929920b31',
    'PROTOCOL.json': '1ab673db76386014b2b09add0a6cc761a5017b9558d794fc05251ecf11e10163',
    'ACTUAL_ORIGINAL_COORDINATE_REVIEW.json': '9852c5895e97400437e41264eab2999c7067255e4ceb60f6020bfbce3e80f5fe',
}
CASE_PINS = {
    'case_01': {
        'RESULTS.json': '754c4c8260d31b2c15bf037ebdb1f0040dd336aa2a0f112c8f4d0e7e9b8d1218',
        'EXECUTION_RECEIPT.json': '329d468665abbc0ea91c88ef237d3cb2ecb35f8145063de8a823e00fc6493bfc',
        'arm': 'c7e0a0ae7bc286a70e74684e52f084ec90c5145784f32b968cfb4988f33190bf',
        'candidate': 'fb68c3fdcc927a90656d5030dae08a04f5245df0f46c94f9aefe563e676a4f1b'},
    'case_02': {
        'RESULTS.json': 'e02e9846e1f6a157c720c6b72f3a40020f4859b67785fcd6ef3f6cfb363d5a6d',
        'EXECUTION_RECEIPT.json': 'b82e3a246e49cfc11cb4f553ee20ce37390937b102fa86a698549e8b42143582',
        'arm': '883b92a2ee6569112f5600b86556bb06820e67680eb70c4635fb22d808db5efc',
        'candidate': 'f0556cba126df42d87bc10e6aa5f2c467e8d411e9a7832f6f27584f7c3068b7b'},
    'case_03': {
        'RESULTS.json': '34c0a479fccd5ffe1233790349d3d5cb0f14d73ba48decca651b6264f686c6c6',
        'EXECUTION_RECEIPT.json': 'd5a08e650a15248b0bb8f3253feea3af43d778c3d4d467d8dbe9c808159d1616',
        'arm': '2c8dccb0fe11f39281798a11bc46f0d7a70c0880be98ce5a8163e7decc47e623',
        'candidate': 'e87f38bf91cb46f658459b3bbeb01076e6fc281d77e5fc0bbc37cebca43afbc0'},
}


def new_json(path, value):
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n'); f.flush(); os.fsync(f.fileno())


def bound_json(path, expected, bindings):
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise ValueError('pinned JSON identity differs: '+str(path))
    bindings[str(path.resolve())] = actual
    return json.loads(data)


def bind_file(path, expected, bindings):
    if sha256_file(path) != expected:
        raise ValueError('pinned file identity differs: '+str(path))
    bindings[str(path.resolve())] = expected


def flag_value(argv, flag):
    if argv.count(flag) != 1 or argv.index(flag)+1 >= len(argv):
        raise ValueError('execution receipt flag absent/ambiguous: '+flag)
    return argv[argv.index(flag)+1]


def terminal_metadata(case_id, results, receipt, arm, selection, model):
    if (results.get('schema') != 'pft.probability-resume-model-results.v2'
            or results.get('protocol') != 'pft-probability-real-model-resume-20261220-v2'
            or results.get('source_freeze_sha256') != UPSTREAM_FREEZE_SHA
            or results.get('integrity_errors') != [] or results.get('error') is not None
            or results.get('parent_state_sha256') != PARENT_STATE):
        raise ValueError('upstream result identity/error differs')
    for name in ('complete', 'final_parent_restored', 'sources_unchanged',
                 'model_files_unchanged', 'output_size_within_budget'):
        if results.get(name) is not True:
            raise ValueError('upstream terminal requirement failed: '+name)
    if (receipt.get('schema') != 'pft.probability-resume-execution.v2'
            or receipt.get('source_commit') != UPSTREAM_COMMIT
            or receipt.get('source_freeze_sha256') != UPSTREAM_FREEZE_SHA
            or type(receipt.get('returncode')) is not int or receipt['returncode'] != 0
            or receipt.get('timed_out') is not False):
        raise ValueError('upstream wrapper did not complete under the fixed identity')
    argv = receipt['argv']
    if (flag_value(argv, '--case-id') != case_id
            or Path(flag_value(argv, '--model')).resolve() != ORIGINAL_MODEL_IDENTITY
            or Path(flag_value(argv, '--output')).resolve() != ORIGINAL_UPSTREAM_IDENTITY/(case_id+'_run_v1')
            or str(ORIGINAL_UPSTREAM_IDENTITY/'run_model_experiment.py') not in argv):
        raise ValueError('upstream wrapper arguments differ')
    cases = results.get('cases')
    if not isinstance(cases, list) or len(cases) != 1 or cases[0].get('id') != case_id:
        raise ValueError('upstream result must contain exactly the registered case')
    case = cases[0]
    selected = [a for a in case.get('arms', []) if a.get('method') == METHOD]
    if len(selected) != 1 or selected[0] != arm:
        raise ValueError('standalone exact arm differs from terminal result')
    if any(arm.get(name) is not True for name in ('accepted', 'evaluated', 'parent_restored')):
        raise ValueError('exact candidate was not completed and restored')
    if (case.get('target_tokens') != selection['target_tokens']
            or case.get('writable_tokens') != selection['writable_tokens']
            or selection.get('target_length') != CASE_LENGTHS[case_id]):
        raise ValueError('upstream target selection differs')
    # No success-quality filtering: strict probability and retention observations
    # are carried through as recorded, and never determine which case is used.
    return {'recorded_preparation_seconds': case.get('preparation_seconds'),
            'recorded_preparation_counts': case.get('preparation_counts'),
            'recorded_decomposition_and_reference_seconds': case.get('decomposition_and_reference_seconds'),
            'pure_feature_extraction_cost': None,
            'original_quality_observation': {k: arm.get(k) for k in
                ('joint_boundary_passed', 'strict_path_probability_at_least_rho',
                 'probability_boundary_passed', 'protection_passed')}}


def verify_registration(commit):
    registration = validate_source(SOURCE, commit)
    if 'prepare_registered_inputs.py' not in registration['source_files']:
        raise ValueError('preparation source absent from published source freeze')
    if registration['source_files']['prepare_registered_inputs.py'] != sha256_file(Path(__file__)):
        raise ValueError('running preparation source differs from published freeze')
    return registration


def verify_upstream(model):
    """Byte verification only; no NPZ member or model is opened here."""
    bindings = {}
    docs = {name: bound_json(UPSTREAM/name, expected, bindings) for name, expected in PINS.items()}
    freeze, selection = docs['SOURCE_FREEZE.json'], docs['INPUT_SELECTION.json']
    protocol, review = docs['PROTOCOL.json'], docs['ACTUAL_ORIGINAL_COORDINATE_REVIEW.json']
    if (protocol['case_ids'] != list(CASE_LENGTHS) or protocol['methods'][0] != METHOD
            or protocol['desired_path_probability'] != 0.95
            or selection['archive'] != '../output_margin/INPUTS.npz'
            or selection['archive_sha256'] != UPSTREAM_INPUT_SHA
            or freeze['files']['../output_margin/INPUTS.npz'] != UPSTREAM_INPUT_SHA
            or freeze['files']['probability_boundary.py'] != NUMERICAL_MODULE_SHA
            or review.get('passed') is not True):
        raise ValueError('upstream objective/input/review identity differs')
    repo = Path(subprocess.run(['git', '-C', str(UPSTREAM), 'rev-parse', '--show-toplevel'],
                               check=True, capture_output=True, text=True).stdout.strip()).resolve()
    relative = str((UPSTREAM/'SOURCE_FREEZE.json').resolve().relative_to(repo))
    if hashlib.sha256(committed_bytes(repo, UPSTREAM_COMMIT, relative)).hexdigest() != UPSTREAM_FREEZE_SHA:
        raise ValueError('upstream source freeze differs from original source commit')
    for relative, expected in freeze['files'].items():
        bind_file((UPSTREAM/relative).resolve(), expected, bindings)
    model_names = {'config.json', 'generation_config.json', 'model.safetensors',
                   'special_tokens_map.json', 'tokenizer.json', 'tokenizer_config.json'}
    if set(freeze['model']) != model_names or freeze['model']['model.safetensors'] != '116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1':
        raise ValueError('fixed upstream model mapping differs')
    for name, expected in freeze['model'].items():
        bind_file(model/name, expected, bindings)
    selections = {case['id']: case for case in selection['cases']}
    if set(selections) != set(CASE_LENGTHS):
        raise ValueError('upstream selection differs')
    cases = {}
    for case_id in CASE_LENGTHS:
        directory = UPSTREAM/(case_id+'_run_v1')
        pins = CASE_PINS[case_id]
        results = bound_json(directory/'RESULTS.json', pins['RESULTS.json'], bindings)
        receipt = bound_json(directory/'EXECUTION_RECEIPT.json', pins['EXECUTION_RECEIPT.json'], bindings)
        arm_path = directory/(case_id+'_'+METHOD+'.json')
        arm = bound_json(arm_path, pins['arm'], bindings)
        detail = terminal_metadata(case_id, results, receipt, arm, selections[case_id], model)
        reviewed = [r for r in review['records'] if r.get('case') == case_id and r.get('method') == METHOD]
        receipts = [r for r in review['receipts'] if r.get('case') == case_id]
        if (len(reviewed) != 1 or len(receipts) != 1
                or reviewed[0]['source_candidate_sha256'] != pins['candidate']
                or reviewed[0]['source_arm_sha256'] != pins['arm']
                or receipts[0]['receipt_sha256'] != pins['EXECUTION_RECEIPT.json']
                or receipts[0]['result_sha256'] != pins['RESULTS.json']):
            raise ValueError('candidate/terminal receipt differs from pinned independent review')
        candidate = directory/(case_id+'_'+METHOD+'_candidate.npz')
        bind_file(candidate, pins['candidate'], bindings)
        expected_logs = {case_id+'_run_v1.stdout.log', case_id+'_run_v1.stderr.log'}
        if set(receipt.get('logs', {})) != expected_logs:
            raise ValueError('upstream execution logs missing/changed')
        for name, entry in receipt['logs'].items():
            log = UPSTREAM/name
            bind_file(log, entry['sha256'], bindings)
            if log.stat().st_size != entry['bytes']:
                raise ValueError('upstream log byte count differs')
        cases[case_id] = {'candidate_path': str(candidate.resolve()),
                          'candidate_sha256': pins['candidate'], 'selection': selections[case_id],
                          'source_results_path': str((directory/'RESULTS.json').resolve()),
                          'source_results_sha256': pins['RESULTS.json'],
                          'source_execution_receipt_path': str((directory/'EXECUTION_RECEIPT.json').resolve()),
                          'source_execution_receipt_sha256': pins['EXECUTION_RECEIPT.json'],
                          'source_arm_path': str(arm_path.resolve()), 'source_arm_sha256': pins['arm'],
                          'recorded_cost_and_quality': detail}
    return {'cases': cases, 'bindings': bindings, 'parent_state_digest': PARENT_STATE,
            'upstream_probability_input_sha256': UPSTREAM_INPUT_SHA,
            'upstream_source_commit': UPSTREAM_COMMIT, 'upstream_source_freeze_sha256': UPSTREAM_FREEZE_SHA,
            'model_file_sha256': freeze['model'], 'model_directory': str(model.resolve())}


def copy_candidate(path, case_id, selection):
    # Never access update, parent_rows, or installed_rows.
    names = ('hidden', 'protection_hidden', 'logodds_boundary', 'targets', 'writable')
    with np.load(path, allow_pickle=False) as archive:
        old = {name: np.array(archive[name], copy=True, order='C') for name in names}
    if (old['hidden'].dtype != np.float64 or old['logodds_boundary'].dtype != np.float64
            or old['protection_hidden'].dtype != np.float32
            or old['targets'].dtype != np.int64 or old['writable'].dtype != np.int64):
        raise ValueError('saved array dtype differs from fixed source contract')
    arrays = {'H': old['hidden'], 'P': old['protection_hidden'].astype(np.float64),
              'R': old['logodds_boundary'], 'targets': old['targets'], 'writable': old['writable']}
    n = CASE_LENGTHS[case_id]
    if (arrays['H'].shape != (n, 128) or arrays['P'].shape != (16, 128)
            or arrays['targets'].shape != (n,) or arrays['writable'].ndim != 1
            or arrays['R'].shape != (n, len(arrays['writable']))
            or arrays['targets'].tolist() != selection['target_tokens']
            or arrays['writable'].tolist() != selection['writable_tokens']
            or not np.array_equal(arrays['writable'], np.unique(arrays['targets']))
            or int(arrays['targets'][-1]) != 0
            or not all(np.isfinite(arrays[name]).all() for name in ('H', 'P', 'R'))):
        raise ValueError('saved array shape/value/finite identity differs')
    return arrays, {name: array_sha256(value) for name, value in old.items()}


def verify_binding_map(bindings):
    for path, expected in bindings.items():
        if sha256_file(Path(path)) != expected:
            raise ValueError('consumed/generated file changed: '+path)


def finish_preparation(output, commit, registration, upstream, output_bindings, manifest, report, error):
    manifest_path = output/'REGISTERED_INPUTS.json'
    checks = []
    if registration is not None:
        checks.append(('published_sources_after', lambda: verify_registration(commit)))
    if upstream is not None:
        checks.append(('upstream_sources_inputs_models_after', lambda: verify_binding_map(upstream['bindings'])))
    checks.append(('copied_archives_after', lambda: verify_binding_map(output_bindings)))
    for label, function in checks:
        try:
            function()
        except BaseException as exc:
            report['integrity_errors'].append(f'{label}: {type(exc).__name__}: {exc}')
    if error is None and not report['integrity_errors']:
        try:
            new_json(manifest_path, manifest)
            digest = sha256_file(manifest_path)
            validate_manifest(manifest_path, digest, registration)
            report['input_manifest_sha256'] = digest
            report['output_bindings'] = output_bindings
            report['complete'] = True
        except BaseException as exc:
            error = exc; report['error'] = f'{type(exc).__name__}: {exc}'
    if not report['complete'] and manifest_path.exists():
        try:
            failed = output/'FAILED_INPUTS.json'
            if failed.exists():
                failed = output/('FAILED_INPUTS_'+str(time.time_ns())+'.json')
            manifest_path.rename(failed)
            report['unpublished_failed_manifest'] = failed.name
        except BaseException as exc:
            report['integrity_errors'].append('failed_manifest_quarantine: '+repr(exc))
    return error


def prepare(commit, model, output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report = {'schema': 'pft.matched-readout-preparation.v1', 'complete': False,
              'source_commit': commit, 'source_candidate_archives_opened': 0,
              'copied_array_count': 0, 'prepared_archives_reopened_for_validation': 0,
              'model_loads': 0, 'model_forwards': 0, 'optimizer_calls': 0,
              'old_candidate_update_read': False, 'error': None, 'integrity_errors': []}
    registration, upstream, manifest, error = None, None, None, None
    output_bindings = {}
    try:
        registration = verify_registration(commit)
        report['source_freeze_sha256'] = registration['freeze_sha256']
        upstream = verify_upstream(model)
        manifest = {'schema': 'pft.matched-readout-inputs.v1', 'registration_commit': commit,
                    'source_freeze_sha256': registration['freeze_sha256'], 'rho': 0.95,
                    'probability_boundary_module_sha256': NUMERICAL_MODULE_SHA,
                    'parent_state_digest': upstream['parent_state_digest'],
                    'upstream_probability_input_sha256': upstream['upstream_probability_input_sha256'],
                    'upstream_source_commit': upstream['upstream_source_commit'],
                    'upstream_source_freeze_sha256': upstream['upstream_source_freeze_sha256'],
                    'model_file_sha256': upstream['model_file_sha256'],
                    'provenance_bindings': upstream['bindings'], 'cases': {},
                    'copied_from_fixed_parent_cache': True, 'new_model_forwards': 0,
                    'new_model_loads': 0, 'new_optimizer_calls': 0, 'full_pipeline_cost_complete': False}
        build_copies(output, upstream, manifest, output_bindings, report)
    except BaseException as exc:
        error = exc; report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        error = finish_preparation(output, commit, registration, upstream, output_bindings, manifest, report, error)
        report['wall_seconds'] = time.perf_counter()-started
        new_json(output/'PREPARATION_RESULT.json', report)
        print(json.dumps(report, ensure_ascii=False, allow_nan=False), flush=True)
    if error is not None:
        raise error
    if not report['complete']:
        raise RuntimeError('preparation did not finish with all identities intact')
    return report


def build_copies(output, upstream, manifest, output_bindings, report):
    for case_id in CASE_LENGTHS:
        source_case = upstream['cases'][case_id]
        report['source_candidate_archives_opened'] += 1
        arrays, raw_array_hashes = copy_candidate(Path(source_case['candidate_path']), case_id, source_case['selection'])
        report['copied_array_count'] += len(arrays)
        path = output/(case_id+'_arrays.npz')
        with path.open('xb') as f:
            np.savez(f, **arrays); f.flush(); os.fsync(f.fileno())
        expected = sha256_file(path); output_bindings[str(path)] = expected
        manifest['cases'][case_id] = {
            'target_count_including_eos': CASE_LENGTHS[case_id], 'archive': path.name,
            'archive_sha256': expected,
            'arrays_sha256': {name: array_sha256(value) for name, value in arrays.items()},
            'upstream': {k: v for k, v in source_case.items() if k != 'selection'},
            'upstream_saved_array_sha256': raw_array_hashes,
            'transfer': 'hidden->H and logodds_boundary->R exact F64 copies; protection_hidden F32 exactly cast to F64 P; targets/writable exact int64 copies'}
    if len({case['arrays_sha256']['P'] for case in manifest['cases'].values()}) != 1:
        raise ValueError('three source candidates do not have identical protected parent rows')
    for case_id in CASE_LENGTHS:
        read_case(output/'REGISTERED_INPUTS.json', manifest, case_id)
        report['prepared_archives_reopened_for_validation'] += 1


def synthetic_check():
    from check_preparation import run_checks
    return run_checks(sys.modules[__name__])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-commit')
    parser.add_argument('--model', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--synthetic-check', action='store_true')
    args = parser.parse_args()
    if args.synthetic_check:
        synthetic_check()
        return
    if args.source_commit is None or args.model is None:
        parser.error('--source-commit and --model are required outside synthetic mode')
    if args.check_only:
        registration = verify_registration(args.source_commit)
        upstream = verify_upstream(args.model)
        print(json.dumps({'source_freeze_sha256': registration['freeze_sha256'],
                          'parent_state_digest': upstream['parent_state_digest'],
                          'bound_files_checked': len(upstream['bindings']),
                          'npz_members_opened': 0, 'model_loads': 0, 'torch_imported': 'torch' in sys.modules}))
        return
    if args.output is None:
        parser.error('--output is required for preparation')
    prepare(args.source_commit, args.model, args.output)


if __name__ == '__main__':
    main()
