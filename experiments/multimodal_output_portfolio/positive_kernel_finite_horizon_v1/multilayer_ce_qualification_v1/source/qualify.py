"""Authorized child entry; not executed during source preparation."""
from fractions import Fraction as F
import json
import re
import sys
from pathlib import Path
import traceback

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
sys.path.insert(0, str(SOURCE))
from typed_journal import Codec, Journal, identity, write_json
from backend_adapter import Boundaries, definitions
from cases import Cases


def decode_input(value):
    if type(value) is str and value.startswith('q:'):
        if not re.fullmatch(r'q:-?(0|[1-9][0-9]*)/[1-9][0-9]*', value):
            raise ValueError('Canonical exact input literal required')
        n, d = value[2:].split('/')
        result = F(int(n), int(d))
        if str(result.numerator) + '/' + str(result.denominator) != value[2:]:
            raise ValueError('Reduced exact input literal required')
        return result
    if type(value) is list:
        return tuple(decode_input(v) for v in value)
    if type(value) is dict:
        return {k: decode_input(v) for k, v in value.items()}
    return value


def main():
    output = Path(sys.argv[1]).resolve()
    if output != ROOT / 'actual_v1':
        raise ValueError('Only the fixed once output is admitted')
    manifest = json.loads((ROOT / 'SOURCE_MANIFEST.json').read_bytes())
    for name, expected in manifest['files'].items():
        actual = identity(ROOT / name)
        if (actual['bytes'], actual['sha256']) != (expected['bytes'], expected['sha256']):
            raise ValueError('Source mismatch: ' + name)
    original_inputs = json.loads((ROOT / 'INPUTS.json').read_bytes())
    fixtures = {'graphs': decode_input(original_inputs['graphs']),
                'extra': decode_input(original_inputs['extra']),
                'groups': tuple(original_inputs['groups'])}
    contract = json.loads((ROOT / 'COUNT_CONTRACT.json').read_bytes())
    loader, loader_pin = definitions('multilayer_qualification_loader', ROOT / 'vendor/source/load_frozen_backends.py')
    strict, errors, admission = loader.load_frozen_backends()
    core, core_pin = definitions('multilayer_qualification_core', ROOT / 'vendor/source/raw_ce_composition.py')
    write_json(output / 'BACKEND_ADMISSION.json', {'loader': loader_pin, 'core': core_pin, 'frozen_dependencies': admission})
    journal = Journal(output, Codec(strict.project_exact, strict.Interval), core.CompositionFailure)
    boundary = Boundaries(strict, errors, journal)
    status, finalization_errors, summary = False, [], None
    try:
        boundary.install()
        summary = Cases(journal, core, boundary, fixtures, contract).run()
        readback = journal.full_readback()
        journal.check('FINAL.typed_record_count', readback['typed_records'] == contract['typed_originals'])
        readback = journal.full_readback()  # Includes the last check; no arithmetic rerun.
        write_json(output / 'COMPLETE_READBACK.json', readback)
        status = True
    except BaseException as error:
        write_json(output / 'FAILURE.json', {'type': type(error).__name__, 'message': str(error),
            'traceback': ''.join(traceback.format_exception(type(error), error, error.__traceback__)),
            'counts': journal.counts(), 'completed_groups': journal.completed_groups})
        traceback.print_exc()
    finally:
        try:
            if boundary.installed:
                write_json(output / 'BACKEND_RESTORE.json', boundary.restore())
        except BaseException as error:
            finalization_errors.append({'stage': 'backend_restore', 'type': type(error).__name__, 'message': str(error)})
        try:
            journal.close()
        except BaseException as error:
            finalization_errors.append({'stage': 'journal_close', 'type': type(error).__name__, 'message': str(error)})
        write_json(output / 'CALL_INDEX.json', journal.calls)
        write_json(output / 'CHECKS.json', journal.checks)
        result = {'schema': 'ndu.multilayer-ce.qualification.v1', 'passed': status and not finalization_errors,
            'completed_groups': journal.completed_groups, 'counts': journal.counts(),
            'check_count': len(journal.checks), 'summary': summary, 'finalization_errors': finalization_errors,
            'qualification_runs': 1, 'physical_scientific_experiments': 0, 'model_native_target_calls': 0,
            'production_IEEE_graph_qualified': False, 'actual_B2_N7_errors_certified': False}
        write_json(output / 'RESULT.json', result)
    print(json.dumps({'passed': result['passed'], 'groups': len(journal.completed_groups),
                      'boundary_requests': len(journal.calls)}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
