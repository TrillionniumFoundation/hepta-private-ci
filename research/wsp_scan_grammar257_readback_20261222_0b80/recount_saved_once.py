"""Recount immutable completed records; never load models or execute upstream code."""
import hashlib
import json
import os
from pathlib import Path
import resource
import time
from fractions import Fraction

ROOT = Path(__file__).resolve().parent


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    protocol = json.loads((ROOT / 'RECOUNT_PROTOCOL_FROZEN.json').read_text())
    code = Path(__file__).read_bytes()
    assert hashlib.sha256(code).hexdigest() == protocol['source_sha256']
    assert protocol['status'] == 'FROZEN_ONE_SAVED_RECORD_RECOUNT'
    output = ROOT / 'recount_completed'
    output.mkdir(exist_ok=False)
    records, verified_shas = {}, {}
    byte_count = 0
    for item in protocol['inputs']:
        raw = (ROOT / item['local']).read_bytes()
        assert len(raw) == item['bytes'] <= 65536
        assert hashlib.sha256(raw).hexdigest() == item['sha256']
        verified_shas[item['local']] = item['sha256']
        byte_count += len(raw)
        assert byte_count <= 1 << 20
        if item['local'].endswith('.json'):
            records[item['local']] = json.loads(raw)
    def h_payload(name):
        obj = records[name]
        assert obj['isError'] is False and len(obj['content']) == 1
        return json.loads(obj['content'][0]['text'])
    status, logs = h_payload('ORIGINAL_H_STATUS_RAW.json'), h_payload('ORIGINAL_H_READ_RAW.json')
    assert status['job_id'] == logs['job_id'] == '1a29d54c82e-d253-98b6'
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
    for stream in ('stdout', 'stderr'):
        row = logs[stream]
        raw = bytes.fromhex(row['bytes_hex'])
        assert row['offset'] == 0 and row['eof'] and row['size'] == row['next_offset'] == len(raw)
        assert status['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)}
        assert status['log_synced'][stream] and not status['log_truncated'][stream]
    epoch, target = records['EPOCH_RESULT.json'], records['PROTOCOL.json']
    assert epoch['completed'] and epoch['optimizer_updates'] == 600
    assert epoch['protocol_sha256'] == protocol['original_protocol_sha256']
    assert target['fit_rows'] == 2065 and target['permitted_coordinates'] == 257 and target['check_queries'] == 8
    checks, rows = [], []
    for lr_index in (0, 1):
        key = 'rulegen_same257_lr%d/result.json' % lr_index
        data = records[key]
        child = next(c for c in epoch['children'] if c['id'] == 'rulegen_same257_lr%d' % lr_index)
        assert child['result_sha256'] == verified_shas[key]
        assert data['status'] == 'completed' and data['phase'] == 'completed'
        assert data['counts']['optimizer_completed'] == data['counts']['backward_completed'] == 300
        assert data['protocol']['lr_index'] == lr_index and data['protocol']['permitted_coordinates'] == 257
        assert data['protocol']['published_WSP_values_used_in_training'] is False
        assert len(data['selection']['checks']) == len(data['candidates']) == 4
        assert all(c['changed_bitwise'] == 257 for c in data['candidates'])
        for c in data['selection']['checks']:
            assert c['n_changed'] == 257 and c['score'] == c['fixed'] - c['broken']
            checks.append(dict(lr_index=lr_index, global_query_index=4*lr_index+c['query_index'], **c))
        score = data['scores']['selected']
        assert score['old']['n'] == 1000 and score['old']['broken'] == score['old']['fixed'] == 0
        rows.append(dict(lr=data['lr'], selected=data['selection']['selected'],
            child_sha256=score['child_sha256'], new_correct=score['new']['fixed'], old_correct=996,
            fit_overlap_correct=score['fit_coverage']['in_fit_set']['fixed'],
            not_in_fit_correct=score['fit_coverage']['not_in_fit_set']['fixed']))
    winner = max(checks, key=lambda c: (c['score'], -c['n_changed'], -c['global_query_index']))
    assert winner['score'] > 0 and winner['global_query_index'] == 7
    selected = rows[winner['lr_index']]
    assert selected['child_sha256'] == winner['child_sha256']
    result = dict(schema='hepta-saved-grammar257-recount-v1', complete=True,
        original_job=status['job_id'], original_protocol_sha256=epoch['protocol_sha256'],
        inputs_verified=len(protocol['inputs']), input_bytes=byte_count,
        input_counter_scope='ten fixed source/evidence files; interpreter, script and protocol bytes excluded',
        all_eight_checks=checks, both_trajectories=rows,
        global_selector='max score, min changed, earliest global query; include parent score0',
        selected=selected, selected_by_historical_test=False, historical_test_exposed=True,
        historical_new_count=2568, historical_old_count=1000, fit_overlap_count=684,
        not_in_fit_count=1884, WSP_reference_new_correct=2563,
        WSP_minus_selected_correct=2563-selected['new_correct'],
        WSP_minus_selected_accuracy_exact=str(Fraction(2563-selected['new_correct'], 2568)),
        original_child_CPU_seconds=epoch['aggregate_child_CPU_seconds'],
        original_epoch_wall_seconds=epoch['wall_seconds'], original_coordinator_CPU_seconds=epoch['coordinator_CPU_seconds'],
        raw_predictions_or_checkpoint_arrays_recovered=False,
        new_model_calls=0, new_gradient_steps=0, new_weight_candidates=0,
        equal_information_and_compute_with_WSP_established=False,
        local_CPU_before_write=time.process_time(), local_wall_before_write=time.monotonic()-started)
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    with (output/'RESULT.json').open('xb') as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    print(json.dumps(dict(complete=True, result_bytes=len(raw), result_sha256=hashlib.sha256(raw).hexdigest(),
        CPU_after_fsync=time.process_time(), wall_after_fsync=time.monotonic()-started,
        new_model_calls=0, new_gradient_steps=0)))


if __name__ == '__main__':
    main()
