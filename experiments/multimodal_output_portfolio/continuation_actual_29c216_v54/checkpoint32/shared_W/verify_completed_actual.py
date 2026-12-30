"""Root joins completed producer/reader originals and delivered W; no project import."""
from pathlib import Path
from fractions import Fraction
import gzip
import hashlib
import json
import math
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(path):
    return json.loads(Path(path).read_bytes())


def unwrap(value):
    if 'content' in value:
        texts = [item['text'] for item in value['content'] if item['type'] == 'text']
        assert len(texts) == 1 and value.get('isError') is not True
        return json.loads(texts[0])
    return value


def f64(word):
    value = struct.unpack('<d', bytes.fromhex(word))[0]
    assert math.isfinite(value)
    return Fraction.from_float(value)


def main():
    checks = []

    def check(name, passed, detail=None):
        checks.append({'name': name, 'passed': bool(passed), 'detail': detail})
        if not passed:
            raise ValueError(name)

    saved = ROOT / 'saved_full_readback'
    extracted = saved / 'whole_originals'
    report = parse(ROOT / 'saved_final_small/ARCHIVE_REPORT.json')
    receipt = parse(ROOT / 'saved_final_small/RECEIPT.json')
    result = parse(extracted / 'RESULT.json')
    body = (saved / 'ORIGINALS.original.zip').read_bytes()
    check('complete 162-member reader archive', pin(body) == {k: report[k] for k in ('bytes', 'sha256')}
          == {k: receipt['archive'][k] for k in ('bytes', 'sha256')}
          == {'bytes': 21142868, 'sha256': '600fc37d1ec7f5d2864993c6fd2dea9f63f11d2e606b9dbf817d30f4c84fa6f1'})
    check('complete lossless gzip', gzip.decompress((saved / 'ORIGINALS.zip.gz').read_bytes()) == body)
    check('successful reader receipt', receipt['passed'] is True and receipt['error'] is None
          and receipt['preservation_errors'] == [] and receipt['new_scientific_calls'] == 0)
    with zipfile.ZipFile(saved / 'ORIGINALS.original.zip') as archive:
        check('reader exact member namespace', len(archive.infolist()) == report['member_count'] == 162
              and set(archive.namelist()) == set(report['members']))
        for name, wanted in sorted(report['members'].items()):
            raw = archive.read(name)
            check('reader member SHA/CRC/EOF and local original: ' + name,
                  pin(raw) == wanted and (extracted / name).read_bytes() == raw, wanted)
    check('reader source before-after identical',
          (extracted / 'SOURCE_BEFORE.json').read_bytes() == (extracted / 'SOURCE_AFTER.json').read_bytes())
    check('reader complete result and no scientific calls', result['passed'] is True
          and result['every_original_member_SHA_CRC_EOF_checked'] is True
          and result['new_scientific_calls'] == 0
          and result['no_reexecution_of_exp_log_cubic_codec_native_model_or_targets'] is True
          and result['external_adoption'] is False)
    producer_dir = ROOT / 'selected_metadata_readback/producer'
    producer_result = parse(producer_dir / 'run/RESULT.json')
    producer_receipt = parse(producer_dir / 'RECEIPT.json')
    producer_report = parse(producer_dir / 'ARCHIVE_REPORT.json')
    producer_process = parse(producer_dir / 'run/PROCESS.json')
    check('producer whole report and receipt original joins',
          (producer_dir / 'ARCHIVE_REPORT.json').read_bytes()
          == (extracted / 'producer/ARCHIVE_REPORT.original.json').read_bytes()
          and (producer_dir / 'RECEIPT.json').read_bytes()
          == (extracted / 'producer/RECEIPT.original.json').read_bytes())
    check('producer actual succeeded', producer_receipt['passed'] is True
          and producer_receipt['error'] is None and producer_receipt['preservation_errors'] == []
          and producer_process['passed_before_archive'] is True and producer_process['error'] is None
          and producer_process['preservation_errors'] == [] and producer_result['completed'] is True)
    check('all producer archive members independently consumed',
          producer_report['member_count'] == result['all_archive_members'] == 39286
          and sum(x['bytes'] for x in producer_report['members'].values()) == result['all_expanded_bytes'] == 266921974
          and {k: producer_report[k] for k in ('bytes', 'sha256')}
          == {'bytes': 275392850, 'sha256': '28ec199c95099c89a0baa35802a670cda0ab40ce5b042ebd0d7b4825f22fb17b'})
    for name in ('run/RESULT.json', 'run/PROCESS.json'):
        check('producer saved report row: ' + name, pin((producer_dir / name).read_bytes())
              == producer_report['members'][name.removeprefix('run/')])
    source_sha = 'b40d5d93e3138d610e4d5f268eb343ee888605ef69b2f309a8c79d22059eaf0e'
    check('exact unchanged qualified source', producer_result['source_manifest_sha256']
          == result['reader_source_manifest_sha256'] == source_sha)
    selected = result['selected_owner']
    owner = (saved / 'SELECTED_W.f32le').read_bytes()
    check('delivered complete selected W and all three joins', pin(owner) == {k: selected[k] for k in ('bytes', 'sha256')}
          == {k: producer_result['final_selected_owner'][k] for k in ('bytes', 'sha256')}
          == producer_report['members']['owners/01.TAU512_W.f32le']
          == {'bytes': 1572864, 'sha256': '65d06ff8ceb1f277a81a6e179eebe3832f40302a6375e4829268bb1881c0c94a'})
    check('all 393216 owner words finite', len(owner) == 768 * 512 * 4
          and all(math.isfinite(x[0]) for x in struct.iter_unpack('<f', owner)))
    old_words = producer_result['current_value_words']
    selected_words = producer_result['final_value_words']
    check('five selected exact F64 words', selected_words == result['selected_value_words'])
    differences = []
    for row in result['selection']['closed_endpoint_reports']:
        actual = [f64(new) - f64(old) for old, new in zip(old_words, row['value_words'])]
        recorded = [Fraction(int(x['numerator']), int(x['denominator'])) for x in row['exact_word_differences']]
        check('five exact endpoint word differences: ' + str(row['choice']), actual == recorded)
        check('diagnostic H signs: ' + str(row['choice']), [x >= 0 for x in actual[1:]]
              == row['four_H_non_decrease_diagnostic_only'])
        differences.append(actual)
    gain = f64(selected_words[0]) - f64(old_words[0])
    check('registered finite-set strict J selection', gain == Fraction(15153997543, 9007199254740992)
          == differences[0][0] > differences[1][0] > 0
          and result['selection']['selected_choice'] == 0
          and result['selection']['accepted_updates'] == producer_result['accepted_updates'] == 1
          and producer_result['proposal_count'] == producer_result['evaluated_candidates'] == 2)
    check('scientific scope retained', producer_result['new_foundation_calls'] == 0
          and producer_result['fixed_head_parameter_updates'] == 0
          and producer_result['true_hard_codec_derivative_claimed'] is False
          and producer_result['global_optimum_or_foundation_training_claimed'] is False
          and producer_result['final_external_adoption'] is False)
    counts = result['counts']['actual']
    check('actual whole-graph and shared-W count joins',
          counts['projection_linear'] == counts['projection_pool'] == 24
          and counts['projection_shared_J_vjp'] == 1 and counts['actual_physical_ticks'] == 768
          and counts['hard_bundles'] == 54 and counts['native_command_VJP'] == 8
          and counts['fixed_FD_comparisons'] == 0 and counts['endpoint_target_releases'] == 3)
    check('all target disclosures retained', result['targets']['actual_releases'] == 3
          and result['targets']['old_export_body_reads'] == 3
          and result['targets']['new_blindness_claim'] is False)
    actual_jobs = []
    for name, job_id, start_file, status_file, logs_file in (
        ('producer', '1a2c4118b31-49c7-1af90', 'SCIENCE_LAUNCH_ORIGINALS.json', 'SCIENCE_TERMINAL_ORIGINALS.json', None),
        ('reader', '1a2c43e363b-49c7-1b41a', 'SAVED_LAUNCH_ORIGINALS.json', 'SAVED_STATUS.original.json', 'SAVED_TERMINAL_READ.original.json')):
        started = parse(ROOT / start_file)
        start = unwrap(started['start'])
        status_doc = parse(ROOT / status_file)
        status = unwrap(status_doc['status'] if name == 'producer' else status_doc)
        logs = unwrap(status_doc['read'] if name == 'producer' else parse(ROOT / logs_file))
        check('whole actual normal succeeded: ' + name,
              start['job']['id'] == status['job_id'] == logs['job_id'] == job_id
              and status['state'] == 'succeeded' and status['exit_code'] == 0
              and status['output_complete'] is True and status['output_durable'] is True
              and not any(status['log_truncated'].values()) and all(status['log_synced'].values()))
        for stream in ('stdout', 'stderr'):
            x = logs[stream]
            raw = bytes.fromhex(x['bytes_hex'])
            check('complete actual ' + name + ' ' + stream,
                  x['offset'] == 0 and x['next_offset'] == x['size'] == len(raw)
                  == status['log_bytes'][stream]['stored'] and x['eof'] is True
                  and raw.decode() == x['text'])
        actual_receipt = json.loads(logs['stdout']['text'])
        check('actual stdout equals full saved receipt: ' + name,
              actual_receipt == (producer_receipt if name == 'producer' else receipt))
        actual_jobs.append({'role': name, 'job_id': job_id,
                            'request_fingerprint_exact_u64': start['job']['request_fingerprint'],
                            'host': start['job']['host'], 'exit_code': 0})
    peer_dir = BASE / 'ndu_theory/ordinary_shared_W_v1r2_selected_actual_peer_v1'
    peer = parse(peer_dir / 'SOURCE_MANIFEST.json')
    for name, wanted in peer['files'].items():
        check('complete selected-metadata independent peer: ' + name,
              pin((peer_dir / name).read_bytes()) == {k: wanted[k] for k in ('bytes', 'sha256')})
    admission = {'schema': 'ndu.shared-W.v1r2.completed-actual.root-admission.v1', 'passed': True,
                 'actual_jobs': actual_jobs, 'source_manifest_sha256': source_sha,
                 'selected_W': pin(owner), 'selected_choice': 0, 'step': {'numerator': 1, 'denominator': 512},
                 'exact_selected_paid_J_gain': {'numerator': str(gain.numerator), 'denominator': str(gain.denominator)},
                 'selected_value_words': selected_words, 'accepted_updates': 1,
                 'producer_archive': {k: producer_report[k] for k in ('bytes', 'sha256', 'member_count')},
                 'producer_archive_body_read_by_independent_reader': True,
                 'root_retrieved_entire_producer_archive': False,
                 'root_whole_reader_archive': pin(body), 'root_whole_selected_W_delivered': True,
                 'complete_normal_and_original_member_joins': True,
                 'selected_metadata_peer_manifest': pin((peer_dir / 'SOURCE_MANIFEST.json').read_bytes()),
                 'checks': checks, 'check_count': len(checks), 'new_scientific_calls_by_root_review': 0,
                 'finite_set_word_improvement_only': True, 'conditional_gradient': True,
                 'all_four_H_non_decrease': False, 'new_heldout_or_online_inference_claim': False,
                 'foundation_tower_training': False, 'external_adoption': False,
                 'old_failures_reclassified': False, 'all_original_goal_blockers_closed': False}
    output = ROOT / 'ROOT_COMPLETED_ACTUAL_ADMISSION.json'
    with output.open('xb') as f:
        f.write((json.dumps(admission, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'passed': True, 'checks': len(checks), 'admission': pin(output.read_bytes()),
                      'paid_J_gain': float(gain), 'selected_W': pin(owner)}))


if __name__ == '__main__':
    main()
