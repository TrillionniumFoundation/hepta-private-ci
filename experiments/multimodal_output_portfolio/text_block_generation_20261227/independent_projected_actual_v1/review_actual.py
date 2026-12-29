"""Root review of retained independent-consumer originals; no model execution."""
from pathlib import Path
import hashlib
import json
import struct
import time

P = Path(__file__).resolve().parent
W = P.parent
A = P / 'actual_originals'

def main():
    started = time.perf_counter()
    checks = []
    def check(name, ok):
        if not ok:
            raise AssertionError(name)
        checks.append(name)
    def tool(name):
        raw = json.loads((P/name).read_text())
        check('tool success:' + name, not raw.get('isError'))
        return json.loads(raw['content'][0]['text'])
    status = tool('NORMAL_STATUS.tool.json')
    logs = tool('NORMAL_LOGS.tool.json')
    launch = tool('NORMAL_START.tool.json')
    request = json.loads((P/'NORMAL_REQUEST.json').read_text())
    check('single bound consumer identity', launch['job']['id'] == status['job_id'] ==
          logs['job_id'] == '1a2b6868e2a-d253-3ba06')
    for key in ('args', 'cwd', 'executable', 'idempotency_key'):
        check('request:' + key, launch['job'][key] == request[key])
    check('normal completed', status['state'] == 'succeeded' and status['exit_code'] == 0
          and status['output_complete'] and status['output_durable']
          and not status['timed_out'] and not status['cancelled'])
    for stream in ('stdout', 'stderr'):
        v = logs[stream]
        b = bytes.fromhex(v['bytes_hex'])
        check('full stream:' + stream, b == v['text'].encode() and v['offset'] == 0
              and len(b) == v['next_offset'] == v['size'] and v['eof'])
        check('durable stream:' + stream, status['log_bytes'][stream]['seen'] ==
              status['log_bytes'][stream]['stored'] == len(b)
              and not status['log_truncated'][stream] and status['log_synced'][stream])
        (P/(stream+'.original')).write_bytes(b)
    reports = [json.loads(line) for line in logs['stdout']['text'].splitlines()]
    check('progress marker then complete audit', len(reports) == 2 and
          reports[0]['full_audit_still_pending'] and reports[1]['passed'])
    result = json.loads((A/'READBACK_RESULT.json').read_text())
    full_checks = json.loads((A/'CHECKS.json').read_text())
    check('10128 retained checks', full_checks['passed'] and len(full_checks['checks']) ==
          result['checks'] == reports[1]['checks'] == 10128)
    for i, row in enumerate(full_checks['checks']):
        check('retained check ' + str(i), row['passed'] is True and bool(row['check']))
    process = json.loads((A/'PROCESS.json').read_text())
    receipt = json.loads((A/'first_readback_v1.RECEIPT.json').read_text())
    check('process and finalizer', process['status'] == 'PASSED' and process['error'] is None
          and not process['finalization_errors'] and receipt['passed']
          and receipt['error'] is None and not receipt['finalization_errors'])
    check('bound original and independent jobs', process['independent_job'] == status['job_id']
          == result['independent_audit_new_job'] and process['original_job'] ==
          result['original_job'] == receipt['original_job'] == '1a2b66db5fe-d253-3b5a2')
    archive = receipt['archive']
    info = tool('ARCHIVE_INFO.tool.json')
    check('final audit archive current identity', archive['archive_record'] ==
          reports[1]['archive'] == { 'bytes': info['size'], 'sha256': info['sha256'] })
    check('archive closure', archive['preservation_passed'] and archive['within_fixed_cap']
          and archive['full_member_sha_and_eof_crc_checked'] and not archive['errors']
          and archive['verification']['members'] == 90)
    original_binding = json.loads((P/'INPUT_BINDING.json').read_text())
    for label, count in (('outer', 119), ('science', 32)):
        ar = result['original_archives'][label]
        check('original archive:' + label, ar['archive_record'] == original_binding['archives'][label]
              and ar['members'] == count and ar['full_member_sha_and_eof_crc_checked'])
    source_after = json.loads((A/'SOURCE_AFTER.json').read_text())
    source_manifest = json.loads((W/'runtime_hia_t_v3r2_readonly_v1/source/SOURCE_MANIFEST.json').read_text())
    check('source remained frozen', source_after['unchanged'] and
          source_after['files'] == source_manifest['files'])
    expected = {'captures':3063, 'events':2, 'frames':3065, 'groups':101,
                'named_calls_actual_recorded_durable':1208, 'snapshots':647,
                'old_parameter_words_unchanged':829287, 'T_parameter_words_each':6392,
                'T_owners':3, 'LP_returns':2, 'hard_bundles':24, 'hard_payloads':96,
                'native_primal_calls':8, 'physical_q_steps':128}
    for key, value in expected.items():
        check('original structure:' + key, result[key] == value)
    for key in ('new_scientific_calls', 'new_target_source_reads',
                'new_codec_or_score_or_LP_or_native_calls'):
        check('no new model or source calls:' + key, result[key] == 0)
    check('actual projected words bound', result['all_original_postprojection_Fraction_margins_verified']
          and result['raw_LP_returns_and_gamma_preserved']
          and result['supported_owner_source'] == 'proposal_check.projected_x'
          and result['complete_saved_result_binding']['passed']
          and result['complete_saved_result_binding']['all_summary_fields_bound_to_original_typed_graph'])
    check('old failure and unknown history preserved', not result['original_failure_relabelled']
          and result['old_T2_failure']['status'] == 'FAILED'
          and result['launch_history']['original_historical_execution'] == 'unknown'
          and result['launch_history']['future_original_launch_fenced']
          and not result['launch_history']['current_original_process_quiescence_proved'])
    original = json.loads((W/'root_T_actual_v3r2/actual_originals/RESULT.json').read_text())
    fixed = result['outcome']['fixed_objectives']
    check('same six modes', set(fixed) == set(original['actual_objectives']) and len(fixed) == 6)
    for mode, row in fixed.items():
        for new, old in (('NDU', 'recursive_ndu'), ('CE', 'external_ce')):
            value = original['actual_objectives'][mode][old]
            check('objective word:' + mode + ':' + new,
                  struct.pack('<d', row[new]) == struct.pack('<d', value)
                  and row[new+'_hex'] == value.hex())
    check('Direct exactly ties static', fixed['shared_T_static'] == fixed['strong_direct_T'])
    check('dynamic remains below static', fixed['shared_T_dynamic']['NDU'] < fixed['shared_T_static']['NDU'])
    review = {'schema':'ndu.T.complete-independent-consumer.root-review.v1',
              'passed':True, 'root_checks':len(checks), 'consumer_checks':10128,
              'normal_job':status['job_id'], 'original_job':result['original_job'],
              'original_structure':expected, 'six_objectives':fixed,
              'original_archives_rechecked_by_independent_consumer':True,
              'audit_archive':{'path':info['path'], 'bytes':info['size'], 'sha256':info['sha256'],
                               'members':90, 'remote_full_archive_verified':True,
                               'root_downloaded_whole_audit_archive':False},
              'consumer_work_seconds':process['wall_seconds'],
              'consumer_peak_rss_kib':process['max_rss_kib'],
              'new_scientific_calls':0, 'new_target_source_reads':0,
              'historical_failure_or_unknown_relabelled':False,
              'unseen_quality_or_global_IEEE_optimum_claimed':False,
              'wall_seconds':time.perf_counter()-started}
    (P/'ROOT_ACTUAL_REVIEW.json').write_text(json.dumps(review,indent=2)+'\n')
    (P/'ROOT_CHECKS.json').write_text(json.dumps({'passed':True,'checks':checks},indent=2)+'\n')
    print(json.dumps({k:v for k,v in review.items() if k not in ('six_objectives','original_structure')}))

if __name__ == '__main__':
    main()
