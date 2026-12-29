"""Admit the original three successful corners without another evaluation."""
import sys
from pathlib import Path
import pc_contract as C
import pc_io as io

def _normal(raw, receipt_raw):
    import attribution_admission as A
    request, start, status, logs = (A.unwrap(raw[k]) for k in ('request', 'start', 'status', 'logs'))
    if set(io.parse(raw['start'])) == {'request', 'response'}:
        io.need(io.parse(raw['start'])['request'] == request, 'Original normal request wrapper')
    job = start['job']; job_id = job['id']
    io.need(job_id == status['job_id'] == logs['job_id'] == '1a2bee58d97-49c7-dca8',
            'Exact original attribution job, not a new invocation')
    for k in ('host', 'executable', 'cwd', 'args', 'idempotency_key'):
        io.need(job[k] == request[k], 'Historical launch request equality: ' + k)
    io.need(request['host'] == 'desktop' and request['executable'] == '/usr/bin/python3'
        and request['cwd'] == A.ROOT and request['idempotency_key'] == A.KEY + '-once'
        and request['timeout_seconds'] == 60 and request['memory_max_bytes'] == 512 << 20
        and request['cpu_quota_percent'] == 100 and request['nice'] == 15,
        'Exact original attribution resource profile')
    io.need(job['env_keys'] == [] and job['launch_error'] is None and job['launch_state'] == 'launched'
        and start['launch']['ok'] is True and start['audit_recorded'] is True, 'Actual successful launch')
    io.need(status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
        and all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed', 'audit_recorded'))
        and all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled'))
        and logs['audit_recorded'] is True, 'Original successful complete durable terminal')
    streams = {}
    for kind in ('stdout', 'stderr'):
        row = logs[kind]; b = bytes.fromhex(row['bytes_hex'])
        io.need(type(row['size']) is int and len(b) == row['size'] == row['next_offset'] <= 16384
            and row['offset'] == 0 and row['eof'] is True
            and status['log_bytes'][kind] == {'seen': len(b), 'stored': len(b)}
            and status['log_errors'][kind] is None and status['log_synced'][kind] is True
            and status['log_truncated'][kind] is False, 'Entire original stream and EOF: ' + kind)
        if 'text' in row:
            io.need(b.decode('utf8') == row['text'], 'Original stream text/hex relation')
        streams[kind] = b
    io.need(streams['stdout'] == receipt_raw and streams['stderr'] == b'', 'Actual receipt exactly equals full stdout')
    return {'job_id': job_id, 'normal': {k: io.pin(v) for k, v in raw.items()},
            'stdout': io.pin(streams['stdout']), 'stderr': io.pin(streams['stderr'])}

