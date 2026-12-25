"""Qualify retained HIA native arithmetic against the frozen integer reference.

No fitting, formal E, adoption or production-owner claim is performed here.
The caller supplies the actual emitted symbol map and shared-library path.
"""
import argparse
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

import numpy as np

ARITIES = {"moment_valid": 3, "moment_first_mean": 5, "moment_first_second": 5,
           "moment_latest_mean": 4, "moment_latest_second": 4,
           "slot_loss": 5, "total_risk": 3, "select_action": 3}
REFERENCE_SHA256 = "9c6da4abf7b4c99a2374e79a89b68313e7816bf9d9a47077053d91298a1b6444"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')


class Native:
    def __init__(self, library, symbols):
        self.library = ctypes.CDLL(str(Path(library).resolve()))
        self.functions = {}
        self.calls = dict.fromkeys(ARITIES, 0)
        if set(symbols) != set(ARITIES):
            raise ValueError('exact eight-export symbol map required')
        for name, arity in ARITIES.items():
            function = getattr(self.library, symbols[name])
            function.argtypes = [ctypes.c_int64] * arity
            function.restype = ctypes.c_int64
            self.functions[name] = function

    def call(self, name, *args):
        if len(args) != ARITIES[name] or any(not -(1 << 63) <= int(a) < (1 << 63) for a in args):
            raise ValueError('i64 scalar ABI arguments required')
        self.calls[name] += 1
        return int(self.functions[name](*map(int, args)))

    def moments(self, state, probability, payload):
        output = np.empty_like(state)
        for row, (old, p, code) in enumerate(zip(state, probability, payload)):
            h, w = p[:2]
            for slot in range(2):
                output[row, slot, 0] = self.call('moment_valid', old[slot, 0], h, w)
            for component, suffix in ((1, 'mean'), (2, 'second')):
                output[row, 0, component] = self.call('moment_first_' + suffix, old[0, 0], old[0, component], h, w, code)
                output[row, 1, component] = self.call('moment_latest_' + suffix, old[1, component], h, w, code)
        return output

    def risks(self, state, candidates, flags, calls):
        output = np.empty((len(state), 3), dtype=np.int64)
        selected = np.empty(len(state), dtype=np.int64)
        for row in range(len(state)):
            for action in range(3):
                losses = []
                for slot in range(2):
                    losses.append(self.call('slot_loss', *state[row, slot], candidates[row, action, slot], flags[row, action, slot]))
                output[row, action] = self.call('total_risk', *losses, calls[row, action])
            selected[row] = self.call('select_action', *output[row])
        return output, selected


