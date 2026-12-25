"""Metadata-only prerequisite for the known pre-child formatting failure."""
from pathlib import Path


def object_from_tool(m, raw):
    value = m.unique(raw)
    if value.get('status') == 'fulfilled':
        value = value['value']
    m.need(value.get('isError') is not True, 'successful original tool envelope')
    return value.get('structuredContent') or m.unique(value['content'][0]['text'])


def complete_logs(m, status, read):
    m.need(read['job_id'] == status['job_id'] and status['output_durable'] is True and
           status['output_complete'] is True and status['terminal_publication_confirmed'] is True and
           status['timed_out'] is False and status['cancelled'] is False, 'known durable original terminal')
    output = {}
    for name in ('stdout', 'stderr'):
        row = read[name]
        raw = bytes.fromhex(row['bytes_hex'])
        m.need(row['offset'] == 0 and row['eof'] is True and
               row['next_offset'] == row['size'] == len(raw) == status['log_bytes'][name]['stored'] ==
               status['log_bytes'][name]['seen'] and status['log_synced'][name] is True and
               status['log_truncated'][name] is False and status['log_errors'][name] is None,
               'complete unchanged original logs')
        output[name] = raw
    return output


def verify(m, protocol, ready):
    gate = protocol['prechild_failure_boundary']
    raw = {name: m.read(m.ROOT / name, 1 << 20, expected)
           for name, expected in gate['files'].items()}
    old_start = object_from_tool(m, raw['control/V6_ORIGINAL_FAILED_DRIVER_START_RAW.json'])
    old_status = object_from_tool(m, raw['control/V6_ORIGINAL_FAILED_DRIVER_STATUS_RAW.json'])
    old_read = object_from_tool(m, raw['control/V6_ORIGINAL_FAILED_DRIVER_READ_RAW.json'])
    old_protocol = m.unique(m.read(m.ROOT / 'PROTOCOL_FROZEN.json', 1 << 20, gate['original_protocol']))
    m.need(old_start['job']['id'] == old_status['job_id'] == gate['original_driver_job_id'] and
           old_start['job']['host'] == 'rog' and old_start['reused'] is False and
           old_start['job']['args'] == ['-c', old_protocol['h_command']] and
           old_start['job']['idempotency_key'] == old_protocol['h_idempotency_key'] and
           old_status['state'] == 'failed' and old_status['exit_code'] == 1,
           'exact original failed parent, never replayed')
    logs = complete_logs(m, old_status, old_read)
    m.need(logs['stdout'] == b'' and logs['stderr'].endswith(
        b'ValueError: unchanged official limits generator applied to local identity\n'),
        'same source-verified failure before CHILD_START/Popen')
    stopped = m.unique(m.read(m.ROOT / 'control/run_once/STOPPED.json', 65536, gate['original_stop']))
    m.need(stopped['completed'] == [] and stopped['current_batch'] == 1 and
           stopped['error_type'] == 'ValueError' and stopped['error'] ==
           'unchanged official limits generator applied to local identity' and
           not (m.ROOT / 'control/run_once/END.json').exists(), 'original pre-child stop retained')
    diagnostic_raw = raw['control/V6_PRECHILD_FORMAT_DIAGNOSIS.json']
    diagnostic = m.unique(diagnostic_raw)
    ds = object_from_tool(m, raw['control/V6_PRECHILD_DIAGNOSIS_STATUS_RAW.json'])
    dr = object_from_tool(m, raw['control/V6_PRECHILD_DIAGNOSIS_READ_RAW.json'])
    m.need(ds['job_id'] == gate['diagnostic_job_id'] and ds['state'] == 'succeeded' and
           ds['exit_code'] == 0, 'bounded pure-format diagnosis terminal')
    dlogs = complete_logs(m, ds, dr)
    m.need(dlogs['stdout'] == diagnostic_raw and dlogs['stderr'] == b'' and
           diagnostic['prepared'] == protocol['prepared_local'] and diagnostic['complete'] is True and
           diagnostic['scientific_child_artifacts_absent'] == 171 and
           all(diagnostic[k] == 0 for k in ('new_Actor', 'new_DP', 'new_LP', 'candidate_files_decoded')),
           'all19 saved metadata-only diagnosis')
    m.need([r['batch_index'] for r in diagnostic['rows']] == list(range(1, 20)), 'diagnostic complete axis')
    for row, proof in zip(ready['batches'], diagnostic['rows']):
        m.need(proof['unchanged_bootstrap'] == row['bootstrap'] and
               proof['official_order_regeneration_exactly_equal'] is True and
               proof['profile_value_equal'] is True and proof['missing_child_artifacts'] == 9,
               'full original bootstrap byte equality after ordering only')
        job = Path(row['directory'])
        paths = [job / n for n in ('CHILD_START.json', 'CHILD_PID.json', 'CHILD_WAIT.json',
            'CHILD_END.json', 'VERIFIED.json', 'stdout.log', 'stderr.log')]
        paths += [job / 'work' / n for n in ('hepta-process-resources.json', 'FIXED_C_RESULT.zip')]
        m.need(all(not q.exists() and not q.is_symlink() for q in paths), 'all19 actual child slots still unstarted')
    return dict(original_driver_job_id=gate['original_driver_job_id'], old_parent_failed=True,
                scientific_children_previously_started=0, unchanged_bootstrap_matches=19,
                scientific_slots_preserved=19, original_protocol=gate['original_protocol'],
                original_failure_files=gate['files'], no_scientific_result_replayed=True)
