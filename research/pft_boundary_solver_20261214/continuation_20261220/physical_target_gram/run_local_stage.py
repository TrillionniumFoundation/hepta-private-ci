"""Immutable local stages for one externally transported two-host execution.

This controller never launches a remote job. Root records authenticated transport
observations separately and supplies their lossless normalized ledger.
"""
import argparse
import json
import os
from pathlib import Path
import re
import struct
import time
import numpy as np
from threadpoolctl import threadpool_limits
from coordinator import (prepare_owner_files, read_bound_result, projection_from_phase1,
                         pullback_from_phase2, verify_phase3, write_request)
from owner_worker import SCHEMA, digest, dump_new

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent/'output_margin/actual_run_v1'
OFFLINE = HERE.parent/'target_gram_margin/actual_matrix_comparison_v1'
OWNERS = {'owner_0': 'ai395', 'owner_1': 'pocket4'}
RUN_ID = 'pft-physical-case03-20261220-4864-v1'
PROTOCOL_ID = 'pft-physical-target-gram-stdlib-case03-20261220-v1'
CONTROLLER_SCHEMA = 'pft.physical-target-gram.local-controller.v1'
REQUIRED_INPUTS = {
    '../output_margin/actual_run_v1/case_03_margin_qp_candidate.npz',
    '../output_margin/actual_run_v1/RESULTS.json',
    '../target_gram_margin/actual_matrix_comparison_v1/case_03_proposal.npz',
    '../target_gram_margin/actual_matrix_comparison_v1/RESULTS.json',
}
PARENT_CANDIDATE_SHA = 'dc58bad4c9d33ab500fa9db67a8d98801660e039e6f323ec65711265506eb5d8'
MODEL_SHA = {
    'config.json': 'f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17',
    'generation_config.json': '494cbba887cc299273f0c54d7612596918e74c7881a27cbd95e4e7e2464ea090',
    'model.safetensors': '116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1',
    'special_tokens_map.json': '10b8c8852c1e1f70b54d9aff61728408c28971c0e97a6c5a7b2debbd1d3e9c0c',
    'tokenizer.json': '870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2',
    'tokenizer_config.json': 'eee017c5bd133137f45907bd0a6e781e2ccd1a533734b7ed2a2f2f4446659809',
}


def initial_names():
    return {'COORDINATOR_INPUTS.npz'} | {
        owner+'/'+name for owner in OWNERS for name in ('INPUT.json', 'phase_1_request.json')}


def stage_output_names(stage):
    if stage == 'prepare':
        return initial_names() | {'RUN_MANIFEST.json'}
    if stage == 'phase1':
        return {'PROJECTION.npz', 'PROJECTION.json'} | {owner+'/phase_2_request.json' for owner in OWNERS}
    if stage == 'phase2':
        return {'PULLBACK.npz', 'PULLBACK.json'} | {owner+'/phase_3_request.json' for owner in OWNERS}
    if stage == 'phase3':
        return {'PHYSICAL_PROPOSAL.npz'}
    raise ValueError('unknown local stage')


def stage_input_names(phase):
    names = initial_names() | {'RUN_MANIFEST.json', 'DISPATCH_REGISTRATION.json',
                              'PREPARE_CONTROLLER.json', f'PHASE{phase}_CONTROLLER_STARTED.json'}
    for prior in range(1, phase):
        names |= stage_output_names('phase'+str(prior)) | {f'PHASE{prior}_CONTROLLER.json', f'PHASE{prior}_CONTROLLER_STARTED.json'}
    for number in range(1, phase+1):
        names.add(f'phase_{number}_transport.json')
        for owner in OWNERS:
            names |= {owner+f'/phase_{number}_request.json', owner+f'/phase_{number}_result.json'}
    return names


def local_path(directory, name):
    if not isinstance(name, str) or Path(name).is_absolute():
        raise ValueError('local binding requires a relative path')
    path = (directory/name).resolve()
    path.relative_to(directory.resolve())
    return path


def capture_bindings(directory, names, bindings):
    for name in sorted(names):
        actual = digest(local_path(directory, name))
        if name in bindings and bindings[name] != actual:
            raise ValueError('stage input changed before use: '+name)
        bindings[name] = actual


def verify_bindings(directory, bindings):
    if not isinstance(bindings, dict):
        raise ValueError('binding map required')
    for name, expected in bindings.items():
        if re.fullmatch('[0-9a-f]{64}', str(expected)) is None or digest(local_path(directory, name)) != expected:
            raise ValueError('stage-bound bytes changed: '+str(name))


