"""Bounded local JSON-message/binary conversion, with exclusive output files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import compact_codec as codec
from affine_exact import Work, Rejected, BudgetRejected
from ledger_model import canonical_json, message_wire
from ledger_codec import budget_object, read_context, restore_message

FILE_CAP = 2097152


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise Rejected('duplicate JSON object key')
            result[key] = value
        return result
    def invalid(value):
        raise Rejected('nonfinite JSON constant: ' + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)


def load_file(path, result, role):
    row = {'role': role, 'attempted': True, 'completed': False}
    result['input_reads'].append(row)
    if path.is_symlink() or path.stat().st_size > FILE_CAP:
        raise BudgetRejected('input symlink or file-byte cap')
    with path.open('rb') as handle:
        data = handle.read(FILE_CAP + 1)
    row['bytes_read'] = len(data)
    if len(data) > FILE_CAP:
        raise BudgetRejected('input file-byte cap')
    row.update(completed=True, sha256=hashlib.sha256(data).hexdigest())
    return data


def parse_context(data, trace):
    trace.update(api='binary_cli_context', status='running', completed=False)
    try:
        obj = strict_json(data)
        if type(obj) is not dict or 'budget' not in obj:
            raise Rejected('context object required')
        work = Work(budget_object(obj['budget']), trace)
        context = read_context(obj, work)
        trace.update(status='completed', completed=True)
        return context
    except BaseException as error:
        trace.update(status='rejected', error_type=type(error).__name__, error=str(error))
        raise


def sources():
    root = Path(__file__).resolve().parent
    paths = [root / x for x in ('binary_primitives.py', 'compact_codec.py', 'compact_cli.py')]
    paths += [root.parent / 'envelope_ledger_v1' / x for x in
              ('affine_exact.py', 'ledger_model.py', 'envelope_ledger.py', 'ledger_codec.py')]
    result = {}
    for path in paths:
        data = path.read_bytes()
        result[str(path)] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('encode', 'decode'), required=True)
    parser.add_argument('--context', type=Path, required=True)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    if args.receipt.exists():
        raise FileExistsError('refusing existing receipt')
    os.umask(0o077)
    started, cpu = time.perf_counter(), time.process_time()
    result = {'schema': 'hepta.affine-envelope.binary-cli.v1', 'mode': args.mode,
              'status': 'running', 'input_reads': [], 'context_parse': {},
              'json_restore': {}, 'codec': {}, 'NPZ_reads': 0, 'model_forwards': 0,
              'candidate_constructions': 0, 'network_experiments': 0}
    try:
        result['source_before'] = sources()
        if args.output.exists():
            raise FileExistsError('refusing existing output')
        context = parse_context(load_file(args.context, result, 'context'), result['context_parse'])
        data = load_file(args.input, result, 'message_or_packet')
        if args.mode == 'encode':
            message = restore_message(strict_json(data), context, trace=result['json_restore'])
            converted = codec.encode_message(context, message, trace=result['codec'])
        else:
            message = codec.decode_message(context, data, trace=result['codec'])
            converted = canonical_json(message_wire(message))
        if len(converted) > FILE_CAP:
            raise BudgetRejected('output file-byte cap')
        with args.output.open('xb') as handle:
            handle.write(converted)
        result['output'] = {'bytes': len(converted), 'sha256': hashlib.sha256(converted).hexdigest()}
        result['status'] = 'completed'
    except BaseException as error:
        result.update(status='rejected', error_type=type(error).__name__, error=str(error))
    finally:
        try:
            result['source_after'] = sources()
            result['sources_unchanged'] = result.get('source_before') == result['source_after']
            if not result['sources_unchanged']:
                result.update(status='rejected', source_identity_error=True)
        except BaseException as error:
            result.update(status='rejected', source_identity_error=str(error))
        result['cost'] = {'wall_seconds': time.perf_counter() - started,
                          'self_cpu_seconds': time.process_time() - cpu,
                          'self_peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          'scope': 'conversion plus source/input checks; excludes startup and receipt serialization'}
        with args.receipt.open('x') as handle:
            json.dump(result, handle, sort_keys=True, indent=2)
            handle.write('\n')
    print(json.dumps({'status': result['status'], 'output': result.get('output')}))
    return 0 if result['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
