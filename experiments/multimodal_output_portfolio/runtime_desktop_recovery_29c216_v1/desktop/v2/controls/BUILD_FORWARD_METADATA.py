"""Build two metadata-only CONTROL requests; never launch or admit a model job.

The root operator supplies the complete actual preparation binding.  The frozen
desktop entry, not this local serializer, verifies that preparation's full normal,
archive, environment, and current asset identities before a model is imported.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import traceback

PACKAGE = Path(__file__).resolve().parents[1]
REMOTE = PurePosixPath('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v2')
SCIENCE_SHA = '1fbd42eaedb4e8a6ecb3a612c021a7eecc403b63976d84b421369cec566c48b1'
SHA = re.compile('[0-9a-f]{64}')
PACKET_PIN = {'bytes': 5771, 'sha256': '049f9b713dce6875648ab121e23d0a324de54dde28dc3843304a9f44445dc44a'}
TEMPLATE_PINS = {
    '02': {'bytes': 2607, 'sha256': '2acf71ad8835157e847503259d46da965bfbe261c36d825308d99647f496cbf0'},
    '03': {'bytes': 2607, 'sha256': '0f4113e254910dd1dbc1fc323a8de9234bd84485e2693011737d90cf898c0490'},
}
PACKET_IDENTITIES = {
    '02': 'd5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90',
    '03': '3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406',
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def parse(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'Duplicate JSON key')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, cap=2 << 20):
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and not path.is_symlink(),
         'Canonical original local metadata file')
    with path.open('rb') as handle:
        first = os.fstat(handle.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and 0 <= first.st_size <= cap, 'Bounded regular metadata')
        raw = handle.read(cap + 1)
        last = os.fstat(handle.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(token(first) == token(last) and len(raw) == first.st_size,
         'Full unchanged original metadata bytes')
    return raw


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw):
    need(type(raw) is bytes and len(raw) <= 2 << 20, 'Finite metadata output')
    with path.open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    sync_dir(path.parent)
    need(read(path) == raw, 'Complete metadata write readback')
    return {'path': str(path), **pin(raw)}


def descriptor(value, maximum, exact_path=None):
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'},
         'Complete actual original descriptor, with no null placeholders')
    path = value['path']
    need(type(path) is str and type(value['bytes']) is int
         and 0 < value['bytes'] <= maximum and type(value['sha256']) is str
         and SHA.fullmatch(value['sha256']) is not None, 'Typed full-size/full-SHA descriptor')
    p = PurePosixPath(path)
    need(p.is_absolute() and str(p) == path and '..' not in p.parts and '\\' not in path,
         'Exact canonical remote metadata path')
    if exact_path is not None:
        need(path == str(exact_path), 'Frozen actual preparation output location')


def preparation_binding(raw, preparation_job):
    value = parse(raw)
    need(type(value) is dict and set(value) ==
         {'job_id', 'normal', 'report', 'inventory', 'receipt', 'archive'}
         and type(preparation_job) is str and re.fullmatch('[A-Za-z0-9-]{1,128}', preparation_job)
         and value['job_id'] == preparation_job,
         'Only the explicitly identified root-started actual V2 preparation; no inferred success')
    need(type(value['normal']) is dict and set(value['normal']) ==
         {'request', 'start', 'status', 'logs'}, 'Four actual original normal files')
    for item in value['normal'].values():
        descriptor(item, 20 << 20)
    base = REMOTE / 'preparation_once_v1'
    descriptor(value['report'], 2 << 20, base / 'REPORT.json')
    descriptor(value['inventory'], 8 << 20, base / 'SHARED_INVENTORY.json')
    descriptor(value['receipt'], 1 << 20, REMOTE / 'preparation_once_v1.RECEIPT.json')
    descriptor(value['archive'], 32 << 20, REMOTE / 'preparation_once_v1.original.zip')
    return value


def control_request(unit, input_sha):
    return {
        'host': 'desktop', 'executable': '/usr/bin/python3',
        'args': ['-I', '-B', '-S', '-u', str(REMOTE / 'source/CONTROL.py'),
                 '--action', 'unit', '--source-sha256', SCIENCE_SHA,
                 '--input', str(REMOTE / ('FORWARD_' + unit + '_INTENT.json')),
                 '--input-sha256', input_sha,
                 '--output', str(REMOTE / ('control_forward_' + unit + '_once_v1'))],
        'cwd': str(REMOTE),
        'idempotency_key': 'ndu-desktop-projection-29c21622-v2-control-forward-' + unit + '-first',
        'timeout_seconds': 120, 'memory_max_bytes': 1 << 30,
        'cpu_quota_percent': 100, 'nice': 15,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preparation-binding', required=True)
    parser.add_argument('--preparation-job-id', required=True)
    parser.add_argument('--preparation-binding-sha256', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    output = Path(args.output)
    need(output.is_absolute() and output.parent.resolve() == output.parent
         and not output.exists() and not output.is_symlink()
         and output != PACKAGE and PACKAGE / 'science' not in output.parents,
         'Independent create-only local metadata output; frozen science cannot be an output')
    output.mkdir()
    sync_dir(output.parent)
    try:
        write(output / 'REQUEST.original.json', canonical(vars(args)))
        prep_raw = read(Path(args.preparation_binding))
        write(output / 'PREPARATION_BINDING.original.json', prep_raw)
        need(type(args.preparation_binding_sha256) is str
             and SHA.fullmatch(args.preparation_binding_sha256) is not None
             and pin(prep_raw)['sha256'] == args.preparation_binding_sha256,
             'Root-supplied complete preparation binding SHA')
        prep = preparation_binding(prep_raw, args.preparation_job_id)
        manifest = read(PACKAGE / 'science/SOURCE_MANIFEST.json')
        need(pin(manifest)['sha256'] == SCIENCE_SHA, 'Unchanged complete desktop science manifest')
        write(output / 'SOURCE_MANIFEST.original.json', manifest)
        for name, expected in parse(manifest)['files'].items():
            need(pin(read(PACKAGE / 'science' / name, 4 << 20)) == expected,
                 'Every frozen source member: ' + name)
        packet_raw = read(PACKAGE / 'provenance/PACKET_BINDING.original.json')
        need(pin(packet_raw) == PACKET_PIN, 'Exact retained historical packet-binding original')
        packet = parse(packet_raw)
        need(packet['schema'] == 'ndu.original-gc-packet-input-binding.v1'
             and packet['new_packet_admissions'] == 0 and packet['new_model_calls'] == 0
             and packet['future_caller_must_validate_original_packet_and_new_ticket'] is True,
             'Historical admitted packet labels, not a new packet-admission claim')
        rows = {format(row['ordinal'], '02d'): row for row in packet['rows']}
        need(set(rows) == {'02', '03'} and len(packet['rows']) == 2,
             'Exactly the two exposed development identities')
        write(output / 'PACKET_BINDING.original.json', packet_raw)
        uploads = []
        controls = []
        expected = []
        for unit in ('02', '03'):
            original = read(PACKAGE / 'metadata' / ('FORWARD_' + unit + '_INTENT.template.json'))
            need(pin(original) == TEMPLATE_PINS[unit], 'Exact source-only F intent template')
            value = parse(original)
            need(value['schema'] == 'ndu.desktop-projection.unit-intent.v1'
                 and value['stage'] == 'forward' and value['unit_id'] == unit
                 and value['column'] is None and value['forward_actual'] is None,
                 'Exact frozen F template with one namespace per row')
            row = rows[unit]
            need(row['packet_identity'] == PACKET_IDENTITIES[unit]
                 and len(row['observed_files']) == 4, 'Exact original GC admitted packet identity')
            observed = [{'mode': item['mode'], 'file':
                         {'path': item['original_path'], 'bytes': item['bytes'], 'sha256': item['sha256']}}
                        for item in row['observed_files']]
            need(canonical(observed) == canonical(value['input']['observed']),
                 'Each of the four actual original observed pins equals the desktop template')
            value['execution_authorized'] = True
            value['preparation'] = prep
            value['input']['packet_identity'] = row['packet_identity']
            intent_raw = canonical(value)
            name = 'FORWARD_' + unit + '_INTENT.json'
            local = write(output / name, intent_raw)
            uploads.append({'local': local, 'remote': str(REMOTE / name),
                            'mutation': 'create-only; if already present, require complete identical bytes'})
            request = write(output / ('FORWARD_' + unit + '_CONTROL.NORMAL_REQUEST.json'),
                            canonical(control_request(unit, pin(intent_raw)['sha256'])))
            controls.append(request)
            base = REMOTE / ('unit_' + unit)
            expected.append({'unit_id': unit,
                             'binding_path': str(base / 'forward.BINDING.json'),
                             'normal_request_path': str(base / 'forward.NORMAL_REQUEST.json'),
                             'science_key': 'ndu-desktop-projection-29c21622-v2-' + unit + '-forward-first'})
        write(output / 'UPLOAD_MANIFEST.json', canonical(uploads))
        write(output / 'EXPECTED_CONTROL_OUTPUTS.json', canonical(expected))
        report = {'schema': 'ndu.desktop-projection.forward-metadata-prepared.v1',
                  'metadata_prepared': True, 'source_manifest_sha256': SCIENCE_SHA,
                  'builder': pin(read(Path(__file__).resolve())),
                  'preparation_binding': pin(prep_raw), 'preparation_job': args.preparation_job_id,
                  'packet_binding': pin(packet_raw), 'control_normal_requests': controls,
                  'service_calls': 0, 'model_calls': 0, 'new_packet_admissions': 0,
                  'actual_preparation_admitted_by_this_serializer': False,
                  'complete_preparation_and_current_environment_gate': 'frozen DESKTOP_ENTRY before model import',
                  'packet_scope': 'original admitted labels; future NDU caller must re-admit same raw and class'}
        write(output / 'BUILD_REPORT.json', canonical(report))
        files = {p.name: pin(read(p)) for p in sorted(output.iterdir())}
        write(output / 'OUTPUT_MANIFEST.json', canonical({'files': files}))
        print(json.dumps({'metadata_prepared': True, 'output': str(output),
                          'control_requests': controls, 'model_calls': 0}, sort_keys=True))
        return 0
    except BaseException as exc:
        failure = {'metadata_prepared': False, 'error_type': type(exc).__name__,
                   'message': str(exc), 'traceback': traceback.format_exc(),
                   'service_calls': 0, 'model_calls': 0}
        write(output / 'FAILURE.json', canonical(failure))
        print(json.dumps(failure, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
