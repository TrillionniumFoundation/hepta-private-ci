"""Actual normal request/start/status/full streams; original envelopes retained."""
from inert_json import parse_json
from reader_io import require, same, pin


def unwrap(raw):
    value = parse_json(raw)
    if type(value) is dict and set(value) == {'request','response'}:
        require(type(value['request']) is dict and type(value['response']) is dict,
                'Complete preserved root request/response wrapper')
        value = value['response']
    if type(value) is dict and type(value.get('structuredContent')) is dict:
        value = value['structuredContent']
    elif type(value) is dict and 'content' in value:
        require(value.get('isError') is not True and type(value['content']) is list,
                'Original successful tool envelope')
        texts = [c['text'] for c in value['content'] if c.get('type') == 'text']
        require(len(texts) == 1, 'One complete original normal tool JSON')
        value = parse_json(texts[0])
    require(type(value) is dict, 'Actual normal JSON object')
    return value


def expected_request(request_args, binding_sha):
    import iwr_contract as R
    root = R.PRODUCER_ROOT; source = root+'/source_package'
    require(set(request_args)=={'root','source_sha','binding','binding_sha','output'}
        and request_args['root']==source and request_args['source_sha']==R.PRODUCER_SOURCE
        and request_args['binding_sha']==binding_sha and request_args['output']==root+'/first_iterative_v1',
        'Original producer exact frozen entry/source/output')
    from pathlib import PurePosixPath
    path=PurePosixPath(request_args['binding'])
    require(path.is_absolute() and str(path)==request_args['binding'] and '..' not in path.parts
            and path.parent.parent==PurePosixPath(root), 'Original explicit metadata directory in producer root')
    direct = {'host':'desktop','executable':'/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python',
        'args':['-I','-B','-u',source+'/source/run_once.py','--root',source,'--source-sha',R.PRODUCER_SOURCE,
                '--binding',str(path),'--binding-sha',binding_sha,'--output',root+'/first_iterative_v1'],
        'cwd':root,'idempotency_key':R.PRODUCER_KEY,'cpu_quota_percent':100,
        'memory_max_bytes':16<<30,'nice':15,'timeout_seconds':20100}
    from preexec_placement import exact_request
    return exact_request(direct)


def verify(raws, arm, binding_sha, receipt, save):
    require(set(raws) == {'request', 'start', 'status', 'logs'}, 'All four complete normal originals')
    decoded = {}
    for kind, raw in raws.items():
        save('normal/' + kind + '.original.json', raw)
        decoded[kind] = unwrap(raw)
    request, start, status, logs = (decoded[k] for k in ('request', 'start', 'status', 'logs'))
    original_start = parse_json(raws['start'])
    if set(original_start) == {'request','response'}:
        require(same(original_start['request'],request), 'Preserved START wrapper exact request')
    require(same(request, expected_request(arm, binding_sha)), 'Exact fixed iterative producer request/resources')
    job = start['job']; job_id = job['id']
    require(type(job_id) is str and job_id == status['job_id'] == logs['job_id'], 'Canonical START job.id identity')
    for field in ('host', 'cwd', 'executable', 'args', 'idempotency_key'):
        require(job[field] == request[field], 'Actual launched original ' + field)
    require(job['env_keys'] == [] and job['launch_error'] is None and job['launch_state'] == 'launched'
            and start['launch']['ok'] is True and start['audit_recorded'] is True, 'Actual normal launch admitted')
    require(status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
            and status['output_complete'] is True and status['output_durable'] is True
            and status['terminal_publication_confirmed'] is True and status['automatic_retry'] is False
            and status['timed_out'] is False and status['cancelled'] is False
            and status['audit_recorded'] is True and logs['audit_recorded'] is True,
            'Authoritative successful durable normal terminal')
    streams = {}
    for kind in ('stdout', 'stderr'):
        stream = logs[kind]; raw = bytes.fromhex(stream['bytes_hex'])
        require(type(stream['size']) is int and len(raw) == stream['size'] == stream['next_offset']
                and stream['offset'] == 0 and stream['eof'] is True
                and status['log_bytes'][kind] == {'seen': len(raw), 'stored': len(raw)}
                and status['log_errors'][kind] is None and status['log_synced'][kind] is True
                and status['log_truncated'][kind] is False, 'Entire original ' + kind + ' range/EOF/durability')
        if 'text' in stream: require(raw.decode('utf8') == stream['text'], 'Original stream text/bytes agreement')
        save('normal/' + kind + '.original.bin', raw); streams[kind] = raw
    from preexec_placement import stdout
    placement = stdout(streams['stdout'], receipt)
    return {'job_id': job_id, 'request_pin': pin(raws['request']),
            'stdout': pin(streams['stdout']), 'stderr': pin(streams['stderr']),
            'terminal_complete_durable': True, 'nonempty_stderr_is_preserved_not_silently_filtered': True,
            'exact_cpu23_preexec_placement': placement}
