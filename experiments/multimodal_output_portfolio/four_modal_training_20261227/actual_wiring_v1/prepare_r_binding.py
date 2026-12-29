"""Root-local metadata preparation only; no remote I/O or candidate import.

Creates a PROPOSED R binding plus an exact-byte normal-control mirror plan.
It does not issue authorization, launch R, inspect archive members, or read
private content. The frozen R consumer remains the full admission authority.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

PROFILE = Path('/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1')
SOURCE_SHA = 'd0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
EXECUTOR_SHA = 'a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd'
COMMIT = '50ec1553d53cd2250db6d2b6e07a259aa9dcd371'
A_JOB = '1a2b6dd61a0-d253-3c80c'
A_KEY = 'ndu-modal4-stage-a-first-29c21622-20261226-v2r1'
HEX = re.compile(r'[0-9a-f]{64}\Z')
INPUTS = {'normal', 'result', 'science_receipt', 'outer_receipt',
          'science_archive_info', 'control_archive_info', 'process',
          'child_process', 'source_after', 'actual_work_time', 'publication_A'}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def local_bytes(name, cap=16 << 20):
    p = Path(name)
    require(p.is_absolute(), 'Absolute existing local metadata path')
    require(not any('target' in part.lower() or part.lower() == 'private'
                    for part in p.parts), 'Private/target input is outside this helper')
    require(not any(q.is_symlink() for q in (p, *p.parents)), 'No symlink')
    st = p.stat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= cap,
            'Bounded single-link metadata original')
    with p.open('rb') as f:
        before = os.fstat(f.fileno())
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    require(all(getattr(before, k) == getattr(after, k) == getattr(st, k) for k in keys)
            and len(raw) == st.st_size, 'Metadata changed during read')
    return raw


def tool_json(raw):
    outer = json.loads(raw)
    require(type(outer) is dict and outer.get('isError') is False
            and type(outer.get('content')) is list and len(outer['content']) == 1
            and outer['content'][0].get('type') == 'text',
            'Preserve complete successful CallToolResult, not its decoded content')
    return json.loads(outer['content'][0]['text'])


def normal_metadata(paths):
    require(type(paths) is dict and set(paths) == {'request', 'start', 'status', 'logs'},
            'Exactly four local normal originals')
    raw = {k: local_bytes(v) for k, v in paths.items()}
    req = json.loads(raw['request'])
    start, status, logs = [tool_json(raw[k]) for k in ('start', 'status', 'logs')]
    require(start['job']['id'] == status['job_id'] == logs['job_id'] == A_JOB
            and start['launch']['ok'] is True and status['state'] == 'succeeded'
            and status['exit_code'] == 0, 'Actual unique A successful terminal required')
    require(all(status[k] is True for k in
                ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
            and all(status[k] is False for k in ('automatic_retry', 'cancelled', 'timed_out')),
            'Complete durable terminal; no inferred or repaired success')
    for k in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        require(start['job'][k] == req[k], 'Actual original command mismatch: ' + k)
    require(req['host'] == 'rog' and req['executable'] == '/usr/bin/python3.14'
            and req['cwd'] == str(PROFILE) and req['idempotency_key'] == A_KEY,
            'Original A profile and key')
    args = req['args']
    for flag, value in (('--stage', 'A'), ('--source-manifest', SOURCE_SHA),
                        ('--executor-manifest', EXECUTOR_SHA),
                        ('--published-commit', COMMIT),
                        ('--output', str(PROFILE / 'first_generation_q1'))):
        require(args.count(flag) == 1 and args[args.index(flag) + 1] == value,
                'Exact A argument: ' + flag)
    streams = {}
    for key in ('stdout', 'stderr'):
        item = logs[key]
        data = bytes.fromhex(item['bytes_hex'])
        require(item['offset'] == 0 and item['next_offset'] == item['size'] == len(data)
                and item['eof'] is True and data == item['text'].encode('utf8')
                and status['log_bytes'][key] == {'seen': len(data), 'stored': len(data)}
                and status['log_synced'][key] is True and status['log_errors'][key] is None
                and status['log_truncated'][key] is False, 'Full original stream: ' + key)
        streams[key] = identity(data)
    pins = {k: {'path': str(PROFILE / 'normal_A' / (k.upper() + '.original.json')),
                **identity(v)} for k, v in raw.items()}
    mirrors = [{'local_original': paths[k], 'remote_destination': pins[k],
                'copy_exact_bytes_without_reserialization': True,
                'create_only_then_full_readback_required': True} for k in raw]
    return req, pins, mirrors, streams


def assemble(config, frozen):
    require(type(config) is dict and set(config) == INPUTS, 'Exact local metadata inventory')
    require(identity(local_bytes(str(frozen / 'source/SOURCE_MANIFEST.json')))['sha256'] == SOURCE_SHA
            and identity(local_bytes(str(frozen / 'execution/EXECUTOR_MANIFEST.json')))['sha256'] == EXECUTOR_SHA,
            'Frozen V2R1 manifest originals')
    template = json.loads(local_bytes(str(frozen / 'templates/ROOT_STAGE_A_READBACK_BINDING.template.json')))
    request, normal_pins, mirrors, streams = normal_metadata(config['normal'])
    raw = {k: local_bytes(config[k]) for k in INPUTS - {'normal'}}
    data = {k: json.loads(v) for k, v in raw.items() if not k.endswith('_info')}
    pub = data['publication_A']
    require(pub['commit'] == COMMIT and pub['stage'] == 'A'
            and pub['source_manifest_sha256'] == SOURCE_SHA
            and pub['executor_manifest_sha256'] == EXECUTOR_SHA,
            'Actual A publication identity')
    require(request['args'][request['args'].index('--publication-sha256') + 1]
            == identity(raw['publication_A'])['sha256'], 'Original A publication bytes')
    result = data['result']; study = result['study']
    require(result['schema'] == 'ndu.modal4.actual-stage-result.v2' and result['stage'] == 'A'
            and result['passed'] is True and result['source_manifest_sha256'] == SOURCE_SHA
            and result['executor_manifest_sha256'] == EXECUTOR_SHA,
            'Actual A result metadata')
    require(study['schema'] == 'ndu.modal4.stage-a.result.v2'
            and study['actual_named_calls'] == 1102
            and study['actual_calls_by_phase'] == {'inputs': 74, 'baseline_generation': 1028}
            and study['hard_payloads'] == 192 and study['hard_bundles'] == 48
            and all(study[k] == 0 for k in ('new_target_descriptor_payload_reads', 'native_calls',
                                           'encoder_calls', 'training_updates')),
            'Actual A fixed counts; full typed verification remains R work')
    handoff = study['handoff_receipt']
    require(study['handoff_label'] == 'mm4.stage_a.complete_generation_return'
            and handoff['durable'] is True and HEX.fullmatch(handoff['sha256']) is not None,
            'Original complete-generation capture ACK identity')
    process, child, after = [data[k] for k in ('process', 'child_process', 'source_after')]
    require(process['status'] == 'PASSED' and process['error'] is None and not process['finalization_errors']
            and child['exit_code'] == 0 and child['timed_out'] is False
            and child['stream_limit_exceeded'] is False and not child['supervision_errors']
            and after['source_manifest_sha256'] == SOURCE_SHA and after['unchanged'] is True,
            'Original process/child/source-after metadata')
    elapsed = data['actual_work_time']['work_seconds']
    require(type(elapsed) is float and 0 <= elapsed < 600, 'A actual work to retain for B deduction')
    stage = template['stage_A']; stage['job_id'] = A_JOB
    stage['normal_originals'] = normal_pins; stage['handoff_manifest_sha256'] = handoff['sha256']
    for k in ('result', 'science_receipt', 'outer_receipt'):
        stage[k].update(identity(raw[k]))
    for archive, receipt in (('science_archive', 'science_receipt'), ('control_archive', 'outer_receipt')):
        rec = data[receipt]
        require(rec['passed'] is True and rec['error'] is None and not rec['finalization_errors']
                and rec['archive']['preservation_passed'] is True
                and rec['archive']['within_fixed_cap'] is True
                and rec['archive']['full_member_sha_and_eof_crc_checked'] is True,
                'Actual producer archive receipt; independent R remains required')
        info = tool_json(raw[archive + '_info']); pin = rec['archive']['archive_record']
        require(set(pin) == {'bytes', 'sha256'} and type(pin['bytes']) is int
                and HEX.fullmatch(pin['sha256']) is not None and info['path'] == stage[archive]['path']
                and info['size'] == pin['bytes'] and info['sha256'] == pin['sha256']
                and info['metadata']['link_count'] == 1,
                'Whole archive h_file_info must match original receipt')
        stage[archive].update(pin)
    require('PENDING_' not in json.dumps(template), 'No placeholder may enter actual R binding')
    evidence = {'schema': 'ndu.modal4.root-local-r-preparation.v1',
                'metadata_checks_passed': True, 'A_job_id': A_JOB, 'commit': COMMIT,
                'A_work_seconds': elapsed, 'generation_identity': study['generation_identity'],
                'normal_streams': streams,
                'local_original_identities': {k: identity(v) for k, v in raw.items()},
                'normal_original_identities': {k: {n: v[n] for n in ('bytes', 'sha256')}
                                               for k, v in normal_pins.items()},
                'archive_member_or_typed_graph_check_by_this_helper': False,
                'R_full_admission_still_required': True, 'remote_files_written': 0,
                'private_access_authorized': False, 'scientific_or_model_calls': 0,
                'publication_and_START_are_root_only': True}
    return template, mirrors, evidence


def save_new(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return identity(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frozen', type=Path, required=True)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(local_bytes(str(args.metadata), 1 << 20))
    binding, mirrors, evidence = assemble(config, args.frozen)
    require(args.output.is_absolute() and not args.output.exists()
            and not any(p.is_symlink() for p in args.output.parents), 'Fresh absolute local output')
    args.output.mkdir(parents=False, exist_ok=False)
    pins = {}
    for name, value in (('ROOT_STAGE_A_READBACK_BINDING.proposed.json', binding),
                        ('NORMAL_A_MIRROR_PLAN.json', mirrors), ('R_METADATA_CHECK.json', evidence)):
        pins[name] = save_new(args.output / name, value)
    print(json.dumps(pins, sort_keys=True))


if __name__ == '__main__':
    main()
