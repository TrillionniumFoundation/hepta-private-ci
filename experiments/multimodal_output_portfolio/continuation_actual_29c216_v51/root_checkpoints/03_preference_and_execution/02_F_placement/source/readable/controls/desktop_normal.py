"""Saved actual Hepta normal envelopes, inherited canonical job ABI; no service calls."""
import re
from pathlib import Path
from desktop_io import canonical, external, need, parse, pin as descriptor

def tool(raw):
    value = parse(raw)
    need(type(value) is dict, 'Original normal object')
    if 'content' in value:
        need(not value.get('isError'), 'Original normal tool did not fail')
        if value.get('structuredContent') is not None:
            value = value['structuredContent']
        else:
            texts = [x['text'] for x in value['content'] if x.get('type') == 'text']
            need(len(texts) == 1, 'One original normal JSON text')
            value = parse(texts[0])
    need(type(value) is dict, 'Structured original normal result')
    return value


def normal(records, *, expected_job, expected_key, expected_request=None):
    need(type(expected_job) is str and re.fullmatch(r'[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}', expected_job), 'Actual normal job identity')
    need(set(records) == {'request', 'start', 'status', 'logs'}, 'Four complete actual normal controls')
    raw = {k: external(v, 20 << 20) for k, v in records.items()}
    request = parse(raw['request'])
    start, status, logs = (tool(raw[k]) for k in ('start', 'status', 'logs'))
    need(request['idempotency_key'] == expected_key and start['job']['id'] == expected_job
         and status['job_id'] == logs['job_id'] == expected_job and start['launch']['ok'] is True
         and status['state'] == 'succeeded' and status['exit_code'] == 0
         and all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
         and all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled')),
         'Original complete normal success and durable publication')
    for name in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        need(start['job'][name] == request[name], 'Actual start agrees with original request: ' + name)
    if expected_request is not None:
        need(canonical(request) == canonical(expected_request), 'Exact typed frozen normal invocation including resource limits')
    streams = {}
    for name in ('stdout', 'stderr'):
        row = logs[name]; body = bytes.fromhex(row['bytes_hex'])
        need(row['offset'] == 0 and row['next_offset'] == row['size'] == len(body)
             and row['eof'] is True and row['text'].encode('utf-8') == body
             and status['log_bytes'][name] == {'seen': len(body), 'stored': len(body)}
             and status['log_errors'][name] is None and status['log_synced'][name] is True
             and status['log_truncated'][name] is False, 'Original complete durable normal ' + name)
        streams[name] = body
    return {'request': request, 'job_id': expected_job, 'originals': {k: descriptor(v) for k, v in raw.items()},
            'streams': streams}

