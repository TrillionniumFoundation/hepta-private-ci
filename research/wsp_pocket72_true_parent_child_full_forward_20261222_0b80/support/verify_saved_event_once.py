"""Independent byte/axis/argmax check of one completed, saved event. No model imports."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def need(value, message):
    if not value:
        raise ValueError(message)


def unwrap(raw):
    value = json.loads(raw)
    return json.loads(next(x['text'] for x in value['content'] if x['type'] == 'text'))


def check(pin):
    path = Path(pin['path'])
    need(path.stat().st_size == pin['bytes'] <= 32 << 20, 'bounded saved file')
    raw = path.read_bytes()
    need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'saved file identity')
    return raw


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 << 10,) * 2)
    signal.alarm(8)
    root = Path(__file__).resolve().parent
    inputs = json.loads((root / 'delivery' / 'BYTE_VERIFICATION_INPUT.json').read_bytes())
    out = root / 'delivery' / 'byte_verification_once'
    out.mkdir(exist_ok=False)
    result = None
    failure = None
    try:
        data = {k: check(v) for k, v in inputs['files'].items()}
        status = unwrap(data['H_status'])
        log = unwrap(data['H_log'])
        need(status['job_id'] == log['job_id'] == inputs['job_id'], 'original job')
        need(status['exit_code'] == 0 and status['state'] == 'succeeded'
             and status['output_complete'] and status['output_durable']
             and status['terminal_publication_confirmed']
             and not status['timed_out'] and not status['cancelled'], 'durable success')
        for key in ('stdout', 'stderr'):
            stream = log[key]
            need(stream['offset'] == 0 and stream['eof']
                 and stream['next_offset'] == stream['size']
                 == status['log_bytes'][key]['stored'] == status['log_bytes'][key]['seen']
                 and status['log_synced'][key] and not status['log_truncated'][key]
                 and status['log_errors'][key] is None
                 and bytes.fromhex(stream['bytes_hex']).decode() == stream['text'], 'complete logs')
        event = json.loads(data['event_result'])
        need(event['passed'] and event['failure'] is None, 'event result')
        need(event['ledger']['label_read_returned'] == event['ledger']['label_postcheck_returned'] == 1,
             'first label open and separate final integrity read')
        labels = json.loads(data['labels'])
        need([x['index'] for x in labels['rows']] == list(range(72)), 'label axis')
        bundle_path = Path(inputs['files']['science_bundle']['path'])
        with zipfile.ZipFile(bundle_path) as archive:
            members = archive.infolist()
            names = {x.filename for x in members}
            need(len(names) == len(members) <= 2048 and not archive.comment
                 and sum(x.file_size for x in members) <= 32 << 20, 'bundle bounds')
            need(all(Path(x.filename).name == x.filename and not x.is_dir()
                     and not x.flag_bits & 1 and x.compress_type == zipfile.ZIP_STORED
                     and x.file_size <= 4 << 20 for x in members), 'bundle member contract')
            raw = {x.filename: archive.read(x) for x in members}
        manifest = json.loads(raw['OUTPUT_MANIFEST.json'])
        pins = {x['name']: x for x in manifest['files']}
        need(len(pins) == len(manifest['files']) and set(pins) | {'OUTPUT_MANIFEST.json'} == names,
             'exact complete manifest namespace')
        need(all(len(raw[name]) == pin['bytes'] and sha(raw[name]) == pin['sha256']
                 for name, pin in pins.items()), 'all saved member bytes')
        science = json.loads(raw['RESULT.json'])
        quality = json.loads(raw['PAIRED_SAVED_QUALITY.json'])
        need(sha(raw['RESULT.json']) == event['science_report_sha256']
             and science['science_completed'] and science['failure'] is None
             and science['numeric_qualification_passed'], 'science identity and completion')
        for arm in ('parent', 'child'):
            counters = science['ledger']['arms'][arm]
            for name in ('full_model_started', 'full_model_returned', 'observers_completed',
                         'derived_raw_softmax_started', 'derived_raw_softmax_returned'):
                need(counters[name] == 72, 'complete 72 calls per arm')
            need(raw[arm + '_NUMERIC_BEFORE.json'] == raw[arm + '_NUMERIC_AFTER.json'],
                 'same per-arm numeric profile bytes')
        raw_manifest = json.loads(raw['RAW_OUTPUT_MANIFEST.json'])
        need(len(raw_manifest['files']) == 1296
             and sum(x['bytes'] for x in raw_manifest['files']) == 13430016, 'raw axis and extent')
        for pin in raw_manifest['files']:
            need(pins[pin['name']]['bytes'] == pin['bytes']
                 and pins[pin['name']]['sha256'] == pin['sha256'], 'raw manifest joins output')
        totals = {a: {'PRICE_train32_correct': 0, 'PRICE_train32_total': 32,
                      'ACT_guard40_correct': 0, 'ACT_guard40_total': 40} for a in ('parent', 'child')}
        changed = {'PRICE': 0, 'ACT': 0}
        upstream_equal = 0
        for i, label in enumerate(labels['rows']):
            predicted = {}
            for arm in ('parent', 'child'):
                predicted[arm] = {}
                for head, channel, n in (('PRICE', 'price_logits', 7), ('ACT', 'action_logits', 2)):
                    values = struct.unpack('<' + 'f' * n, raw[f'{arm}_{i:03d}_{channel}.f32le.bin'])
                    need(all(math.isfinite(x) for x in values), 'finite saved logits')
                    predicted[arm][head] = max(range(n), key=lambda j: values[j])
                if i < 32:
                    totals[arm]['PRICE_train32_correct'] += int(predicted[arm]['PRICE'] == label['target_class'])
                else:
                    totals[arm]['ACT_guard40_correct'] += int(predicted[arm]['ACT'] == int(not label['parent_correct']))
            for head in changed:
                changed[head] += int(predicted['parent'][head] != predicted['child'][head])
            for channel in ('scorer1_input', 'encoder_cls_and_markers', 'pre_layernorm_markers'):
                upstream_equal += int(raw[f'parent_{i:03d}_{channel}.f32le.bin']
                                      == raw[f'child_{i:03d}_{channel}.f32le.bin'])
        need(totals == quality['summary']
             and changed['PRICE'] == quality['PRICE_top1_changes_all72']
             and changed['ACT'] == quality['ACT_top1_changes_all72']
             and upstream_equal == 216 and quality['common_upstream_all_byte_identical'], 'independent saved checks')
        result = {'all_manifest_members_verified': len(pins), 'zip_members_crc_verified': len(members),
                  'raw_files': 1296, 'raw_bytes': 13430016, 'upstream_byte_equal': upstream_equal,
                  'summary': totals, 'argmax_changes_all72': changed,
                  'new_model_calls': 0, 'new_training_or_optimization': 0,
                  'all_metrics_are_exposed_selected_development': True}
    except BaseException as exc:
        failure = {'class': type(exc).__name__, 'message': str(exc)}
    payload = {'passed': failure is None, 'failure': failure, 'result': result,
               'inputs': inputs, 'CPU_before_write': time.process_time(),
               'wall_before_write': time.monotonic() - started}
    body = jb(payload)
    with (out / 'RESULT.json').open('xb') as handle:
        handle.write(body); handle.flush(); os.fsync(handle.fileno())
    for directory in (out, out.parent):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    print(json.dumps({'passed': failure is None, 'failure': failure, 'result_sha256': sha(body),
                      'CPU_after_fsync': time.process_time(), 'wall_after_fsync': time.monotonic() - started}), flush=True)
    need(failure is None and time.process_time() < 5 and time.monotonic() - started < 8, 'terminal acceptance')


if __name__ == '__main__':
    main()
