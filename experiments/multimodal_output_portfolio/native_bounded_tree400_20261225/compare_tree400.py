"""First comparison of the new bounded-tree owner; never rerun an old matrix."""
import argparse
import json
import os
from pathlib import Path
import time
import traceback
from tree400_compare_case import compare_case
from tree400_io import (check_manifest, checked_package, identity, manifest,
                       model_bytes, source_identity, write_json)
import tree400_reference as reference


def append(path, record):
    with path.open('a') as stream:
        stream.write(json.dumps(record, sort_keys=True)+'\n')
        stream.flush()
        os.fsync(stream.fileno())


def run(args, receipt):
    source = source_identity()
    payload = checked_package(args.package, args.payload_sha256)
    if payload['source_manifest_sha256'] != source:
        raise ValueError('Native payload belongs to another source closure')
    check_manifest(args.native)
    native_run = json.loads((args.native/'RUN.json').read_bytes())
    if (native_run['status'] != 'passed' or native_run['completed_cases'] != 16
            or native_run['payload_sha256'] != args.payload_sha256
            or native_run['source_manifest_sha256'] != source
            or native_run['source_commit'] != payload['source_commit']
            or native_run['binary']['sha256'] != args.binary_sha256):
        raise ValueError('Complete first native matrix or qualified binary is missing')
    order = [(case['panel'], case['name']) for case in payload['cases']]
    if [(case['panel'], case['name']) for case in native_run['cases']] != order:
        raise ValueError('Native case order changed')
    for case, record in zip(payload['cases'], native_run['cases']):
        directory = args.native/case['panel']/case['name']
        if (record['exit_code'] != 0 or record['timeout']
                or record['request_sha256'] != case['request']['sha256']
                or record['tree_sha256'] != case['tree']['sha256']
                or json.loads((directory/'EXECUTION.json').read_bytes()) != record
                or identity((directory/'stdout.json').read_bytes()) != record['stdout']
                or identity((directory/'stderr.txt').read_bytes()) != record['stderr']):
            raise ValueError('Native per-case process receipt differs')
    support, Checks, modules, environment = reference.admit(args.study.resolve())
    receipt.update(source_manifest_sha256=source, source_commit=payload['source_commit'], environment=environment,
                   scientific_source_identity=modules[0].source_identity(), binary_sha256=args.binary_sha256,
                   payload_sha256=args.payload_sha256, fixed_scaled_tolerance=1e-10)
    loaded = {}
    for panel in ('cold', 'warm'):
        artifacts, binding = model_bytes(args.package/'models', panel)
        parameters, mean, encoder = reference.decode(artifacts, binding, support)
        loaded[panel] = (parameters, mean, binding, encoder, identity(artifacts['control.hcsnc'])['sha256'])
    journal = args.output/'journal.jsonl'
    for case in payload['cases']:
        append(journal, {'phase': 'before_reference', 'panel': case['panel'], 'name': case['name'],
                         'request': case['request'], 'tree': case['tree']})
        destination = args.output/case['panel']/case['name']
        record = compare_case(case, args.package, args.native, destination, loaded[case['panel']],
                              modules, support, Checks)
        record.update(panel=case['panel'], observation=0, tree_index=case['tree_index'])
        write_json(destination/'COMPARISON.json', record)
        receipt['cases'].append(record)
        receipt['completed_cases'] = len(receipt['cases'])
        append(journal, {'phase': 'after_reference', 'panel': case['panel'], 'name': case['name'],
                         'comparison': identity((destination/'COMPARISON.json').read_bytes())})
    reference.unchanged(args.study.resolve())
    if source_identity() != source:
        raise ValueError('Tree400 source changed during comparison')
    receipt.update(status='passed' if all(c['passed'] for c in receipt['cases']) else 'failed',
        maximum_scaled_error=max(e['max_scaled'] for c in receipt['cases'] for e in c['errors'].values()),
        compared_continuous_coordinates=sum(e['coordinates'] for c in receipt['cases'] for e in c['errors'].values()),
        native_pngs=16, reference_pngs=16, reference_forward_calls=16,
        optimizer_updates=0, dataset_rows_read=0, actual_hia_calls=0,
        reference_tick_calls=sum(c['reference_spy']['tick_calls'] for c in receipt['cases']),
        actual_predicates=sum(c['actual_predicates'] for c in receipt['cases']),
        old_350_or_56_or_1024_repeated=False, universal_bitwise_equivalence_claimed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--payload-sha256', required=True)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--binary-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {'schema': 'hepta.tree400.numpy-qualification.v1', 'status': 'running', 'cases': [], 'completed_cases': 0}
    try:
        run(args, result)
    except Exception as error:
        result.update(status='failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        result['wall_seconds'] = time.perf_counter()-started
        write_json(args.output/'qualification.json', result)
        write_json(args.output/'FILE_MANIFEST.json', manifest(args.output))
    print(json.dumps({key: value for key, value in result.items() if key not in ('cases', 'scientific_source_identity')}))
    if result['status'] != 'passed':
        raise SystemExit(1)
