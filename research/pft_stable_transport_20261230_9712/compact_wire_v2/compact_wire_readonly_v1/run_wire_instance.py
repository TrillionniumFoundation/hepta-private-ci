"""One bounded read-only wire instance; actual execution requires a qualified freeze."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
import wire_bindings as bindings
import wire_operations as operations
from wire_bindings import require, digest, scan, strict_json, canonical_json, PRIVATE_ROLES, FILE_CAP

METADATA_ROLES = ('prior_public', 'prior_seal', 'prior_operator', 'prior_freeze',
                  'context', 'prior_input_profile', 'codec_freeze')


def initial_result():
    return {'schema': 'hepta.compact-wire.readonly-result.v1', 'status': 'running',
            'file_reads_attempted': 0, 'file_reads_completed': 0,
            'instrumented_binding_read_bytes': 0, 'bootstrap_reads': [],
            'metadata_parse_attempts': 0, 'metadata_parse_completions': 0,
            'private_JSON_parse_attempts': 0, 'private_JSON_parse_completions': 0,
            'experiment_attempts': 0, 'experiment_completions': 0,
            'api_counts': {}, 'api_calls': [], 'comparisons': [], 'artifacts': [],
            'phases': [], 'serialization_cost': [], 'transition_events': {},
            'NPZ_reads': 0, 'model_forwards': 0, 'optimizer_calls': 0,
            'candidate_constructions': 0, 'new_envelope_batch_preparations': 0,
            'physical_network_experiments': 0, 'physical_io_bytes': None,
            'read_accounting_scope': 'instrumented explicit byte reads only; Python imports and OS cache traffic excluded'}


def parse_role(data, role, result, private=False):
    name = 'private_JSON' if private else 'metadata'
    result[name + '_parse_attempts'] += 1
    value = operations.measure(result, 'phases', 'parse:' + role, lambda: strict_json(data))
    result[name + '_parse_completions'] += 1
    return value


def combine_records(profile, extra):
    records = dict(profile['records'])
    for key, row in extra.items():
        require(key not in records or records[key] == row, 'record key collision')
        records[key] = row
    bindings.verify_records(records)
    require(all(key in records for key in METADATA_ROLES + PRIVATE_ROLES), 'required records missing')
    private_paths = {records[key]['path'] for key in PRIVATE_ROLES}
    public_paths = {row['path'] for key, row in records.items() if key not in PRIVATE_ROLES}
    require(len(private_paths) == 4 and not private_paths.intersection(public_paths),
            'private document aliases may not bypass metadata-first validation')
    return records


def execute_profile(profile, extra, directory, result):
    records = combine_records(profile, extra)
    nonprivate = {k: v for k, v in records.items() if k not in PRIVATE_ROLES}
    before, errors_before = {}, {}
    private_started = False
    try:
        found, cache, errors = scan(nonprivate, result, METADATA_ROLES)
        before.update(found); errors_before.update(errors)
        result['bindings_before'] = before
        result['binding_errors_before'] = errors_before
        require(not errors, 'public/source identity failure before private reads')
        documents = {key: parse_role(cache[key], key, result) for key in METADATA_ROLES}
        codec = documents['codec_freeze']
        require(codec['qualification_passed'] is True and codec['named_cases_passed'] == 14 and
                codec['qualification_attempts'] == 1 and codec['ledger_unchanged'] is True,
                'codec qualification changed')
        context = operations.measure(result, 'phases', 'metadata_contract',
                                     lambda: bindings.metadata_contract(documents, profile))
        private_started = True
        selected = {k: records[k] for k in PRIVATE_ROLES}
        found, cache, errors = scan(selected, result, PRIVATE_ROLES)
        before.update(found); errors_before.update(errors)
        require(not errors, 'sealed private JSON identity failure')
        for key in PRIVATE_ROLES:
            documents[key] = parse_role(cache[key], key, result, private=True)
        wires, initial, expected = operations.measure(
            result, 'phases', 'sealed_document_contract',
            lambda: bindings.document_contract(documents, profile, context))
        result['experiment_attempts'] += 1
        operations.measure(result, 'phases', 'fixed_wire_experiment',
            lambda: operations.convert_and_apply(context, wires, initial, expected, profile, directory, result))
        result['experiment_completions'] += 1
        result['status'] = 'passed'
    except BaseException as error:
        result.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        final_records = records if private_started else nonprivate
        result['private_binding_reads_started'] = private_started
        result['bindings_not_read'] = [] if private_started else list(PRIVATE_ROLES)
        try:
            after, _, errors = scan(final_records, result)
            result['bindings_after'] = after
            result['binding_errors_after'] = errors
            result['bindings_before'] = before
            result['binding_errors_before'] = errors_before
            result['bound_bytes_unchanged'] = bool(
                not errors_before and not errors and before == after and len(before) == len(records))
            if not result['bound_bytes_unchanged']:
                result['status'] = 'failed'
        except BaseException as error:
            result.update(status='failed', final_binding_error_type=type(error).__name__,
                          final_binding_error=str(error), bound_bytes_unchanged=False)
    return result


def bootstrap(path, result, role, expected=None):
    row = {'role': role, 'attempted': True, 'completed': False}
    result['bootstrap_reads'].append(row)
    path = Path(path)
    require(path.is_absolute() and path.suffix.lower() != '.npz' and not path.is_symlink(),
            'unsafe bootstrap path')
    require(path.stat().st_size <= FILE_CAP, 'bootstrap cap')
    with path.open('rb') as handle:
        data = handle.read(FILE_CAP + 1)
    row.update(bytes=len(data), sha256=digest(data), completed=True)
    require(len(data) <= FILE_CAP, 'bootstrap cap')
    if expected is not None:
        require(row['bytes'] == expected['bytes'] and row['sha256'] == expected['sha256'],
                'bootstrap identity mismatch')
    return data


def active_source_paths():
    import binary_primitives, compact_codec, compact_cli
    import affine_exact, ledger_model, ledger_codec, envelope_ledger
    modules = (bindings, operations, binary_primitives, compact_codec, compact_cli,
               affine_exact, ledger_model, ledger_codec, envelope_ledger)
    return {str(Path(__file__).resolve())} | {str(Path(x.__file__).resolve()) for x in modules}


def validate_actual_profile(profile):
    require(profile['schema'] == 'hepta.compact-wire.readonly-inputs.v1' and
            profile['kind'] == 'actual-wire-readonly', 'actual profile required')
    require(profile['dimensions'] == {'constraints': 42, 'feature': 768, 'selected': 764} and
            profile['rows'] == list(range(4, 768)), 'fixed model geometry')
    require(profile['shards'] == [[0, 11], [11, 22], [22, 32], [32, 42]], 'fixed logical shards')
    require(profile['original_four_message_bytes'] == 613283 and
            profile['original_C_D_array_bytes'] == 513408, 'sealed byte denominators')
    require(profile['prior_binding_keys'] == 117 and profile['prior_distinct_paths'] == 114,
            'prior binding key/path counts')


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', required=True, type=Path)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    require(args.out.is_absolute(), 'absolute output directory required')
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    result = initial_result()
    result['freeze_sha256'] = args.freeze_sha256
    started, cpu = time.perf_counter(), time.process_time()
    freeze_record = None
    try:
        freeze_bytes = bootstrap(args.freeze, result, 'source_freeze_before')
        require(digest(freeze_bytes) == args.freeze_sha256, 'freeze identity mismatch')
        freeze_record = {'path': str(args.freeze), 'bytes': len(freeze_bytes),
                         'sha256': args.freeze_sha256}
        frozen = strict_json(freeze_bytes)
        require(frozen['schema'] == 'hepta.compact-wire.readonly-freeze.v1' and
                frozen['qualification']['passed'] is True and
                frozen['planned_actual_runs'] == 1 and frozen['planned_NPZ_reads'] == 0,
                'qualified source freeze required')
        files = frozen['files']
        require(active_source_paths() <= {x['path'] for x in files.values()},
                'active module missing from frozen files')
        profile_row = files['WIRE_INPUT_BINDINGS_V1.json']
        profile = strict_json(bootstrap(profile_row['path'], result, 'input_profile', profile_row))
        validate_actual_profile(profile)
        extras = {'frozen_source:' + key: {k: row[k] for k in ('path', 'bytes', 'sha256')}
                  for key, row in files.items()}
        extras['current_freeze'] = freeze_record
        execute_profile(profile, extras, args.out, result)
    except BaseException as error:
        result.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        try:
            if freeze_record is not None:
                bootstrap(args.freeze, result, 'source_freeze_after', freeze_record)
                result['freeze_unchanged'] = True
            else:
                result['freeze_unchanged'] = None
        except BaseException as error:
            result.update(status='failed', freeze_unchanged=False,
                          freeze_final_error_type=type(error).__name__, freeze_final_error=str(error))
        result['internal_cost'] = {
            'wall_seconds': time.perf_counter() - started,
            'self_cpu_seconds': time.process_time() - cpu,
            'self_peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope': 'bootstrap, provenance, JSON restore, codec rebuild, twelve ledger operations, comparisons and artifacts; excludes process startup and final public/seal serialization'}
    public_data = json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
    public = operations.write_private(args.out, 'WIRE_PUBLIC_RESULTS.json', public_data, result)
    seal = {'schema': 'hepta.compact-wire.readonly-seal.v1', 'status': result['status'],
            'freeze_sha256': args.freeze_sha256,
            'files': [{k: row[k] for k in ('name', 'bytes', 'sha256', 'mode')}
                      for row in result['artifacts'] if row['completed']]}
    operations.write_private(args.out, 'WIRE_SEAL.json',
                             json.dumps(seal, sort_keys=True, indent=2).encode() + b'\n', result)
    print(json.dumps({'status': result['status'], 'public': public['sha256']}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