def reference_module(path):
    if digest(path) != REFERENCE_SHA256:
        raise ValueError('frozen integer reference changed')
    spec = importlib.util.spec_from_file_location('frozen_state_risk', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def guard_cases():
    q = 1 << 24
    return [
        ('moment_valid', [-1, q, 0]),
        ('moment_valid', [0, q, 1]),
        ('moment_first_mean', [0, 0, 0, q, 2049]),
        ('moment_first_mean', [0, -2 * q - 1, 0, q, 0]),
        ('moment_first_second', [0, -1, 0, q, 0]),
        ('moment_latest_mean', [0, 0, q, -2049]),
        ('moment_latest_second', [-1, 0, q, 0]),
        ('slot_loss', [0, 0, 0, 0, 2]),
        ('total_risk', [0, 0, 6]),
        ('select_action', [4 * q + 1, 0, 0]),
    ]


def run(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    native = Native(args.library, json.loads(Path(args.symbols).read_text()))
    reference = reference_module(args.reference)
    report = {'schema': 'hepta.state-risk.native-qualification.v1', 'status': 'running',
              'library_sha256': digest(args.library), 'symbols_sha256': digest(args.symbols),
              'core_sha256': digest(args.core), 'reference_sha256': REFERENCE_SHA256,
              'qualifier_sha256': digest(__file__), 'python': sys.version, 'numpy': np.__version__, 'scientific_E_runs': 0,
              'production_owner': False, 'new_fits': 0, 'formal_signed_native_refinement': False,
              'qualification_seed': 970023, 'sequences': 32, 'horizon': 512}
    save_json(output / 'START.json', report)
    arrays = {'probabilities': [], 'payloads': [], 'native_moments': [],
              'reference_moments': [], 'native_risks': [], 'reference_risks': [],
              'native_actions': [], 'reference_actions': []}
    try:
        rng, q = np.random.default_rng(970023), 1 << 24
        batch, horizon = 32, 512
        state = np.zeros((batch, 2, 3), dtype=np.int64)
        values, valid = np.zeros((batch, 2), dtype=np.int64), np.zeros((batch, 2), dtype=bool)
        projected_memory_calls = 0
        for t in range(horizon):
            probabilities = reference.quantize_probability(rng.dirichlet([3., 1., .2], size=batch))
            probabilities[0] = [q, 0, 0] if t else [0, q, 0]
            probabilities[1] = [q - 1, 1, 0]
            payloads = rng.integers(-2048, 2049, size=batch)
            payloads[:3] = [-2048, 2048, 0]
            exact = reference.moment_step_q24(state, probabilities, payloads)
            observed = native.moments(state, probabilities, payloads)
            candidates, flags, calls = reference.action_views(values, valid, payloads)
            expected_risk = reference.risk_scores_q24(exact, values, valid, payloads)
            observed_risk, actions = native.risks(observed, candidates, flags, calls)
            expected_actions = expected_risk.argmin(axis=1)
            for key, value in [('probabilities', probabilities), ('payloads', payloads),
                               ('native_moments', observed), ('reference_moments', exact),
                               ('native_risks', observed_risk), ('reference_risks', expected_risk),
                               ('native_actions', actions), ('reference_actions', expected_actions)]:
                arrays[key].append(value.copy())
            if not (np.array_equal(observed, exact) and np.array_equal(observed_risk, expected_risk)
                    and np.array_equal(actions, expected_actions)):
                raise AssertionError(f'actual native mismatch at step {t}')
            state = observed
            values, valid = candidates[np.arange(batch), actions], flags[np.arange(batch), actions]
            projected_memory_calls += int(calls[np.arange(batch), actions].sum())
        # Tie order is a real native behavior, independent of the random inputs.
        tie_cases = [([0, 0, 0], 0), ([1, 0, 0], 1), ([0, 1, 0], 0), ([1, 1, 0], 2)]
        for scores, expected in tie_cases:
            if native.call('select_action', *scores) != expected:
                raise AssertionError('native action tie order')
        report['guard_results'] = []
        for name, values in guard_cases():
            command = [sys.executable, str(Path(__file__).resolve()), '--library', str(Path(args.library).resolve()),
                       '--symbols', str(Path(args.symbols).resolve()), '--guard', json.dumps([name, values])]
            result = subprocess.run(command, capture_output=True, text=True, timeout=15)
            report['guard_results'].append({'function': name, 'arguments': values,
                                            'exit_code': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
            if result.returncode != -signal.SIGABRT:
                raise AssertionError(f'expected native bounds abort: {name}')
        report.update(status='passed', exact_moment_components=batch * horizon * 6,
                      exact_action_risks=batch * horizon * 3, exact_actions=batch * horizon,
                      tie_cases=len(tie_cases), projected_mem_calls=projected_memory_calls)
    except Exception as error:
        report.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
    finally:
        np.savez_compressed(output / 'RAW.npz', **{k: np.asarray(v) for k, v in arrays.items()})
        report.update(actual_successful_process_calls=native.calls,
                      actual_main_process_native_calls=sum(native.calls.values()),
                      native_guard_subprocesses=len(report.get('guard_results', [])),
                      wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu,
                      max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      raw_sha256=digest(output / 'RAW.npz'))
        save_json(output / 'RESULT.json', report)
    print(json.dumps(report, sort_keys=True))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--library', required=True)
    parser.add_argument('--symbols', required=True)
    parser.add_argument('--reference')
    parser.add_argument('--core')
    parser.add_argument('--output')
    parser.add_argument('--guard')
    options = parser.parse_args()
    if options.guard:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        function_name, arguments = json.loads(options.guard)
        worker = Native(options.library, json.loads(Path(options.symbols).read_text()))
        worker.call(function_name, *arguments)
        raise SystemExit('native guard unexpectedly returned')
    if not all([options.reference, options.core, options.output]):
        parser.error('reference, core and a new output directory are required')
    raise SystemExit(run(options))