def dump_durable_new(path, item):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(item, stream, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_controller_record(directory, stage, report):
    directory.mkdir(parents=True, exist_ok=True)
    canonical = directory/(stage.upper()+'_CONTROLLER.json')
    try:
        dump_durable_new(canonical, report)
        return canonical
    except FileExistsError:
        # Never overwrite a previous successful/failed/ambiguous execution.
        path = directory/(stage.upper()+f'_CONTROLLER_REJECTED_{time.time_ns()}_{os.getpid()}.json')
        dump_durable_new(path, report)
        return path


def check_freeze(model):
    freeze = json.loads((HERE/'SOURCE_FREEZE.json').read_text())
    required = {'owner_worker.py', 'coordinator.py', 'run_local_stage.py', 'PROTOCOL.json',
                'test_physical_target_gram.py', 'test_local_stage_review.py', '../output_margin/margin_qp.py'}
    if not isinstance(freeze.get('files'), dict) or not required.issubset(freeze['files']):
        raise ValueError('incomplete required source binding')
    if not isinstance(freeze.get('input_files'), dict) or not REQUIRED_INPUTS.issubset(freeze['input_files']):
        raise ValueError('incomplete original/offline input binding')
    if freeze['input_files']['../output_margin/actual_run_v1/case_03_margin_qp_candidate.npz'] != PARENT_CANDIDATE_SHA:
        raise ValueError('registered original failed candidate identity differs')
    if freeze.get('model') != MODEL_SHA:
        raise ValueError('checkpoint mapping differs from the six fixed original model identities')
    for section, base in [('files', HERE), ('input_files', HERE), ('model', model)]:
        if not freeze.get(section):
            raise ValueError('empty required freeze section')
        for name, expected in freeze[section].items():
            if re.fullmatch('[0-9a-f]{64}', str(expected)) is None or digest(base/name) != expected:
                raise ValueError(section+' bytes differ: '+name)
    return freeze, digest(HERE/'SOURCE_FREEZE.json')


def save_npz(path, **arrays):
    with path.open('xb') as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush(); os.fsync(stream.fileno())


def npz(path):
    with np.load(path, allow_pickle=False) as data:
        return {name: data[name].copy() for name in data.files}


def read_head(path):
    with path.open('rb') as stream:
        length = struct.unpack('<Q', stream.read(8))[0]
        field = json.loads(stream.read(length))['embed_out.weight']
        if field['dtype'] != 'F16' or field['shape'] != [50304, 128]:
            raise ValueError('registered head shape/dtype mismatch')
        start, stop = field['data_offsets']
        if stop-start != 50304*128*2:
            raise ValueError('registered head byte count mismatch')
        stream.seek(8+length+start)
        raw = stream.read(stop-start)
    return np.frombuffer(raw, dtype='<f2').reshape(50304, 128).astype(np.float32)


def prepare(args, freeze, freeze_sha):
    if re.fullmatch('[0-9a-f]{40}', args.source_commit or '') is None:
        raise ValueError('published source commit required')
    if args.output.exists():
        raise FileExistsError('preparation cannot overwrite an existing run')
    original = json.loads((PARENT/'RESULTS.json').read_text())
    reference = json.loads((OFFLINE/'RESULTS.json').read_text())
    if (not original['complete'] or not original['final_parent_restored']
            or not reference['complete'] or reference['integrity_errors']):
        raise ValueError('registered original/reference executions are incomplete')
    case = next(c for c in reference['cases'] if c['case'] == 'case_03')
    if not all(case[k] for k in ['new_numerical_accepted', 'numerical_agreement_passed',
                                'original_coordinate_checks_passed']):
        raise ValueError('registered offline case was not accepted')
    old = npz(PARENT/'case_03_margin_qp_candidate.npz')
    offline = npz(OFFLINE/'case_03_proposal.npz')
    h, p = old['hidden'].astype(np.float64), old['protection_hidden'].astype(np.float64)
    if h.shape != (33, 128) or p.shape != (16, 128) or old['writable'].shape != (28,):
        raise ValueError('registered original dimensions mismatch')
    head = read_head(args.model/'model.safetensors')
    if not np.array_equal(head[old['writable']].view(np.uint32), old['parent_rows'].view(np.uint32)):
        raise ValueError('saved parent rows differ from actual pinned checkpoint')
    product_started = time.monotonic()
    z = h@head.astype(np.float64).T
    product_seconds = time.monotonic()-product_started
    prepare_owner_files(args.output, h, p, RUN_ID,
                        args.source_commit, digest(PARENT/'case_03_margin_qp_candidate.npz'))
    save_npz(args.output/'COORDINATOR_INPUTS.npz', hidden=h, protection=p, logits=z,
             targets=old['targets'], writable=old['writable'], parent_rows=old['parent_rows'],
             offline_update=offline['update'])
    bindings = {'COORDINATOR_INPUTS.npz': digest(args.output/'COORDINATOR_INPUTS.npz')}
    for owner in OWNERS:
        for name in ['INPUT.json', 'phase_1_request.json']:
            bindings[owner+'/'+name] = digest(args.output/owner/name)
    manifest = {'schema': 'pft.physical-target-gram.registration.v1',
                'protocol': PROTOCOL_ID,
                'run_id': RUN_ID,
                'source_commit': args.source_commit, 'source_freeze_sha256': freeze_sha,
                'owners': OWNERS, 'model_directory': str(args.model.resolve()),
                'registered_source_and_input_hashes': freeze, 'local_bindings': bindings,
                'preparation_counts': {'checkpoint_head_reads': 1, 'saved_candidate_npz_reads': 1,
                    'offline_reference_npz_reads': 1, 'parent_f64_full_head_products': 1,
                    'parent_f64_full_head_seconds': product_seconds, 'model_loads': 0, 'model_forwards': 0},
                'scientific_remote_dispatches_during_preparation': 0,
                'dispatch_requires_separate_published_input_manifest_receipt': True}
    dump_new(args.output/'RUN_MANIFEST.json', manifest)
    return {'prepared': True, 'manifest_sha256': digest(args.output/'RUN_MANIFEST.json'),
            'source_freeze_sha256': freeze_sha, 'owner_packet_bytes':
            {owner: (args.output/owner/'INPUT.json').stat().st_size for owner in OWNERS},
            'coordinator_input_bytes': (args.output/'COORDINATOR_INPUTS.npz').stat().st_size}


def validate_run(directory, model, freeze_sha, freeze, *, require_dispatch=True):
    manifest = json.loads((directory/'RUN_MANIFEST.json').read_text())
    if (manifest.get('schema') != 'pft.physical-target-gram.registration.v1'
            or manifest.get('protocol') != PROTOCOL_ID or manifest.get('run_id') != RUN_ID
            or manifest.get('source_freeze_sha256') != freeze_sha or manifest.get('owners') != OWNERS
            or re.fullmatch('[0-9a-f]{40}', str(manifest.get('source_commit'))) is None
            or manifest.get('registered_source_and_input_hashes') != freeze
            or manifest.get('model_directory') != str(model.resolve())):
        raise ValueError('run manifest source/owner binding differs')
    bindings = manifest.get('local_bindings')
    if not isinstance(bindings, dict) or not initial_names().issubset(bindings):
        raise ValueError('run manifest omits required coordinator/owner input bindings')
    verify_bindings(directory, bindings)
    for owner in OWNERS:
        packet = json.loads((directory/owner/'INPUT.json').read_text())
        request = json.loads((directory/owner/'phase_1_request.json').read_text())
        if (packet.get('schema') != SCHEMA or packet.get('case') != 'case_03'
                or request.get('schema') != SCHEMA
                or packet.get('run_id') != RUN_ID or packet.get('owner_id') != owner
                or packet.get('source_commit') != manifest['source_commit']
                or packet.get('parent_candidate_sha256') != PARENT_CANDIDATE_SHA
                or packet.get('worker_sha256') != digest(HERE/'owner_worker.py')
                or packet.get('feature_columns') != ([0, 64] if owner == 'owner_0' else [64, 128])
                or request.get('run_id') != RUN_ID or request.get('owner_id') != owner
                or request.get('phase') != 1 or request.get('previous_receipt_sha256') is not None
                or request.get('worker_sha256') != packet['worker_sha256']
                or request.get('input_sha256') != bindings[owner+'/INPUT.json']):
            raise ValueError('initial owner packet/request identity differs from manifest')
    if not require_dispatch:
        return manifest
    receipt = json.loads((directory/'DISPATCH_REGISTRATION.json').read_text())
    if (receipt['manifest_sha256'] != digest(directory/'RUN_MANIFEST.json')
            or receipt['source_commit'] != manifest['source_commit']
            or re.fullmatch('[0-9a-f]{40}', receipt['published_input_manifest_commit']) is None):
        raise ValueError('published input manifest receipt differs')
    return manifest


def validate_prior_controller(directory, stage, manifest, freeze_sha):
    report = json.loads((directory/(stage.upper()+'_CONTROLLER.json')).read_text())
    if (report.get('schema') != CONTROLLER_SCHEMA or report.get('stage') != stage
            or report.get('complete') is not True or report.get('integrity_errors') != []
            or report.get('source_freeze_sha256') != freeze_sha
            or report.get('source_commit') != manifest['source_commit']
            or report.get('run_manifest_sha256') != digest(directory/'RUN_MANIFEST.json')):
        raise ValueError('prior local controller execution is incomplete or from another registration')
    if stage == 'prepare':
        if report.get('prepared') is not True:
            raise ValueError('preparation controller did not succeed')
        required_inputs = set()
    else:
        if report.get('accepted') is not True:
            raise ValueError('prior local numerical stage was not accepted')
        required_inputs = stage_input_names(int(stage[-1]))
    inputs, outputs = report.get('input_bindings'), report.get('output_bindings')
    if (not isinstance(inputs, dict) or not required_inputs.issubset(inputs)
            or not isinstance(outputs, dict) or not stage_output_names(stage).issubset(outputs)):
        raise ValueError('prior controller omitted required consumed/generated artifacts')
    verify_bindings(directory, inputs)
    verify_bindings(directory, outputs)
    return report


def transported_results(directory, phase):
    ledger = json.loads((directory/f'phase_{phase}_transport.json').read_text())
    if len(ledger) != 2 or {r['owner_id'] for r in ledger} != set(OWNERS):
        raise ValueError('two transport records required')
    results = []
    for entry in sorted(ledger, key=lambda x: x['owner_id']):
        owner = entry['owner_id']; base = directory/owner
        if (entry['host_alias'] != OWNERS[owner] or entry['phase'] != phase
                or entry['state'] != 'succeeded' or entry['exit_code'] != 0
                or entry['timed_out'] is not False or not entry['job_id']
                or entry['readback_worker_sha256'] != digest(HERE/'owner_worker.py')
                or entry['readback_input_sha256'] != digest(base/'INPUT.json')
                or entry['readback_request_sha256'] != digest(base/f'phase_{phase}_request.json')
                or entry['downloaded_result_sha256'] != digest(base/f'phase_{phase}_result.json')):
            raise ValueError('physical transport identity or terminal state differs')
        results.append(read_bound_result(base, phase))
    return results, ledger


def process_phase(args, phase):
    directory = args.output
    results, ledger = transported_results(directory, phase)
    data = npz(directory/'COORDINATOR_INPUTS.npz')
    if phase == 1:
        b, info = projection_from_phase1(results)
        save_npz(directory/'PROJECTION.npz', B=b, PP=info.pop('PP'), HP=info.pop('HP'))
        dump_new(directory/'PROJECTION.json', info)
        for owner in OWNERS:
            write_request(directory/owner, 2, b)
        return {'phase': 1, 'accepted': True, 'projection': info, 'remote_jobs': len(ledger)}
    if phase == 2:
        phase1 = json.loads((directory/'PROJECTION.json').read_text())
        phase1.update(npz(directory/'PROJECTION.npz'))
        c, info = pullback_from_phase2(results, phase1, data['logits'], data['targets'], data['writable'])
        save_npz(directory/'PULLBACK.npz', C=c, reduced_delta=info.pop('reduced_delta'))
        dump_new(directory/'PULLBACK.json', info)
        for owner in OWNERS:
            write_request(directory/owner, 3, c)
        return {'phase': 2, 'accepted': True, 'pullback': info, 'remote_jobs': len(ledger)}
    solution = json.loads((directory/'PULLBACK.json').read_text())
    solution.update(npz(directory/'PULLBACK.npz'))
    update, installed, info = verify_phase3(results, solution, data['hidden'], data['protection'],
        data['logits'], data['targets'], data['writable'], data['parent_rows'], data['offline_update'])
    save_npz(directory/'PHYSICAL_PROPOSAL.npz', update=update, installed_rows=installed,
             writable=data['writable'])
    return {'phase': 3, 'accepted': info['accepted'], 'verification': info, 'remote_jobs': len(ledger),
            'new_model_forwards': 0, 'physical_model_training_completed': False}


def run_stage(args):
    started = time.monotonic()
    report = {'schema': CONTROLLER_SCHEMA, 'stage': args.stage, 'complete': False,
              'integrity_errors': [], 'input_bindings': {}, 'output_bindings': {},
              'transport_scope': 'Root-supplied authenticated status/readback ledger; no physical-host inference from worker hostname.',
              'new_remote_dispatches_by_controller': 0}
    error = None; freeze_sha = None; freeze = None; manifest = None
    started_new = False
    try:
        if (args.output/(args.stage.upper()+'_CONTROLLER.json')).exists():
            raise FileExistsError('local stage already has an immutable terminal record; no replay')
        freeze, freeze_sha = check_freeze(args.model)
        report['source_freeze_sha256'] = freeze_sha
        if args.stage == 'prepare':
            report['source_commit'] = args.source_commit
            started_new = True
            with threadpool_limits(limits=2):
                report.update(prepare(args, freeze, freeze_sha))
            manifest = validate_run(args.output, args.model, freeze_sha, freeze, require_dispatch=False)
        else:
            manifest = validate_run(args.output, args.model, freeze_sha, freeze)
            if args.source_commit is not None and args.source_commit != manifest['source_commit']:
                raise ValueError('CLI source commit differs from registered run')
            if any(local_path(args.output, name).exists() for name in stage_output_names(args.stage)):
                raise FileExistsError('local stage output already exists; no replay of an ambiguous stage')
            report['source_commit'] = manifest['source_commit']
            marker = args.output/(args.stage.upper()+'_CONTROLLER_STARTED.json')
            dump_durable_new(marker, {'schema': CONTROLLER_SCHEMA, 'stage': args.stage,
                                      'source_commit': manifest['source_commit'],
                                      'source_freeze_sha256': freeze_sha,
                                      'run_manifest_sha256': digest(args.output/'RUN_MANIFEST.json')})
            started_new = True
            phase = int(args.stage[-1])
            capture_bindings(args.output, stage_input_names(phase), report['input_bindings'])
            validate_prior_controller(args.output, 'prepare', manifest, freeze_sha)
            for prior in range(1, phase):
                validate_prior_controller(args.output, 'phase'+str(prior), manifest, freeze_sha)
            with threadpool_limits(limits=2):
                report.update(process_phase(args, phase))
        report['run_manifest_sha256'] = digest(args.output/'RUN_MANIFEST.json')
        capture_bindings(args.output, stage_output_names(args.stage), report['output_bindings'])
        report['complete'] = True
    except BaseException as exc:
        error = exc; report['error'] = repr(exc)
    finally:
        report['observed_algorithm_acceptance'] = report.get('accepted')
        if started_new:
            try:
                observed = {name for name in stage_output_names(args.stage)
                            if local_path(args.output, name).is_file()}
                capture_bindings(args.output, observed, report['output_bindings'])
            except BaseException as exc:
                report['integrity_errors'].append('partial_output_observation: '+repr(exc))
        try:
            final_freeze, final_sha = check_freeze(args.model)
            if final_sha != freeze_sha:
                raise ValueError('freeze bytes changed during stage')
            if manifest is not None:
                final_manifest = validate_run(args.output, args.model, freeze_sha, final_freeze,
                                              require_dispatch=args.stage != 'prepare')
                if final_manifest != manifest:
                    raise ValueError('run manifest changed during stage')
                if args.stage != 'prepare':
                    validate_prior_controller(args.output, 'prepare', final_manifest, freeze_sha)
                    for prior in range(1, int(args.stage[-1])):
                        validate_prior_controller(args.output, 'phase'+str(prior), final_manifest, freeze_sha)
        except BaseException as exc:
            report['integrity_errors'].append('registration_after: '+repr(exc)); report['complete'] = False
        # Recheck every consumed transport/statistic/B/C/controller byte even
        # when a separate registration check already failed.
        for label in ('input_bindings', 'output_bindings'):
            try:
                verify_bindings(args.output, report[label])
            except BaseException as exc:
                report['integrity_errors'].append(label+'_after: '+repr(exc))
                report['complete'] = False
        if error is not None or report['integrity_errors']:
            report['complete'] = False
            report['accepted'] = False
        report['started_new_controller_stage'] = started_new
        report['wall_seconds'] = time.monotonic()-started
        try:
            written = write_controller_record(args.output, args.stage, report)
            report['terminal_record_path'] = str(written)
        except BaseException as exc:
            report['complete'] = False; report['accepted'] = False
            report['integrity_errors'].append('terminal_record_write: '+repr(exc))
            if error is None:
                error = exc
        print(json.dumps(report, allow_nan=False), flush=True)
    if error is not None:
        raise error
    if not report['complete'] or report.get('accepted') is False:
        raise RuntimeError('registered local stage was incomplete or rejected')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'phase1', 'phase2', 'phase3'])
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-commit')
    run_stage(parser.parse_args())


if __name__ == '__main__':
    main()
