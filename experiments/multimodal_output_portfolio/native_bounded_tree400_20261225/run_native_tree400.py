"""Execute exactly the frozen 16 new requests once; retain process prefixes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
from tree400_io import checked_package, identity, manifest, write_json


def append(path, record):
    with path.open('a') as stream:
        stream.write(json.dumps(record, sort_keys=True)+'\n')
        stream.flush()
        os.fsync(stream.fileno())


def run(args):
    payload = checked_package(args.package, args.payload_sha256)
    binary = args.binary.read_bytes()
    if identity(binary)['sha256'] != args.binary_sha256:
        raise ValueError('New scoped-qualified Tree400 binary differs')
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {'schema': 'hepta.tree400.native-execution.v1', 'status': 'running',
              'payload_sha256': args.payload_sha256, 'binary': identity(binary),
              'source_manifest_sha256': payload['source_manifest_sha256'],
              'source_commit': payload['source_commit'], 'new_native_cases': 16, 'cases': [],
              'builds_in_this_runner': 0, 'old_tests_or_matrices_repeated': 0}
    journal = args.output/'journal.jsonl'
    try:
        for case in payload['cases']:
            remaining = 180-(time.perf_counter()-started)
            if remaining <= 0:
                raise TimeoutError('New matrix exceeded its fixed 180 second wall cap')
            model = args.package/'models'/case['panel']
            argv = [str(args.binary), str(model/'model.hcsno'), str(model/'control.hcsnc'),
                    str(args.package/case['tree_path'])]
            request = (args.package/case['request_path']).read_bytes()
            destination = args.output/case['panel']/case['name']
            destination.mkdir(parents=True)
            append(journal, {'phase': 'before_process', 'panel': case['panel'], 'name': case['name'],
                             'request': identity(request), 'tree': case['tree'], 'argv': argv})
            began = time.perf_counter()
            try:
                process = subprocess.run(argv, input=request, capture_output=True, timeout=min(30, remaining), check=False)
                record = {'exit_code': process.returncode, 'timeout': False}
                stdout, stderr = process.stdout, process.stderr
            except subprocess.TimeoutExpired as error:
                record = {'exit_code': None, 'timeout': True}
                stdout, stderr = error.stdout or b'', error.stderr or b''
            except OSError as error:
                record = {'exit_code': None, 'timeout': False, 'launch_error': repr(error)}
                stdout, stderr = b'', traceback.format_exc().encode()
            (destination/'stdout.json').write_bytes(stdout)
            (destination/'stderr.txt').write_bytes(stderr)
            record.update(panel=case['panel'], name=case['name'], request_sha256=identity(request)['sha256'],
                          tree_sha256=case['tree']['sha256'], wall_seconds=time.perf_counter()-began,
                          stdout=identity(stdout), stderr=identity(stderr))
            write_json(destination/'EXECUTION.json', record)
            result['cases'].append(record)
            append(journal, {'phase': 'after_process', **record})
        result['status'] = 'passed' if all(c['exit_code'] == 0 for c in result['cases']) else 'failed'
    except Exception as error:
        result.update(status='failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        result.update(completed_cases=len(result['cases']), wall_seconds=time.perf_counter()-started)
        write_json(args.output/'RUN.json', result)
        write_json(args.output/'FILE_MANIFEST.json', manifest(args.output))
    print(json.dumps({key: value for key, value in result.items() if key != 'cases'}))
    if result['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--payload-sha256', required=True)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--binary-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args())
