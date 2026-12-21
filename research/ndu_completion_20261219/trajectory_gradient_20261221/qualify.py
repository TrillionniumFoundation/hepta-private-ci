"""One frozen exact-arithmetic qualification; no model or dataset access."""
import argparse
import datetime
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
from check_models import PLAN, Checks, batches, cancellation, coupled

SOURCES = ('THEORY_ZH.md', 'PROTOCOL.md', 'finite_models.py', 'check_models.py', 'qualify.py')


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def encode(value):
    if isinstance(value, Fraction):
        return f'{value.numerator}/{value.denominator}'
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(encode(value), stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def source_identity(expected, check):
    root = Path(__file__).resolve().parent
    freeze_path = root / 'SOURCE_FREEZE.json'
    freeze_id = identity(freeze_path)
    check.need(freeze_id['sha256'] == expected, 'Published freeze identity')
    frozen = json.loads(freeze_path.read_bytes())
    check.need(frozen['schema'] == 'hepta.trajectory-gradient.finite-freeze.v1'
               and set(frozen['sources']) == set(SOURCES) and frozen['plan'] == PLAN, 'Frozen source/plan inventory')
    actual = {name: identity(root / name) for name in SOURCES}
    check.need(actual == frozen['sources'], 'Scientific source bytes')
    return dict(freeze=freeze_id, sources=actual)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--source-freeze-sha256', required=True)
    parser.add_argument('--publication', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    if args.output.resolve().is_relative_to(root):
        raise ValueError('Output must be separate from the source directory')
    args.output.mkdir(parents=True, exist_ok=False)
    check, code, records = Checks(), 1, 0
    started = time.monotonic()
    result = dict(schema='hepta.trajectory-gradient.finite-qualification.v1', passed=False,
        publication=args.publication, plan=PLAN, python=sys.version,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        model_executed=False, data_or_labels_opened=False, optimizer_updates=0,
        automatic_retry=False, general_proof_replaced_by_finite_check=False)
    try:
        check.need(sys.version_info[:3] == (3, 12, 16), 'Fixed CPython version')
        result['source_before'] = source_identity(args.source_freeze_sha256, check)
        save(args.output / 'START.json', result)
        with (args.output / 'cases.jsonl').open('x', encoding='utf-8') as stream:
            def write(case):
                nonlocal records
                stream.write(json.dumps(encode(case), sort_keys=True, allow_nan=False) + '\n')
                stream.flush()
                records += 1
            observed = coupled(check, write)
            observed.update(cancellation(check, write))
            observed.update(batches(check, write))
        check.need(observed == PLAN and records == 53, 'Complete predeclared finite inventory')
        result['observed'] = observed
        code = 0
    except BaseException:
        result['failure'] = traceback.format_exc()
        print(result['failure'], file=sys.stderr, flush=True)
    try:
        check.scope = 'final source identity'
        result['source_after'] = source_identity(args.source_freeze_sha256, check)
        check.need(result.get('source_before') == result['source_after'], 'Source changed during qualification')
    except BaseException:
        code = 1
        result['identity_failure'] = traceback.format_exc()
        print(result['identity_failure'], file=sys.stderr, flush=True)
    result.update(passed=code == 0, exit_code=code, assertions=check.assertions,
        last_scope=check.scope, records_written=records, elapsed_seconds=time.monotonic()-started,
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    save(args.output / 'RESULT.json', result)
    files = {p.name: identity(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    save(args.output / 'MANIFEST.json', files)
    print(json.dumps(dict(passed=code == 0, exit_code=code, assertions=check.assertions, records=records)), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
