"""One frozen replay of the official CoreWSP churn round-02 fixture.
Preparation never imports this module. Run only after protocol/profile approval.
Upstream numerical code is unmodified; wrappers record calls and returned bytes.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

CPU_LIMIT = 10
GUARD_SECONDS = 20
ADDRESS_SPACE = 2 << 30
OUTPUT_CAP = 2 << 20
FILE_CAP = 512 << 10
FINAL_RESERVE = 96 << 10
MAX_FILES = 128
THREAD_ENV = {
    'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
    'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1',
    'VECLIB_MAXIMUM_THREADS': '1', 'BLIS_NUM_THREADS': '1',
}
COUNTS = {
    'evaluate_call_intents': 0, 'evaluate_returned': 0,
    'contract_static_check_call_intents': 0, 'contract_static_check_returned': 0,
    'contract_static_check_completed': 0,
    'load_task_call_intents': 0, 'load_task_returned': 0,
    'run_build_call_intents': 0, 'run_build_returned': 0,
    'build_call_intents': 0, 'build_returned': 0,
    'forward_call_intents': 0, 'forward_returned': 0,
    'auc_call_intents': 0, 'auc_returned': 0,
    'preprocess_step_call_intents': 0, 'preprocess_step_returned': 0,
    'contract_static_checks': 0,
    'load_task_attempts': 0, 'load_task_completed': 0,
    'build_attempts': 0, 'build_completed': 0, 'build_rows_at_call_intent': 0,
    'forward_attempts': 0, 'forward_completed': 0, 'forward_rows_at_call_intent': 0,
    'auc_attempts': 0, 'auc_completed': 0, 'auc_rows_at_call_intent': 0,
    'preprocess_step_attempts': 0, 'preprocess_step_completed': 0,
    'preprocess_row_steps_at_call_intent': 0,
    'nominal_dense_matmul_calls_at_call_intent': 0,
    'nominal_dense_products_at_call_intent': 0,
    'optimizer_steps': 0, 'external_agent_calls': 0,
    'new_test_rows': 0, 'new_worlds': 0,
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def jb(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def fail_alarm(_signum, _frame):
    raise TimeoutError('fixed 20-second Python guard expired')


class Output:
    """All event files use this bounded writer; no aggregate filesystem quota claimed."""
    def __init__(self, root):
        self.root = root
        root.mkdir(parents=False, exist_ok=False)
        self.total = 0
        self.records = {}
        self.ledger = bytearray()

    def write(self, name, data, final=False):
        assert name not in self.records
        assert isinstance(data, bytes) and len(data) <= FILE_CAP
        assert len(self.records) < MAX_FILES
        cap = OUTPUT_CAP if final else OUTPUT_CAP - FINAL_RESERVE
        assert self.total + len(data) <= cap
        path = self.root / name
        assert path.parent == self.root
        # Charge before opening; an interrupted/failed write is not refunded.
        self.total += len(data)
        with path.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        self.records[name] = {'bytes': len(data), 'sha256': sha(data)}
        return self.records[name]

    def json(self, name, obj, final=False):
        return self.write(name, jb(obj), final=final)

    def event(self, obj):
        data = (json.dumps(obj, sort_keys=True, allow_nan=False) + '\n').encode()
        assert len(self.ledger) + len(data) <= 64 << 10
        assert self.total + len(data) <= OUTPUT_CAP - FINAL_RESERVE
        self.total += len(data)
        with (self.root / 'CALL_LEDGER.jsonl').open('ab') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        self.ledger.extend(data)

    def finish_ledger(self):
        if self.ledger:
            self.records['CALL_LEDGER.jsonl'] = {'bytes': len(self.ledger),
                                               'sha256': sha(bytes(self.ledger))}


def verify_inputs(root, manifest, protocol):
    assert len(manifest['files']) == protocol['input_files']
    assert sum(x['bytes'] for x in manifest['files']) == protocol['input_bytes']
    seen = set()
    for record in manifest['files']:
        name = record['path']
        rel = Path(name)
        assert not rel.is_absolute() and '..' not in rel.parts and name not in seen
        seen.add(name)
        path = root / rel
        assert path.resolve().is_relative_to(root.resolve())
        assert stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == record['bytes'] and sha(data) == record['sha256'], name
    return seen


def package_metadata():
    ans = {}
    for name in ('numpy', 'pandas', 'scipy', 'pyarrow'):
        try:
            d = importlib.metadata.distribution(name)
            ans[name] = {'version': d.version, 'location': str(d.locate_file('')),
                         'metadata_sha256': sha((d.read_text('METADATA') or '').encode()),
                         'record_sha256': sha((d.read_text('RECORD') or '').encode())}
        except importlib.metadata.PackageNotFoundError:
            ans[name] = None
    return ans


def save_archive(actual, archive_name):
    # Extra transport bytes are also charged to the same 2 MiB output allowance.
    assert archive_name == 'CORETAB_REPLAY_OUTPUTS.zip'
    assert len(actual) + 2 <= MAX_FILES and sum(map(len, actual.values())) <= OUTPUT_CAP
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_STORED) as z:
        for name, data in sorted(actual.items()):
            assert Path(name).name == name and len(data) <= FILE_CAP
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 21, 0, 0, 0))
            info.external_attr = 0o600 << 16
            z.writestr(info, data)
    payload = buf.getvalue()
    assert len(payload) <= FILE_CAP
    assert len(payload) + sum(map(len, actual.values())) + 4096 <= OUTPUT_CAP
    with Path(archive_name).open('xb') as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    assert Path(archive_name).read_bytes() == payload
    fd = os.open(Path.cwd(), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'name': archive_name, 'bytes': len(payload), 'sha256': sha(payload),
            'files': len(actual), 'uncompressed_bytes': sum(map(len, actual.values())),
            'output_bytes_including_transport_copy': len(payload) + sum(map(len, actual.values())),
            'bootstrap_receipt_extra_copy_reserved_bytes': 4096,
            'extra_transport_copy_not_a_second_scientific_application': True}


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT, CPU_LIMIT))
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.signal(signal.SIGALRM, fail_alarm)
    signal.alarm(GUARD_SECONDS)
    guard_start = time.monotonic_ns()
    cpu_start = time.process_time_ns()
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.umask(0o077)
    sys.dont_write_bytecode = True
    out = None
    protocol = None
    scientific_started = False
    completed_entrypoint = False
    passed = False
    error = None
    stage = 'PROTOCOL_BINDING'
    reference = None
    try:
        assert len(sys.argv) == 3, 'run_fixture_once.py PROTOCOL.json EXPECTED_SHA256'
        protocol_path = Path(sys.argv[1])
        raw = protocol_path.read_bytes()
        assert sha(raw) == sys.argv[2]
        protocol = json.loads(raw)
        assert protocol['status'] == 'FROZEN_APPROVED_ONCE'
        assert protocol['route']['qualified'] is True
        assert protocol['reference_mode'] in ('OFFICIAL_PINNED', 'OFFICIAL_COMPATIBLE')
        assert sha(Path(__file__).read_bytes()) == protocol['source_sha256']
        assert protocol['resource_contract'] == {
            'process_cpu_hard_seconds': 10, 'python_guard_seconds': 20,
            'supervisor_seconds': 30, 'address_space_bytes': 2 << 30,
            'supervisor_memory_max_bytes': None, 'single_file_bytes': 512 << 10,
            'aggregate_output_bytes': 2 << 20, 'final_reserved_bytes': 96 << 10,
            'maximum_output_files': 128, 'file_descriptors': 64,
            'single_cpu': True, 'nice': 15,
        }
        output_root = Path(protocol['output_directory'])
        assert output_root.is_absolute() and output_root.parent.is_dir()
        out = Output(output_root)
        out.json('PROTOCOL_USED.json', protocol)
        assert os.getpriority(os.PRIO_PROCESS, 0) == 15
        boot_raw = (protocol_path.parent / 'BOOTSTRAP_RECEIPT.json').read_bytes()
        boot = json.loads(boot_raw)
        assert boot['schema'] == 'hepta.coretab.cloud-bootstrap.v1'
        assert boot['same_process_exec'] is True and boot['PID'] == os.getpid()
        assert boot['protocol_sha256'] == sha(raw)
        assert boot['source_sha256'] == protocol['source_sha256']
        assert boot['input_manifest_sha256'] == protocol['input_manifest_sha256']
        out.write('BOOTSTRAP_RECEIPT.json', boot_raw)
        for name, value in THREAD_ENV.items():
            assert os.environ.get(name) == value, (name, os.environ.get(name))
        input_root = Path(protocol['input_directory'])
        manifest_raw = (input_root / 'INPUT_MANIFEST.json').read_bytes()
        assert sha(manifest_raw) == protocol['input_manifest_sha256']
        manifest = json.loads(manifest_raw)
        seen = verify_inputs(input_root, manifest, protocol)
        assert {'source/corewsp/__init__.py', 'source/corewsp/network.py',
                'source/corewsp/rounds.py', 'source/corewsp/contract.py',
                'fixture/program.py', 'fixture/X.parquet', 'fixture/y.npy',
                'fixture/folds.npy', 'fixture/meta.json', 'fixture/summary.json',
                'fixture/network.npz'}.issubset(seen)
        out.json('INPUT_BINDING.json', {'manifest_sha256': sha(manifest_raw),
                                      'files': len(seen), 'bytes': protocol['input_bytes']})
        stage = 'ENVIRONMENT_QUALIFICATION'
        meta = package_metadata()
        profile = {'python': sys.version, 'python_version': platform.python_version(),
                   'executable': sys.executable, 'machine': platform.machine(),
                   'byteorder': sys.byteorder, 'affinity': sorted(os.sched_getaffinity(0)),
                   'packages': meta, 'thread_environment': THREAD_ENV,
                   'reference_mode': protocol['reference_mode'],
                   'python_isolated_flag': sys.flags.isolated,
                   'python_dont_write_bytecode': sys.dont_write_bytecode}
        assert sys.flags.isolated == 1 and sys.dont_write_bytecode is True
        out.json('PROFILE_BEFORE_IMPORT.json', profile)
        expected = protocol['numeric_profile']
        assert profile['python_version'] == expected['python_version']
        assert profile['machine'] == expected['machine'] == 'x86_64'
        assert profile['byteorder'] == 'little'
        assert {k: v['version'] if v else None for k, v in meta.items()} == expected['packages']
        assert meta == expected['package_records']
        assert str(Path(sys.executable).resolve()) == expected['executable_realpath']
        if protocol['reference_mode'] == 'OFFICIAL_PINNED':
            assert expected['python_version'] == '3.13.12'
            assert expected['packages'] == {'numpy': '2.5.4', 'pandas': '3.1.1',
                                            'scipy': '1.18.1', 'pyarrow': '26.0.1'}
        import numpy as np
        import pandas as pd
        import scipy
        import pyarrow as pa
        pa.set_cpu_count(1)
        pa.set_io_thread_count(1)
        assert {'numpy': np.__version__, 'pandas': pd.__version__,
                'scipy': scipy.__version__, 'pyarrow': pa.__version__} == expected['packages']
        profile['numpy_configuration'] = np.__config__.show(mode='dicts')
        profile['pyarrow_cpu_count'] = pa.cpu_count()
        profile['pyarrow_io_thread_count'] = pa.io_thread_count()
        out.json('NUMERIC_PROFILE.json', profile)
        sys.path.insert(0, str(input_root / 'source'))
        import corewsp
        from corewsp import rounds
        from corewsp import network
        from corewsp import contract
        for mod, rel in ((corewsp, 'source/corewsp/__init__.py'),
                         (rounds, 'source/corewsp/rounds.py'),
                         (network, 'source/corewsp/network.py'),
                         (contract, 'source/corewsp/contract.py')):
            assert Path(mod.__file__).resolve() == (input_root / rel).resolve()
        assert not ({n.split('.')[0] for n in sys.modules} & contract.BLOCKED)
        fixture = input_root / 'fixture'
        author = json.loads((fixture / 'summary.json').read_bytes())
        stored = network.from_npz(fixture / 'network.npz')
        for layer in stored['layers']:
            assert layer['W'].dtype == np.dtype('float64')
            assert layer['b'].dtype == np.dtype('float64')
        assert author['round'] == 2 and author['task'] == 'churn_split4'
        assert author['network'] == {'input_width': 9, 'hidden_widths': [3],
                                    'depth': 2, 'params': 34, 'nonzero': 19, 'pre_values': 34}
        originals = (rounds.load_task, rounds.run_build, network.forward,
                     rounds.auc, network.apply_step, contract.static_check)
        loaded = {}
        build_records = []

        def save_network(net, label):
            rec = {'pre': net['pre'], 'layers': []}
            for i, layer in enumerate(net['layers']):
                lr = {}
                for key in ('W', 'b'):
                    array = np.asarray(layer[key])
                    assert array.dtype == np.dtype('float64')
                    payload = np.ascontiguousarray(array, dtype='<f8').tobytes()
                    name = f'{label}_L{i}_{key}.f64le'
                    lr[key] = {'shape': list(array.shape), 'dtype': '<f8',
                               'file': name, **out.write(name, payload)}
                rec['layers'].append(lr)
            out.json(label + '_NETWORK.json', rec)
            return rec

        def load_task(task_dir):
            COUNTS['load_task_attempts'] += 1
            assert COUNTS['load_task_attempts'] == 1
            COUNTS['load_task_call_intents'] += 1
            x, y, folds, task_meta = originals[0](task_dir)
            COUNTS['load_task_returned'] += 1
            assert str(task_dir) == str(fixture)
            assert len(x) == len(y) == len(folds) == task_meta['n_rows'] == 3333
            assert task_meta['n_folds'] == 5 and task_meta['name'] == 'churn_split4'
            assert np.array_equal(np.unique(folds), np.arange(5))
            assert np.isin(y, (0, 1)).all() and y.ndim == folds.ndim == 1
            loaded.update(y=y, folds=folds, fold_ids=[int(k) for k in np.unique(folds)])
            out.json('ACTUAL_INPUT_LAYOUT.json', {
                'n_rows': len(y), 'columns': list(x.columns),
                'dtypes': {c: str(x[c].dtype) for c in x.columns},
                'folds': [{'fold': k, 'rows': int(np.count_nonzero(folds == k)),
                           'positive': int(y[folds == k].sum())} for k in loaded['fold_ids']],
                'labels_previously_exposed': True, 'formal_test_rows': 0})
            COUNTS['load_task_completed'] += 1
            return x, y, folds, task_meta

        def run_build(build, x, y):
            index = COUNTS['build_attempts']
            assert index < 6
            COUNTS['build_attempts'] += 1
            out.event({'kind': 'build_enter', 'ordinal': index, 'rows': len(y)})
            def original_program_call(copied_x, copied_y):
                COUNTS['build_call_intents'] += 1
                COUNTS['build_rows_at_call_intent'] += len(copied_y)
                value = build(copied_x, copied_y)
                COUNTS['build_returned'] += 1
                return value
            COUNTS['run_build_call_intents'] += 1
            net, size, secs = originals[1](original_program_call, x, y)
            COUNTS['run_build_returned'] += 1
            assert size['input_width'] == 9 and size['hidden_widths'] == [3]
            assert size['depth'] == 2 and size['params'] == 34
            rec = save_network(net, f'BUILD_{index}')
            build_records.append({'ordinal': index, 'rows': len(y), 'size': size,
                                  'upstream_build_seconds': secs, 'saved': rec})
            out.event({'kind': 'build_return', 'ordinal': index, 'rows': len(y),
                       'upstream_build_seconds': secs})
            COUNTS['build_completed'] += 1
            return net, size, secs

        def forward(net, x, return_hidden=False):
            index = COUNTS['forward_attempts']
            assert index < 5 and return_hidden is False
            COUNTS['forward_attempts'] += 1
            out.event({'kind': 'forward_pre_call', 'ordinal': index, 'rows': len(x)})
            COUNTS['forward_call_intents'] += 1
            COUNTS['forward_rows_at_call_intent'] += len(x)
            COUNTS['nominal_dense_matmul_calls_at_call_intent'] += len(net['layers'])
            COUNTS['nominal_dense_products_at_call_intent'] += len(x) * sum(int(l['W'].size) for l in net['layers'])
            s = originals[2](net, x, return_hidden=False)
            COUNTS['forward_returned'] += 1
            assert np.asarray(s).shape == (len(x),) and np.isfinite(s).all()
            out.write(f'FOLD_{index}_LOGITS.f64le', np.ascontiguousarray(s, dtype='<f8').tobytes())
            out.event({'kind': 'forward_return', 'ordinal': index, 'rows': len(x)})
            COUNTS['forward_completed'] += 1
            return s

        def auc(y, s):
            COUNTS['auc_attempts'] += 1
            assert COUNTS['auc_attempts'] <= 6
            COUNTS['auc_call_intents'] += 1
            COUNTS['auc_rows_at_call_intent'] += len(y)
            value = originals[3](y, s)
            COUNTS['auc_returned'] += 1
            COUNTS['auc_completed'] += 1
            return value

        def apply_step(s, x):
            COUNTS['preprocess_step_attempts'] += 1
            assert COUNTS['preprocess_step_attempts'] <= 45
            COUNTS['preprocess_step_call_intents'] += 1
            COUNTS['preprocess_row_steps_at_call_intent'] += len(x)
            value = originals[4](s, x)
            COUNTS['preprocess_step_returned'] += 1
            COUNTS['preprocess_step_completed'] += 1
            return value

        def static_check(source):
            COUNTS['contract_static_checks'] += 1
            assert COUNTS['contract_static_checks'] == 1
            COUNTS['contract_static_check_call_intents'] += 1
            errors = originals[5](source)
            COUNTS['contract_static_check_returned'] += 1
            out.json('UPSTREAM_STATIC_CHECK.json', {'errors': errors,
                     'is_complete_no_fitting_proof': False})
            COUNTS['contract_static_check_completed'] += 1
            return errors

        rounds.load_task, rounds.run_build = load_task, run_build
        contract.static_check = static_check
        network.forward, rounds.auc, network.apply_step = forward, auc, apply_step
        stage = 'OFFICIAL_SINGLE_EVALUATE'
        out.event({'kind': 'evaluate_pre_call', 'entrypoint': protocol['entrypoint'], 'full': True})
        try:
            COUNTS['evaluate_call_intents'] += 1
            scientific_started = True
            result, oof, net = rounds.evaluate(fixture / 'program.py', fixture, full=True)
            COUNTS['evaluate_returned'] += 1
            completed_entrypoint = True
        finally:
            (rounds.load_task, rounds.run_build, network.forward, rounds.auc,
             network.apply_step, contract.static_check) = originals
        out.event({'kind': 'evaluate_return'})
        stage = 'SAVED_RESULT_COMPARISON'
        out.json('OFFICIAL_EVALUATE_RESULT.json', result)
        out.json('BUILD_RECORDS.json', build_records)
        out.write('OOF_LOGITS.f64le', np.ascontiguousarray(oof, dtype='<f8').tobytes())
        assert len(oof) == 3333
        assert COUNTS == protocol['expected_success_counts']
        # Compare only saved author outputs; no additional network application.
        pre_equal = net['pre'] == stored['pre']
        pre_json_equal = jb(net['pre']) == jb(stored['pre'])
        def official_compatible_array(got, want):
            try:
                np.testing.assert_allclose(got, want, rtol=1e-9)
            except AssertionError:
                return False
            return True

        layer_results = []
        for i, (a, b) in enumerate(zip(net['layers'], stored['layers'])):
            for key in ('W', 'b'):
                got, want = np.asarray(a[key]), np.asarray(b[key])
                assert got.shape == want.shape
                got_words = np.ascontiguousarray(got, dtype='<f8').view('<u8')
                want_words = np.ascontiguousarray(want, dtype='<f8').view('<u8')
                layer_results.append({'layer': i, 'key': key, 'shape': list(got.shape),
                    'array_equal': bool(np.array_equal(got, want)),
                    'word_difference_count': int(np.count_nonzero(got_words != want_words)),
                    'maximum_absolute_difference': float(np.max(np.abs(got - want))),
                    'official_compatible_assert_allclose_rtol_1e_9':
                        official_compatible_array(got, want)})
        equal_network = result['network'] == author['network']
        equal_layers = len(net['layers']) == len(stored['layers'])
        equal_cv = result['cv_auc'] == author['cv_auc']
        equal_folds = result['fold_auc'] == author['fold_auc']
        equal_flags = result['flags'] == author['flags']
        exact_test = bool(result['ok'] is True and equal_layers and pre_equal and equal_cv
                          and equal_folds and equal_network and equal_flags
                          and all(r['array_equal'] for r in layer_results))
        compatible_test = bool(result['ok'] is True and equal_layers and equal_network
                               and abs(result['cv_auc'] - author['cv_auc']) <= 1e-9
                               and all(r['official_compatible_assert_allclose_rtol_1e_9'] for r in layer_results))
        reference = {'mode_chosen_before_execution': protocol['reference_mode'],
            'upstream_pinned_test_passed': exact_test,
            'upstream_compatible_test_passed': compatible_test,
            'additional_matrix_word_equality': all(r['word_difference_count'] == 0 for r in layer_results),
            'pre_python_equal': pre_equal, 'pre_canonical_json_equal': pre_json_equal,
            'network_equal': equal_network, 'flags_equal': equal_flags,
            'fold_auc_equal': equal_folds, 'cv_auc_equal': equal_cv,
            'pooled_auc_equal_additional': result['pooled_auc'] == author['pooled_auc'],
            'cv_auc_difference': result['cv_auc'] - author['cv_auc'],
            'pooled_auc_difference': result['pooled_auc'] - author['pooled_auc'],
            'fold_auc_differences': [g - w for g, w in zip(result['fold_auc'], author['fold_auc'])],
            'layers': layer_results,
            'saved_author_oof_logits_available': False,
            'new_agent_discovery_or_full_paper_replication_claim': False}
        out.json('REFERENCE_COMPARISON.json', reference)
        verify_inputs(input_root, manifest, protocol)
        assert not ({n.split('.')[0] for n in sys.modules} & contract.BLOCKED)
        passed = exact_test if protocol['reference_mode'] == 'OFFICIAL_PINNED' else compatible_test
        stage = 'COMPLETE_REFERENCE_PASS' if passed else 'COMPLETE_REFERENCE_MISMATCH'
    except BaseException as exc:
        passed = False
        error = {'type': type(exc).__name__, 'message': str(exc)[:3000],
                 'traceback': traceback.format_exc(limit=8)[-8000:]}
    finally:
        # Keep the alarm armed through writes, directory fsync and stdout flush.
        elapsed = (time.monotonic_ns() - guard_start) / 1e9
        if elapsed > GUARD_SECONDS:
            passed = False
        terminal = {'schema': 'hepta.coretab.churn-round02.replay.v1', 'passed': passed,
                    'stage': stage, 'scientific_started': scientific_started,
                    'official_evaluate_completed': completed_entrypoint,
                    'counts': COUNTS, 'error': error,
                    'root_gate_requires_durable_exit_zero': True,
                    'cpu_guard_interval_seconds': (time.process_time_ns() - cpu_start) / 1e9,
                    'cpu_process_snapshot_seconds': resource.getrusage(resource.RUSAGE_SELF).ru_utime
                         + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                    'python_guard_elapsed_before_final_writes_seconds': elapsed,
                    'max_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    'numeric_quality_claim': 'official saved development fixture replay only',
                    'zero_new_fitting_does_not_mean_zero_label_or_data_use': True}
        try:
            if out is not None:
                out.finish_ledger()
                out.json('RESULT.json', terminal, final=True)
                out.json('OUTPUT_MANIFEST.json', {'files': out.records,
                        'bytes_before_manifest': out.total,
                        'manifest_excludes_itself': True}, final=True)
                actual = {p.name: p.read_bytes() for p in out.root.iterdir() if p.is_file()}
                assert len(actual) <= MAX_FILES
                assert sum(map(len, actual.values())) <= OUTPUT_CAP
                for name, record in out.records.items():
                    assert len(actual[name]) == record['bytes'] and sha(actual[name]) == record['sha256']
                assert set(actual) == set(out.records)
                fd = os.open(out.root, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
                terminal['aggregate_output_bytes'] = sum(map(len, actual.values()))
                terminal['output_files'] = len(actual)
            else:
                actual = {'PRE_OUTPUT_FAILURE.json': jb(terminal)}
            terminal['transport_archive'] = save_archive(actual, 'CORETAB_REPLAY_OUTPUTS.zip')
            final_elapsed = (time.monotonic_ns() - guard_start) / 1e9
            assert final_elapsed <= GUARD_SECONDS
            terminal['python_guard_elapsed_after_final_writes_seconds'] = final_elapsed
            terminal['success_covers_stdout_flush_but_not_interpreter_teardown'] = True
            payload = jb(terminal)
            assert len(payload) <= 32 << 10
            sys.stdout.buffer.write(payload)
            sys.stdout.buffer.flush()
            if (time.monotonic_ns() - guard_start) / 1e9 > GUARD_SECONDS:
                passed = False
        except BaseException as final_exc:
            passed = False
            sys.stderr.write('terminal serialization/verification failure: '
                             + type(final_exc).__name__ + ': ' + str(final_exc)[:1000] + '\n')
            sys.stderr.flush()
    return 0 if passed else 2


if __name__ == '__main__':
    raise SystemExit(main())
