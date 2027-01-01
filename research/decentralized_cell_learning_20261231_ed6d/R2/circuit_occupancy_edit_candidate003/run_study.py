"""One reviewed finite-control run; no model, native owner, or network calls.

All primary records are written and re-read before the independent reference
module is imported.  Unexpected failures retain their case and partial result,
stop the study, and never trigger a retry or a reference run.
"""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback


SOURCE_FILES = ('rational_work.py', 'occupancy_solver.py', 'analytic_reference.py',
                'run_study.py', 'PROTOCOL.json', 'THEORY_ZH.md')
FALSE_FLAGS = {
    'model_calls': 0, 'training_runs': 0, 'native_runs': 0, 'real_users': 0,
    'network_calls': 0, 'production_adoption': False, 'settlement_authority': False,
    'actual_user_benefit_demonstrated': False, 'general_neural_training': False,
}


def json_value(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    return value


def json_bytes(value):
    return (json.dumps(json_value(value), ensure_ascii=False, sort_keys=True,
                       indent=2, allow_nan=False) + '\n').encode('utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def column(name, probabilities, duration, reward, costs):
    return {'name': name, 'p': probabilities, 't': duration, 'r': reward, 'c': costs}


def nominal(name, bound='1/5', two_resources=False):
    result = {
        'name': name, 'regeneration_state': 0, 'return_potential': ['0', '2'],
        'budgets': [bound],
        'states': [
            [column('0fast', ['1/2', '1/2'], '1', '2', ['0']),
             column('0deep', ['1/4', '3/4'], '2', '5', ['1'])],
            [column('1fast', ['3/4', '1/4'], '1', '1', ['0']),
             column('1deep', ['1/2', '1/2'], '3', '6', ['1'])],
        ],
    }
    if two_resources:
        result['budgets'].append('1/10')
        for i, group in enumerate(result['states']):
            for j, entry in enumerate(group):
                entry['c'].append('1' if i == 1 and j == 1 else '0')
    return result


def actual_model():
    return {
        'name': 'frozen_actual_perturbation', 'regeneration_state': 0,
        'return_potential': ['0', '3'], 'budgets': ['1/5'],
        'states': [
            [column('0fast', ['49/100', '51/100'], '101/100', '199/100', ['0']),
             column('0deep', ['1/4', '3/4'], '201/100', '499/100', ['1'])],
            [column('1fast', ['37/50', '13/50'], '101/100', '99/100', ['0']),
             column('1deep', ['51/100', '49/100'], '301/100', '599/100', ['1'])],
        ],
    }


def cycles(name, growth=None, overhead=False):
    n = 2 if growth is None else 3
    outward = ['0', '1'] + (['0'] if n == 3 else [])
    back = ['1'] + ['0'] * (n - 1)
    result = {
        'name': name, 'regeneration_state': 0,
        'return_potential': ['0'] + ['1'] * (n - 1), 'budgets': [],
        'states': [
            [column('0fast', list(outward), '11' if overhead else '1', '4', []),
             column('0slow', list(outward), '19' if overhead else '9', '9', [])],
            [column('1return', list(back), '11' if overhead else '1', '0', [])],
        ],
    }
    if growth is not None:
        result['states'][0].append(column('0new', ['0', '0', '1'],
                                          '11' if overhead else '1', '0', []))
        result['states'].append([column('2return', list(back),
                                         '11' if overhead else '1', growth, [])])
    return result


def make_cases():
    """Frozen inputs only.  This function does not solve or evaluate a model."""
    cases = []
    for index, bound in enumerate(('0', '1/10', '1/5', '1/4', '1/3', '5/13', '1/2'), 1):
        cases.append({'id': f'{index:02d}_budget', 'kind': 'budget',
                      'model': nominal(f'budget_{index}', bound),
                      'expected': {'status': 'returned', 'result_status': 'finite_model_optimum'}})
    cases.append({'id': '08_two_resources', 'kind': 'two_resources',
                  'model': nominal('two_resources', two_resources=True),
                  'expected': {'status': 'returned', 'result_status': 'finite_model_optimum'}})
    for index, denominator, status in ((9, 8, 'encoded_resource_rejected'),
                                       (10, 16, 'encoded_model_candidate'),
                                       (11, 2 ** 32, 'encoded_resource_rejected')):
        cases.append({'id': f'{index:02d}_encoding', 'kind': 'encoding',
                      'model': nominal('encoding'), 'denominator': denominator,
                      'expected': {'status': 'returned', 'result_status': status}})
    cases.append({'id': '12_model_error_margin', 'kind': 'model_error',
                  'model': nominal('nominal_margin', '19/100'), 'actual': actual_model(),
                  'expected': {'status': 'returned', 'result_status': 'synthetic_model_error_readback'}})
    for index, decisions in ((13, 1), (14, 8)):
        cases.append({'id': f'{index:02d}_finite_window', 'kind': 'window',
                      'model': nominal('window'), 'decisions': decisions,
                      'initial': ['1/3', '2/3'],
                      'expected': {'status': 'returned', 'result_status': 'finite_decision_window'}})
    for index, tag, growth, overhead in ((15, 'base', None, False),
                                         (16, 'useful_growth', '5', False),
                                         (17, 'neutral_growth', '0', False),
                                         (18, 'forced_overhead', '5', True)):
        cases.append({'id': f'{index:02d}_{tag}', 'kind': 'cycle',
                      'model': cycles(tag, growth, overhead),
                      'expected': {'status': 'returned', 'result_status': 'finite_model_optimum'}})
    invalid = []
    row = nominal('bad_transition'); row['states'][0][0]['p'] = ['1/2', '1/4']
    invalid.append((19, 'bad_transition', row, 'TRANSITION'))
    row = nominal('zero_time'); row['states'][0][0]['t'] = '0'
    invalid.append((20, 'zero_time', row, 'MODEL_RANGE'))
    row = nominal('empty_actions'); row['states'][1] = []
    invalid.append((21, 'empty_actions', row, 'MODEL_SIZE'))
    row = nominal('closed_class')
    for entry in row['states'][1]:
        entry['p'] = ['0', '1']
    invalid.append((22, 'closed_class', row, 'RETURN_POTENTIAL'))
    row = nominal('float_input'); row['states'][0][0]['t'] = 1.0
    invalid.append((23, 'float_input', row, 'INPUT_ENCODING'))
    row = nominal('noncanonical'); row['states'][0][0]['t'] = '2/2'
    invalid.append((24, 'noncanonical', row, 'INPUT_ENCODING'))
    for index, tag, raw, code in invalid:
        cases.append({'id': f'{index:02d}_{tag}', 'kind': 'invalid', 'model': raw,
                      'expected': {'status': 'refused', 'code': code, 'provisional': False}})
    cases.extend([
        {'id': '25_zero_work', 'kind': 'zero_work', 'model': nominal('zero_work'),
         'expected': {'status': 'refused', 'code': 'WORK_LIMIT', 'provisional': False}},
        {'id': '26_zero_deadline', 'kind': 'zero_deadline', 'model': nominal('zero_deadline'),
         'expected': {'status': 'refused', 'code': 'DEADLINE', 'provisional': False}},
        {'id': '27_provisional_deadline', 'kind': 'provisional_deadline',
         'model': nominal('provisional_deadline'),
         'expected': {'status': 'refused', 'code': 'DEADLINE', 'provisional': True}},
        {'id': '28_injected_runtime_error', 'kind': 'injected_runtime_error',
         'model': nominal('injected_runtime_error'),
         'expected': {'status': 'injected_runtime_error', 'provisional': True}},
        {'id': '29_single_state_infeasible', 'kind': 'one_state',
         'model': {'name': 'infeasible', 'regeneration_state': 0, 'return_potential': ['0'],
                   'budgets': ['0'], 'states': [[column('only', ['1'], '1', '2', ['1'])]]},
         'expected': {'status': 'returned', 'result_status': 'infeasible'}},
        {'id': '30_single_state_constant', 'kind': 'one_state',
         'model': {'name': 'constant', 'regeneration_state': 0, 'return_potential': ['0'],
                   'budgets': [], 'states': [[column('first', ['1'], '2', '6', []),
                                             column('second', ['1'], '2', '6', [])]]},
         'expected': {'status': 'returned', 'result_status': 'finite_model_optimum'}},
    ])
    row = nominal('duplicate_action'); row['states'][0][1]['name'] = '0fast'
    cases.append({'id': '31_duplicate_action', 'kind': 'invalid', 'model': row,
                  'expected': {'status': 'refused', 'code': 'COLUMN_SCHEMA', 'provisional': False}})
    if len(cases) != 31 or len({case['id'] for case in cases}) != 31:
        raise RuntimeError('frozen case roster mismatch')
    return cases


class OutputStore:
    def __init__(self, directory, total_limit=16 * 1024 * 1024, file_limit=4 * 1024 * 1024):
        self.directory = directory
        directory.mkdir(parents=False, exist_ok=False)
        self.total_limit = total_limit
        self.file_limit = file_limit
        self.reserve = 128 * 1024
        self.total = 0
        self.files = []

    def write(self, name, value, emergency=False):
        if not name.endswith('.json') or '/' in name or '\\' in name:
            raise RuntimeError('only bounded original JSON files may be written')
        data = json_bytes(value)
        cap = self.total_limit if emergency else self.total_limit - self.reserve
        if len(data) > self.file_limit or self.total + len(data) > cap:
            raise RuntimeError('original scientific output byte cap')
        path = self.directory / name
        with path.open('xb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        self.total += len(data)
        item = {'path': name, 'bytes': len(data), 'sha256': sha(data)}
        self.files.append(item)
        return item

    def read_exact(self, item):
        data = (self.directory / item['path']).read_bytes()
        if len(data) != item['bytes'] or sha(data) != item['sha256']:
            raise RuntimeError('sealed output changed before reference')
        return json.loads(data)


def sources_now(directory):
    return {name: {'bytes': len(data), 'sha256': sha(data)}
            for name in SOURCE_FILES for data in [(directory / name).read_bytes()]}


def load_module(name, path):
    if name in sys.modules:
        raise RuntimeError('frozen module name already imported: ' + name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def usage():
    record = resource.getrusage(resource.RUSAGE_SELF)
    return {'user_seconds': record.ru_utime, 'system_seconds': record.ru_stime,
            'peak_rss_raw': record.ru_maxrss,
            'peak_rss_unit': 'bytes' if sys.platform == 'darwin' else 'KiB',
            'scope': 'whole current Python process; not request CPU attribution'}


def timing_delta(start, before):
    after = usage()
    return {'wall_nanoseconds': time.monotonic_ns() - start,
            'user_cpu_seconds': after['user_seconds'] - before['user_seconds'],
            'system_cpu_seconds': after['system_seconds'] - before['system_seconds'],
            'process_peak_rss': after, 'clock': 'time.monotonic_ns'}


def error_record(error):
    full = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
    return {'type': type(error).__name__, 'message': str(error),
            'traceback': full[:8192], 'traceback_truncated': len(full) > 8192}


class SyntheticClock:
    """A declared control stimulus, never a measurement of elapsed runtime."""
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value


def primary_case(case, core, arithmetic, study_deadline):
    start, before = time.monotonic_ns(), usage()
    kind = case['kind']
    clock = SyntheticClock() if kind in ('zero_deadline', 'provisional_deadline') else None
    if clock is None:
        remaining = study_deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError('study deadline before primary case')
        budget = arithmetic.Budget(limit=0 if kind == 'zero_work' else 250000,
                                   seconds=min(5, remaining))
    else:
        budget = arithmetic.Budget(limit=250000,
                                   seconds=0 if kind == 'zero_deadline' else 1, clock=clock)
    injected_error = RuntimeError('CONTROLLED_RUNTIME_ERROR_AFTER_PROVISIONAL_V1')
    partial, api_calls = {}, {}
    record = {'case_id': case['id'], 'kind': kind, 'input_sha256': sha(json_bytes(case)),
              'expected': case['expected'], 'false_flags': FALSE_FLAGS,
              'clock_profile': 'synthetic_control' if clock else 'real_monotonic',
              'candidate_qualified': False}

    def provisional_hook(value):
        partial['provisional_callback_seen'] = value
        if kind == 'provisional_deadline':
            # Preserve the Budget's original deadline; only the supplied
            # synthetic clock advances.  There is no sleep or retry.
            clock.value = 2.0
        elif kind == 'injected_runtime_error':
            raise injected_error

    def invoke(name, *arguments, **keywords):
        api_calls[name] = api_calls.get(name, 0) + 1
        return getattr(core, name)(*arguments, **keywords)

    try:
        model = invoke('parse_model', deepcopy(case['model']), budget)
        partial['validated_model'] = model
        callback = provisional_hook if kind in ('provisional_deadline', 'injected_runtime_error') else None
        solution = invoke('solve_model', model, budget, on_provisional=callback)
        partial['nominal_solution'] = solution
        if kind == 'encoding':
            result = invoke('encoding_readback', model, solution, case['denominator'], budget)
            result['nominal_solution'] = solution
        elif kind == 'window':
            initial = [budget.parse(value) for value in case['initial']]
            window = invoke('fixed_decision_window', model, solution['policy'], case['decisions'], initial, budget)
            result = {'status': 'finite_decision_window', 'solution': solution, 'window': window}
        elif kind == 'model_error':
            actual = invoke('parse_model', deepcopy(case['actual']), budget)
            partial['validated_actual_model'] = actual
            candidate = invoke('model_error_readback', model, actual, solution['policy'], budget)
            partial['candidate_error_readback'] = candidate
            baseline = invoke('model_error_readback', model, actual, [[F(1), F(0)], [F(1), F(0)]], budget)
            partial['baseline_error_readback'] = baseline
            upper = [budget.add(row['nominal_rate'], row['bound']) for row in candidate['summaries'][1:]]
            lower = budget.sub(budget.sub(candidate['nominal']['rate'], baseline['nominal']['rate']),
                               budget.add(candidate['summaries'][0]['bound'], baseline['summaries'][0]['bound']))
            improvement = budget.sub(candidate['actual']['rate'], baseline['actual']['rate'])
            result = {'status': 'synthetic_model_error_readback', 'nominal_solution': solution,
                      'candidate': candidate, 'baseline': baseline,
                      'robust_resource_upper': upper, 'robust_improvement_lower': lower,
                      'actual_improvement': improvement,
                      'robust_resource_pass': all(value <= cap for value, cap in zip(upper, actual['bounds'])),
                      'positive_robust_improvement': lower > 0,
                      'measured_or_estimated_from_real_data': False}
        else:
            result = solution
        record['outcome'] = {'status': 'returned', 'result': result}
    except arithmetic.Refusal as error:
        record['outcome'] = {'status': 'refused', 'code': error.code, 'error': error_record(error)}
    except Exception as error:
        injected = error is injected_error and kind == 'injected_runtime_error'
        record['outcome'] = {'status': 'injected_runtime_error' if injected else 'unexpected_error',
                             'exact_injected_object': injected, 'error': error_record(error)}
    finally:
        record['partial'] = partial
        record['work'] = budget.snapshot()
        record['explicit_api_calls_attempted'] = api_calls
        record['nested_policy_evaluations_separately_counted'] = False
        record['timing'] = timing_delta(start, before)
    return record


def primary_contract(case, record):
    expected, observed = case['expected'], record['outcome']
    if observed['status'] != expected['status']:
        raise RuntimeError('unexpected primary outcome in ' + case['id'])
    if expected['status'] == 'returned' and observed['result']['status'] != expected['result_status']:
        raise RuntimeError('unexpected primary result status in ' + case['id'])
    if expected['status'] == 'refused' and observed.get('code') != expected['code']:
        raise RuntimeError('unexpected refusal code in ' + case['id'])
    if 'provisional' in expected:
        if (record['work']['provisional'] is not None) != expected['provisional']:
            raise RuntimeError('provisional evidence not preserved in ' + case['id'])
    if expected['status'] == 'injected_runtime_error' and observed.get('exact_injected_object') is not True:
        raise RuntimeError('unplanned RuntimeError cannot be accepted as the injected control')
    if observed['status'] != 'returned' and record.get('candidate_qualified') is not False:
        raise RuntimeError('refusal or partial candidate granted qualification')


def compare_subset(observed, expected, path, checks):
    if isinstance(expected, dict):
        if not isinstance(observed, dict):
            raise RuntimeError('reference mapping type mismatch at ' + path)
        for key, value in expected.items():
            if key not in observed:
                raise RuntimeError('missing primary field ' + path + '.' + key)
            compare_subset(observed[key], value, path + '.' + key, checks)
    elif isinstance(expected, list):
        if not isinstance(observed, list) or len(observed) != len(expected):
            raise RuntimeError('reference sequence mismatch at ' + path)
        for index, (a, b) in enumerate(zip(observed, expected)):
            compare_subset(a, b, path + '[' + str(index) + ']', checks)
    else:
        checks.append({'field': path, 'passed': type(observed) is type(expected) and observed == expected})
        if not checks[-1]['passed']:
            raise RuntimeError('exact reference mismatch at ' + path)


def reference_case(case, record, reference, study_deadline):
    start, before = time.monotonic_ns(), usage()
    work = reference.ReferenceWork(limit=250000, deadline=min(study_deadline, time.monotonic() + 5))
    checks, expected, target = [], None, None
    result = {'case_id': case['id'], 'input_sha256': sha(json_bytes(case)),
              'primary_case_sha256': sha(json_bytes(record)),
              'false_flags': FALSE_FLAGS, 'candidate_qualified': False}
    try:
        kind = case['kind']
        if case['expected']['status'] != 'returned':
            primary_contract(case, record)
            checks.append({'field': 'original_refusal_or_injected_failure_preserved', 'passed': True})
            result['oracle_kind'] = 'contract_observation_only_no_independent_numerical_solution'
        else:
            observed = record['outcome']['result']
            target = observed
            if kind == 'budget':
                full = reference.budget_optimum(case['model'], work)
                expected = {key: full[key] for key in ('status', 'x', 'policy', 'objective', 'resource_slack')}
                result['closed_form_details'] = full
            elif kind == 'two_resources':
                expected = reference.two_resource_optimum(case['model'], work)
            elif kind == 'encoding':
                expected = reference.encoded_budget_fifth(case['model'], case['denominator'], work)
            elif kind == 'model_error':
                expected = reference.margin_readback(case['model'], case['actual'], work)
                if not expected['robust_resource_pass'] or not expected['positive_robust_improvement']:
                    raise RuntimeError('frozen margin control failed its sufficient-condition design')
            elif kind == 'window':
                expected = reference.finite_window(case['model'], case['decisions'],
                                                    [work.q(x) for x in case['initial']], work)
                target = observed['window']
            elif kind == 'cycle':
                full = reference.return_cycle_optimum(case['model'], work)
                expected = {key: full[key] for key in ('status', 'objective', 'x')}
                result['closed_form_details'] = full
            elif kind == 'one_state':
                full = reference.one_state_control(case['model'], work)
                expected = {key: full[key] for key in ('status', 'objective') if key in full}
                result['closed_form_details'] = full
            else:
                raise RuntimeError('unrecognized frozen reference case')
            result['oracle_kind'] = 'independent_closed_formula'
            result['expected'] = expected
            compare_subset(json_value(target), json_value(expected), case['id'], checks)
        work.tick('reference_case_finished')
        result['status'] = 'passed'
    except Exception as error:
        result['status'] = 'failed'
        result['error'] = error_record(error)
        if expected is not None:
            result['expected'] = expected
    finally:
        result['checks'] = checks
        result['work'] = work.snapshot()
        result['timing'] = timing_delta(start, before)
    return result


def aggregate(records, field):
    counts = {}
    for record in records:
        for name, count in record[field]['operations'].items():
            counts[name] = counts.get(name, 0) + count
    return {'attempted': sum(row[field]['attempted'] for row in records),
            'completed': sum(row[field]['completed'] for row in records),
            'operations': dict(sorted(counts.items())),
            'hardware_instructions': None, 'GCD_internal_work_counted': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--pins', required=True)
    args = parser.parse_args()
    if sys.flags.isolated != 1:
        raise RuntimeError('the reviewed driver requires Python isolated mode (-I)')
    source_dir = Path(__file__).resolve().parent
    start_ns, before_usage, start_wall = time.monotonic_ns(), usage(), time.monotonic()
    source_before = sources_now(source_dir)
    pins_data = Path(args.pins).read_bytes()
    if len(pins_data) > 32768:
        raise RuntimeError('bounded source pin document required')
    pins = json.loads(pins_data)
    if set(pins) != {'schema', 'files'} or pins['schema'] != 'occupancy-source-pins-v1':
        raise RuntimeError('source pin schema')
    if pins['files'] != source_before:
        raise RuntimeError('the complete six-source identity does not match the frozen pins')
    protocol = json.loads((source_dir / 'PROTOCOL.json').read_bytes())
    if protocol.get('status') != 'FROZEN_FOR_SINGLE_REVIEWED_EXECUTION':
        raise RuntimeError('candidate remains source-only; no scientific evaluation authorized')
    if protocol.get('maximum_execution_attempts') != 1:
        raise RuntimeError('single-execution protocol is mandatory')
    limits = protocol['limits']
    if limits != {'cooperative_study_wall_seconds': 20, 'per_case_wall_seconds': 5,
                  'work_per_primary_case': 250000, 'work_per_reference_case': 250000,
                  'intermediate_rational_bits': 4096, 'total_json_bytes': 16777216,
                  'single_json_bytes': 4194304, 'emergency_reserve_bytes': 131072}:
        raise RuntimeError('reviewed finite resource profile changed')
    required_limits = ((resource.RLIMIT_CPU, 20, 25),
                       (resource.RLIMIT_AS, 536870912, 536870912),
                       (resource.RLIMIT_FSIZE, 4194304, 4194304))
    for kind, allowed_soft, allowed_hard in required_limits:
        soft, hard = resource.getrlimit(kind)
        if soft <= 0 or hard <= 0 or soft > allowed_soft or hard > allowed_hard:
            raise RuntimeError('external EXECUTE hard resource limits are not installed')
    study_deadline = start_wall + limits['cooperative_study_wall_seconds']
    store = OutputStore(Path(args.output).resolve(), limits['total_json_bytes'], limits['single_json_bytes'])
    primary, reference_records, primary_files = [], [], []
    phase, complete, failure, source_after = 'initialization', False, None, None
    try:
        store.write('START.json', {
            'schema': 'occupancy-run-start-v1', 'source_before': source_before,
            'pins_file_sha256': sha(pins_data), 'pid': os.getpid(),
            'utc_epoch_ns': time.time_ns(), 'monotonic_ns': start_ns,
            'python': sys.version, 'executable': sys.executable, 'isolated': sys.flags.isolated,
            'resource_before': before_usage, 'false_flags': FALSE_FLAGS,
            'retry_permitted': False, 'reference_imported': False,
            'rlimits_observed': {
                'CPU': list(resource.getrlimit(resource.RLIMIT_CPU)),
                'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
                'FSIZE': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            },
            'hard_limits_enforcement_owner': 'external reviewed EXECUTE wrapper',
        })
        cases = make_cases()
        frozen_cases_file = store.write('FROZEN_CASES.json', cases)
        arithmetic = load_module('rational_work', source_dir / 'rational_work.py')
        core = load_module('occupancy_solver', source_dir / 'occupancy_solver.py')
        phase = 'primary'
        for case in cases:
            if time.monotonic() >= study_deadline:
                raise RuntimeError('original study deadline before next primary case')
            record = primary_case(case, core, arithmetic, study_deadline)
            primary.append(record)
            item = store.write('PRIMARY_' + case['id'] + '.json', record)
            primary_files.append(item)
            # First preserve the complete observed outcome, then judge it.
            primary_contract(case, record)
            if time.monotonic() >= study_deadline:
                raise RuntimeError('original study deadline after preserved primary case')
        seal = store.write('PRIMARY_COMPLETE.json', {
            'schema': 'occupancy-primary-seal-v1', 'cases': len(primary),
            'files': primary_files, 'frozen_cases': frozen_cases_file,
            'all_case_contracts_checked': True, 'reference_imported': False,
            'source_identity': source_before, 'false_flags': FALSE_FLAGS,
        })
        store.read_exact(seal)
        cases_read = store.read_exact(frozen_cases_file)
        primary_read = [store.read_exact(item) for item in primary_files]
        if cases_read != cases or len(primary_read) != 31 or sources_now(source_dir) != source_before:
            raise RuntimeError('sealed primary or source changed before reference')
        if 'analytic_reference' in sys.modules:
            raise RuntimeError('independent oracle imported before the primary seal')
        reference = load_module('analytic_reference', source_dir / 'analytic_reference.py')
        phase = 'reference'
        for case, primary_record in zip(cases_read, primary_read):
            if time.monotonic() >= study_deadline:
                raise RuntimeError('original study deadline before reference case')
            observed = reference_case(case, primary_record, reference, study_deadline)
            reference_records.append(observed)
            store.write('REFERENCE_' + case['id'] + '.json', observed)
            if observed['status'] != 'passed':
                raise RuntimeError('independent reference failed in ' + case['id'])
        source_after = sources_now(source_dir)
        if source_after != source_before:
            raise RuntimeError('source changed during study')
        # Recheck the sealed input/primary bytes after the oracle as well.
        store.read_exact(frozen_cases_file)
        for item in primary_files:
            store.read_exact(item)
        if time.monotonic() >= study_deadline:
            raise RuntimeError('original study deadline at final acceptance')
        api_totals = {}
        for row in primary:
            for name, count in row['explicit_api_calls_attempted'].items():
                api_totals[name] = api_totals.get(name, 0) + count
        results = {
            'schema': 'finite-occupancy-study-results-v1', 'status': 'computed_pending_final_receipt',
            'final_acceptance_file': 'EXECUTION_RECEIPT.json',
            'designed_cases': len(cases), 'primary_records': len(primary),
            'reference_records': len(reference_records),
            'independent_numerical_cases': sum(row['oracle_kind'] == 'independent_closed_formula'
                                             for row in reference_records),
            'contract_only_cases': sum(row['oracle_kind'] != 'independent_closed_formula'
                                      for row in reference_records),
            'primary_outcomes': {
                status: sum(row['outcome']['status'] == status for row in primary)
                for status in sorted({row['outcome']['status'] for row in primary})},
            'checks': sum(len(row['checks']) for row in reference_records),
            'passed_checks': sum(check['passed'] for row in reference_records for check in row['checks']),
            'primary_work': aggregate(primary, 'work'),
            'explicit_primary_api_attempts': dict(sorted(api_totals.items())),
            'reference_work': aggregate(reference_records, 'work'),
            'primary_seal': seal, 'source_before': source_before, 'source_after': source_after,
            'timing_through_results_assembly': timing_delta(start_ns, before_usage),
            'false_flags': FALSE_FLAGS,
            'scope': 'exact finite synthetic SMDP controls; no scientific result borrowed from prior experiments',
        }
        store.write('RESULTS.json', results)
        if time.monotonic() >= study_deadline:
            raise RuntimeError('original study deadline after RESULTS preservation')
        complete, phase = True, 'completed'
    except BaseException as error:
        failure = error_record(error)
        try:
            source_after = sources_now(source_dir)
        except Exception as source_error:
            source_after = {'read_error': error_record(source_error)}
        try:
            store.write('FAILURE.json', {
                'schema': 'occupancy-study-failure-v1', 'phase': phase,
                'error': failure, 'primary_records_preserved': len(primary_files),
                'reference_records_observed': len(reference_records),
                'originals': list(store.files), 'source_before': source_before,
                'source_after': source_after, 'false_flags': FALSE_FLAGS,
                'retry_attempted': False, 'complete': False,
            }, emergency=True)
        except Exception as preservation_error:
            print(json.dumps({'failure_record_write_error': error_record(preservation_error),
                              'original_failure': failure}, ensure_ascii=False), file=sys.stderr)
    finally:
        receipt = {'schema': 'occupancy-execution-receipt-v1', 'complete': complete,
                   'phase': phase, 'error': failure, 'source_before': source_before,
                   'source_after': source_after, 'timing': timing_delta(start_ns, before_usage),
                   'original_files_before_this_receipt': list(store.files),
                   'original_json_bytes_before_this_receipt': store.total,
                   'false_flags': FALSE_FLAGS, 'maximum_execution_attempts': 1,
                   'actual_attempt_in_this_exclusive_directory': 1,
                   'global_duplicate_execution_prevented': False}
        receipt['timing_scope'] = 'driver entry through receipt preparation; outer process receipt must include final I/O and process termination'
        try:
            store.write('EXECUTION_RECEIPT.json', receipt, emergency=True)
        except Exception as preservation_error:
            complete = False
            print(json.dumps({'receipt_write_error': error_record(preservation_error)}, ensure_ascii=False),
                  file=sys.stderr)
    return 0 if complete else 1


if __name__ == '__main__':
    raise SystemExit(main())