def admit(root, guard):
    """Full small attribution ZIP; old large-corner review remains explicit root trust."""
    sys.path.insert(0, str(root / 'dependencies/history_admission'))
    import attribution_admission as A
    wanted = io.parse(io.read(root / 'metadata/HISTORICAL_PINS.json', 65536, guard))
    originals = {}
    for name, desc in wanted.items():
        io.relative(name); b = io.read(root / 'historical' / name, 1 << 20, guard)
        io.need(io.pin(b) == desc, 'Fixed complete historical original: ' + name)
        originals[name] = b
    receipt_raw = originals['RECEIPT.original.json']; receipt = io.parse(receipt_raw)
    normal = _normal({k: originals['NORMAL_' + k.upper() + '.original.json']
                      for k in ('request', 'start', 'status', 'logs')}, receipt_raw)
    io.need(receipt['schema'] == 'ndu.shared-W.attribution-receipt.v1' and receipt['passed'] is True
        and receipt['source_manifest_sha256'] == C.HISTORY_SOURCE and receipt['analysis_calls'] == 1
        and receipt['error'] is None and receipt['preservation_errors'] == []
        and receipt['model_endpoint_adoption'] is False and receipt['old_decision_changed'] is False,
        'Actual attribution success did not adopt a model')
    packed = originals['ATTRIBUTION.original.zip']
    io.need({k: receipt['archive'][k] for k in ('bytes', 'sha256')} == io.pin(packed)
        and receipt['archive']['full_readback'] is True, 'Historical whole archive pin')
    files = io.unpack(packed, 2 << 20, 64, 1 << 20, guard)
    io.need(len(files) == receipt['archive']['members'] == 11 and io.pin(files['RESULT.json']) == receipt['result'],
        'All historical attribution members and standalone result relation')
    source = io.unpack(files['SOURCE_ORIGINALS.zip'], 2 << 20, 80, 262144, guard)
    source_mf = source['SOURCE_MANIFEST.json']
    io.need(io.pin(source_mf)['sha256'] == C.HISTORY_SOURCE, 'Original attribution source identity')
    source_files = io.parse(source_mf)['files']
    io.need(set(source) == set(source_files) | {'SOURCE_MANIFEST.json'}
        and all(io.pin(source[n]) == row for n, row in source_files.items()), 'Every exact historical source member')
    io.need(source['source/attribution_admission.py'] == io.read(
        root / 'dependencies/history_admission/attribution_admission.py', 65536, guard),
        'The original actual admission implementation is unchanged')
    A.parent_closure(source, guard)
    parent = io.unpack(source['provenance/ce498.SOURCE_ORIGINALS.original.zip'], 2 << 20, 128, 262144, guard)
    for n in ('__init__', 'profile', 'words', 'dyadic', 'de_math', 'contract', 'math_cells', 'records', 'evaluate', 'compare'):
        local = io.read(root / ('dependencies/kernel/strict_n2/' + n + '.py'), 65536, guard)
        io.need(local == parent['dependencies/kernel/strict_n2/' + n + '.py'], 'Same actual corner arithmetic file: ' + n)
    old_before = io.parse(files['SOURCE_BEFORE.json']); old_after = io.parse(files['SOURCE_AFTER.json'])
    io.need(files['SOURCE_BEFORE.json'] == files['SOURCE_AFTER.json'] and old_before == old_after
        and old_before['manifest'] == io.pin(source_mf) and old_before['files'] == source_files,
        'Exact complete historical before/after source closure')
    inp = io.unpack(files['INPUT_ORIGINALS.zip'], 2 << 20, 64, 262144, guard)
    io.need(io.parse(files['INPUT_INDEX.json']) == {k: io.pin(v) for k, v in inp.items()}, 'All historical input originals')
    binding_raw, review_raw = inp['binding.original.json'], inp['review.original.json']
    binding = io.parse(binding_raw)
    selected = {label: inp[label + '.original.json'] for label, _, _ in A.references(binding)}
    old_admission = A.admit(C.HISTORY_SOURCE, binding_raw, review_raw, selected)
    io.need(io.encode(old_admission) == files['ADMISSION.json'], 'Full original three-corner normal/index/review relation')
    report = io.parse(files['RESULT.json'])
    corners = {name: selected[name + '.result'] for name in C.CORNERS}
    io.need(report['corner_pins'] == {k: io.pin(v) for k, v in corners.items()}, 'All three exact value origins')
    io.need(io.pin(selected['baseline_input']) == C.BASELINE and io.pin(selected['trial_input']) == C.TRIAL,
        'Fixed baseline and Jpriority literal originals')
    complete = io.parse(originals['ROOT_COMPLETE_READBACK.original.json'])
    io.need(complete['all_checks_passed'] is True and complete['archive'] == io.pin(packed)
        and complete['members'] == {k: io.pin(v) for k, v in files.items()},
        'Already saved full attribution readback, not a future flag')
    return {'baseline': selected['baseline_input'], 'trial': selected['trial_input'], 'corners': corners,
        'old_attribution': files['RESULT.json'], 'report': {
            'schema': C.PROFILE + '.history-admission', 'normal': normal,
            'archive': io.pin(packed), 'all_small_history_originals': {k: io.pin(v) for k, v in originals.items()},
            'corners': old_admission['corners'], 'old_attribution_result': io.pin(files['RESULT.json']),
            'old_large_corner_archives_rehashed_here': False,
            'old_complete_large_archive_reviews_are_root_origin_trust': True,
            'new_old_corner_evaluator_calls': 0}}
