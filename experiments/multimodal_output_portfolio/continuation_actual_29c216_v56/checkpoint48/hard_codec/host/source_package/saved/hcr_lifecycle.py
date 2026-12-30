"""Exact local HeptaRuntime launch/status/full-log joins. No process or cloud calls."""


def verify(spec, receipt_raw, review_raw, manifest_sha, read_original, H):
    def unwrap(raw):
        value = H.parse(raw)
        if type(value) is dict and 'content' in value:
            H.need(value.get('isError', False) is False and type(value['content']) is list,
                   'Original successful public MCP envelope')
            texts = [row['text'] for row in value['content'] if row.get('type') == 'text']
            H.need(len(texts) == 1 and type(texts[0]) is str, 'One untouched original content text')
            value = H.parse(texts[0].encode('utf-8'))
        H.need(type(value) is dict, 'Complete actual local lifecycle result')
        return value
    H.need(type(spec) is dict and set(spec) == {'normal', 'start', 'status', 'read_pages'},
           'All actual local lifecycle roles, no cloud substitution')
    normal_raw = read_original(spec['normal'], 256 << 10)
    normal = H.parse(normal_raw)
    template = H.parse((H.SOURCE / 'templates/NORMAL_RUN_HOST.template.json').read_bytes())
    template['args'] = [manifest_sha if arg == '__SOURCE_MANIFEST_SHA256__' else
        H.pin(review_raw)['sha256'] if arg == '__ROOT_REVIEW_SHA256__' else arg for arg in template['args']]
    template['stdin'] = review_raw.decode('utf-8')
    H.need(H.encode(normal) == H.encode(template), 'Exact new host normal, only source/root-review fields filled')
    start = unwrap(read_original(spec['start'], 128 << 10))
    status = unwrap(read_original(spec['status'], 128 << 10))
    H.need(start.get('reused') is False and start.get('local_record_pending') is False
        and type(start.get('launch')) is dict and start['launch'].get('ok') is True
        and type(start.get('job')) is dict, 'One original actually confirmed local launch')
    job = start['job']; job_id = job['id']
    H.need(type(job_id) is str and job_id and job['args'] == normal['args'] and job['cwd'] == normal['cwd']
        and job['executable'] == normal['executable'] and job['host'] == 'rog'
        and job['idempotency_key'] == normal['idempotency_key']
        and job['env_keys'] == sorted(normal.get('env', {})) and job['launch_state'] == 'launched'
        and job['launch_error'] is None, 'Actual launch fields equal the reviewed fixed local request')
    H.need(status['job_id'] == job_id and status['state'] == 'succeeded'
        and type(status['exit_code']) is int and status['exit_code'] == 0
        and status['output_complete'] is True and status['output_durable'] is True
        and status['timed_out'] is False and status['cancelled'] is False
        and status['terminal_publication_confirmed'] is True, 'Actual complete/durable successful terminal')
    pages = spec['read_pages']; H.need(type(pages) is list and 1 <= len(pages) <= 16, 'Bounded all original log pages')
    streams = {'stdout': bytearray(), 'stderr': bytearray()}; sizes = {}; eof = {}
    for descriptor in pages:
        page = unwrap(read_original(descriptor, 512 << 10))
        H.need(page['job_id'] == job_id and page['audit_recorded'] is True, 'Each log page joins this one actual job')
        for name, raw in streams.items():
            row = page[name]
            H.need(type(row) is dict and set(row) == {'bytes_hex', 'eof', 'next_offset', 'offset', 'size', 'text'}
                and all(type(row[k]) is int for k in ('offset', 'next_offset', 'size'))
                and type(row['bytes_hex']) is str and len(row['bytes_hex']) <= 131072
                and len(row['bytes_hex']) % 2 == 0 and type(row['eof']) is bool,
                'Complete exact 64KiB public log slice')
            piece = bytes.fromhex(row['bytes_hex'])
            H.need(piece.hex() == row['bytes_hex'] and piece.decode('utf-8') == row['text']
                and row['offset'] == len(raw) and row['next_offset'] == row['offset'] + len(piece),
                'Contiguous exact original log byte/text correspondence')
            if name in sizes:
                H.need(sizes[name] == row['size'], 'Log size fixed across original pages')
            sizes[name] = row['size']; raw.extend(piece); eof[name] = row['eof']
            H.need(len(raw) <= 256 << 10 and (not row['eof'] or row['next_offset'] == row['size']),
                'No truncation of the whole bounded local log')
    for name, raw in streams.items():
        H.need(eof[name] is True and len(raw) == sizes[name] == status['log_bytes'][name]['seen']
            == status['log_bytes'][name]['stored'] and status['log_errors'][name] is None
            and status['log_truncated'][name] is False and status['log_synced'][name] is True,
            'Every local log byte to EOF, durable with no missing output')
    H.need(bytes(streams['stdout']) == receipt_raw and bytes(streams['stderr']) == b'',
        'Complete terminal stdout is exactly the saved local receipt and stderr is empty')
    return {'passed': True, 'host': 'rog', 'job_id': job_id, 'idempotency_key': normal['idempotency_key'],
            'read_pages': len(pages), 'normal': H.pin(normal_raw),
            'normal_executable':normal['executable'], 'normal_args':normal['args'],
            'stdout': H.pin(bytes(streams['stdout'])), 'stderr': H.pin(bytes(streams['stderr'])),
            'new_H_or_cloud_actions': 0}
