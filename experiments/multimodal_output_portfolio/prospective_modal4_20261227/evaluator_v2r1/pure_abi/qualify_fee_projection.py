"""One fixed saved-fee ABI regression; no N7 stage, model, codec or target run.

Only named pure functions are extracted from the pinned source AST. NumPy is
imported for the original public projector's type dispatch, but no array or
numerical model is constructed. The packet fixture contains visible counts
only: its guard is deliberately not real ObservedPacket admission. This test
certifies the Fraction/JSON boundary, not physical input validity or full N7.
"""
import ast
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parent


def enc(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def read_pin(row):
    raw = Path(row['path']).read_bytes()
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('Exact original source/fixture pin: ' + row['path'])
    return raw


def functions(raw, names, namespace, filename):
    parsed = ast.parse(raw.decode('utf-8'), filename=filename)
    selected = [n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if len(selected) != len(names) or {n.name for n in selected} != set(names):
        raise ValueError('Exact named pure functions only')
    module = ast.Module(body=selected, type_ignores=[])
    exec(compile(module, filename, 'exec'), namespace)
    return {name: namespace[name] for name in names}


def condition(raw, filename):
    """Extract the actual fee-comparison expression, not a mirrored predicate."""
    tree = ast.parse(raw.decode('utf-8'), filename=filename)
    run = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'run']
    if len(run) != 1:
        raise ValueError('One actual run function')
    matches = []
    for node in ast.walk(run[0]):
        if isinstance(node, ast.If) and any(
            isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
            and isinstance(c.func.value, ast.Name) and c.func.value.id == 'mm4_fees'
            and c.func.attr == 'record' for c in ast.walk(node.test)
        ):
            matches.append(node.test)
    if len(matches) != 1:
        raise ValueError('One exact fee boundary')
    return compile(ast.Expression(body=matches[0]), filename, 'eval'), ast.dump(matches[0], include_attributes=False)


def lift(value):
    if type(value) is dict and set(value) == {'numerator', 'denominator'}:
        return Fraction(int(value['numerator']), int(value['denominator']))
    if type(value) is dict:
        return {k: lift(v) for k, v in value.items()}
    if type(value) is list:
        return tuple(lift(v) for v in value)
    return value


def fraction_count(value):
    if type(value) is Fraction:
        return 1
    if type(value) is dict:
        return sum(fraction_count(x) for x in value.values())
    if type(value) in (list, tuple):
        return sum(fraction_count(x) for x in value)
    return 0


def main():
    out = ROOT / 'first_regression_v1'
    out.mkdir(exist_ok=False)
    started = time.monotonic()
    pins = json.loads((ROOT / 'INPUT_AND_SOURCE_PINS.json').read_bytes())
    raws = {key: read_pin(pin) for key, pin in pins.items()}
    saved = json.loads(raws['fixture'])
    cases = []
    calls = {'packet_count_only_guard': 0, 'candidate_module_imports': 0,
             'model_codec_target_stage_calls': 0, 'arrays_constructed': 0}
    returned = []
    failure = None

    def record(name, passed, observations):
        row = {'name': name, 'passed': passed is True, 'observations': observations}
        (out / (name + '.json')).write_bytes(enc(row))
        cases.append(row)
        if passed is not True:
            raise AssertionError(name)

    try:
        digest = functions(raws['digest'], ['digest'], {'hashlib': hashlib, 'json': json},
                           pins['digest']['path'])['digest']
        project = functions(raws['public_project'], ['project'],
                            {'Fraction': Fraction, 'np': np, 'hashlib': hashlib},
                            pins['public_project']['path'])['project']
        fee_identity = functions(raws['fee_identity'], ['fee_identity'],
                                 {'F': Fraction, 'hashlib': hashlib, 'json': json},
                                 pins['fee_identity']['path'])['fee_identity']

        def validate_count_carrier(packet):
            calls['packet_count_only_guard'] += 1
            if type(packet) is not SimpleNamespace or len(packet.memories) != 4:
                raise TypeError('Synthetic count-only ABI carrier')
            if any(type(m.visible_count) is not int or m.visible_count < 0 for m in packet.memories):
                raise TypeError('Exact nonnegative count fixture')

        namespace = {'F': Fraction, 'PRICE': Fraction(1, 2000), 'MODAL_UNITS': (1, 1, 1, 1),
                     'CRITIC_UNITS': 1, 'media': SimpleNamespace(validate_packet=validate_count_carrier),
                     'table': SimpleNamespace(_digest=digest),
                     'objective': SimpleNamespace(fee_identity=fee_identity)}
        fee_functions = functions(raws['fees'], ['per_row', 'record'], namespace, pins['fees']['path'])
        fees_api = SimpleNamespace(**fee_functions)
        old_condition, old_ast = condition(raws['old_score'], pins['old_score']['path'])
        new_condition, new_ast = condition(raws['patched_score'], pins['patched_score']['path'])
        price = lift(saved['fee_policy'])
        packets, fees_values, raw_records = [], [], []
        for i, expected in enumerate(saved['fee_records']):
            packet = SimpleNamespace(memories=tuple(SimpleNamespace(visible_count=n)
                                     for n in (expected['visible_count'], 0, 0, 0)))
            fees = fees_api.per_row(packet, price)
            actual = fees_api.record(packet, fees, price)
            packets.append(packet); fees_values.append(fees); raw_records.append(actual)
            observations = {'source_locator': saved['source_locators']['records'][i],
                'visible_count': expected['visible_count'], 'fraction_leaves': fraction_count(actual),
                'actual_record_projection': project(actual), 'saved_producer_projection': expected,
                'fee_identity': fee_identity(fees)}
            returned.append(observations)
            record('A0%d_actual_fee_projection' % (i + 1),
                   type(actual['fees']['static_total']) is tuple
                   and fraction_count(actual) > 0 and project(actual) == expected,
                   observations)

        env = {'digest': digest, 'project': project, 'mm4_fees': fees_api, 'price': price}
        for i in range(2):
            e = dict(env, row={'packet': packets[i]}, fees=fees_values[i],
                     item={'fees': saved['fee_records'][i]})
            error = None
            try:
                eval(old_condition, e)
            except TypeError as exc:
                error = {'type': type(exc).__name__, 'message': str(exc)}
            record('A0%d_original_rejected' % (i + 3), error is not None,
                   {'actual_exception': error, 'condition_AST': old_ast})

        fixed_results = []
        for i in range(2):
            e = dict(env, row={'packet': packets[i]}, fees=fees_values[i],
                     item={'fees': saved['fee_records'][i]})
            fixed_results.append(eval(new_condition, e))
        record('A05_revised_exact_predicate', fixed_results == [False, False],
               {'mismatch_predicates': fixed_results, 'condition_AST': new_ast})

        roundtrip = [json.loads(enc(project(x))) == y for x, y in zip(raw_records, saved['fee_records'])]
        exact_words = price['emit'] != 9 * Fraction(1, 2000) and price['refine'] != 18 * Fraction(1, 2000)
        record('A06_exact_json_roundtrip_and_price_words', all(roundtrip) and exact_words,
               {'roundtrip_equal': roundtrip, 'original_F64_emit_not_nominal': str(price['emit']),
                'original_F64_refine_not_nominal': str(price['refine']),
                'whole_modal_and_critic_nominal': '1/2000'})

        mutations = []
        for i in range(2):
            changed = copy.deepcopy(saved['fee_records'][i])
            f = changed['fees']['static_total'][0]
            f['numerator'] = str(int(f['numerator']) + 1)
            e = dict(env, row={'packet': packets[i]}, fees=fees_values[i], item={'fees': changed})
            mutations.append(eval(new_condition, e))
        record('A07_saved_one_word_mutation_rejected', mutations == [True, True],
               {'mismatch_predicates': mutations, 'changed_field': 'fees.static_total[0].numerator',
                'increment': '1 at saved denominator'})

        cross = []
        for i in range(2):
            e = dict(env, row={'packet': packets[i]}, fees=fees_values[i],
                     item={'fees': saved['fee_records'][1 - i]})
            cross.append(eval(new_condition, e))
        record('A08_distinct_actual_rows_not_interchangeable', cross == [True, True],
               {'mismatch_predicates': cross, 'same_fee_policy_identity': price['identity'],
                'actual_visible_counts': [r['visible_count'] for r in saved['fee_records']]})
    except BaseException as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        (out / 'SOURCE_AND_INPUT_AFTER.json').write_bytes(enc({key: {
            'bytes': len(raw := read_pin(pin)), 'sha256': hashlib.sha256(raw).hexdigest()
            } for key, pin in pins.items()}))
        result = {'schema': 'ndu.n7.fee-projection-ABI-regression.v1',
                  'passed': failure is None and len(cases) == 8,
                  'completed_cases': len(cases), 'error': failure, 'elapsed_seconds': time.monotonic() - started,
                  'pure_calls_scope': calls, 'new_scientific_calls': 0,
                  'new_target_media_embedding_reads': 0, 'source_result': saved['source_result'],
                  'fixed_case_names': [row['name'] for row in cases],
                  'actual_full_N7_pass_claim': False,
                  'packet_admission_and_array_projection_branches_not_qualified': True}
        (out / 'RESULT.json').write_bytes(enc(result))
    print(json.dumps(result, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    raise SystemExit(main())
