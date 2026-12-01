"""One read-only exact screen under an already-qualified ordinary owner."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

OUTPUT_CAP = 8 << 20
FINAL_RESERVE = 65536
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')


def raw_json(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, exist_ok=False)
        sync_directory(self.root.parent)
        self.bytes = 0
        self.sequence = 0
        self.ledger = (self.root / 'PROGRESS.jsonl').open('xb')
        sync_directory(self.root)

    def emit(self, kind, record):
        body = raw_json({'sequence': self.sequence, 'kind': kind, 'record': record})
        if self.bytes + len(body) > OUTPUT_CAP - FINAL_RESERVE:
            raise RuntimeError('fixed complete-prefix output cap')
        self.ledger.write(body)
        self.ledger.flush()
        os.fsync(self.ledger.fileno())
        self.bytes += len(body)
        self.sequence += 1

    def save(self, name, value, final=False):
        if Path(name).name != name:
            raise ValueError('flat output name')
        body = raw_json(value)
        limit = OUTPUT_CAP if final else OUTPUT_CAP - FINAL_RESERVE
        if self.bytes + len(body) > limit or (final and len(body) > FINAL_RESERVE):
            raise RuntimeError('fixed retained output byte cap')
        with (self.root / name).open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        sync_directory(self.root)
        self.bytes += len(body)

    def close(self):
        self.ledger.flush()
        os.fsync(self.ledger.fileno())
        self.ledger.close()
        sync_directory(self.root)


def checked_file(path, expected, limit=32 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('regular fixed file required')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    observed = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if len(raw) > limit or observed != expected:
        raise ValueError('whole fixed file pin differs')
    return raw


def execute(protocol_path, protocol_sha, input_path, output):
    start = time.monotonic()
    store = Store(output)
    work, stage_costs, screen_prefix = {}, {}, {}
    result = {'schema': 'hepta-fit53-b49-finite-screen-actual-v1', 'status': 'FAILED',
              'fit': 53, 'error': None, 'screen': None, 'source_authority': False,
              'new_candidates': 0, 'new_H_head_DP_solver_entropy_calls': 0}

    def budget():
        if time.process_time() > 60 or time.monotonic() - start > 75:
            raise TimeoutError('fixed60CPU/75wall cooperative screen budget')

    try:
        protocol_path = Path(protocol_path)
        if protocol_path.is_symlink():
            raise ValueError('regular protocol')
        raw = protocol_path.read_bytes()
        if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError('protocol whole identity')
        p = json.loads(raw)
        if p['status'] != 'FROZEN_FOR_ONE_READONLY_CERTIFICATE_SCREEN':
            raise ValueError('DRAFT is not executable')
        if p['limits'] != {'screen_cpu_seconds': 60, 'screen_wall_seconds': 75,
                           'child_cpu_soft_seconds': 65, 'child_cpu_hard_seconds': 70,
                           'output_bytes': OUTPUT_CAP, 'integer_bits': 16384}:
            raise ValueError('fixed limits')
        if (sys.version_info[:2] != (3, 12) or sys.byteorder != 'little'
                or not sys.dont_write_bytecode or len(os.sched_getaffinity(0)) != 1
                or any(os.environ.get(k) != '1' for k in THREADS)):
            raise ValueError('ordinary single-CPU Python312 execution profile')
        source = protocol_path.parent
        checked_file(Path(sys.executable).resolve(), p['python_executable_pin'])
        for name, expected in p['source_files'].items():
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('source-relative fixed path')
            checked_file(source / relative, expected)
        if resource.getrlimit(resource.RLIMIT_CPU)[1] < 70:
            raise ValueError('qualified inherited CPU hard ceiling unavailable')
        resource.setrlimit(resource.RLIMIT_CPU, (65, 70))
        resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
        store.save('SOURCE_AUTH.json', {'protocol_sha256': protocol_sha,
                   'source_files': p['source_files'], 'limits': p['limits'],
                   'observed_cpu_rlimit': list(resource.getrlimit(resource.RLIMIT_CPU)),
                   'observed_file_rlimit': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                   'observed_affinity': sorted(os.sched_getaffinity(0)),
                   'python_executable_pin': p['python_executable_pin'],
                   'byteorder': sys.byteorder, 'python_version': sys.version,
                   'integer_math_only': True, 'new_model_calls': 0})
        inputs_raw = checked_file(input_path, p['execution_input_manifest'], limit=65536)
        config = json.loads(inputs_raw)
        inputs = importlib.import_module('existing_inputs')
        exact = importlib.import_module('exact_screen')
        for module in (inputs, exact):
            if Path(module.__file__).resolve().parent != source.resolve():
                raise ValueError('exact local source import required')
        budget()
        cpu, wall = time.process_time(), time.monotonic()
        rows, q_words, labels, auth = inputs.load(config, p, work, budget, store.emit)
        stage_costs['input_authentication'] = {'cpu_seconds': time.process_time() - cpu,
                                             'wall_seconds': time.monotonic() - wall}
        store.save('INPUT_AUTHENTICATION.json', auth)
        budget()
        cpu, wall = time.process_time(), time.monotonic()
        screen = exact.screen(rows, q_words, labels, work, budget, store.emit, screen_prefix)
        stage_costs['finite_screen'] = {'cpu_seconds': time.process_time() - cpu,
                                       'wall_seconds': time.monotonic() - wall}
        result['screen'] = screen
        budget()
        if (work.get('original_worlds_authenticated') != 32
                or work.get('original_matrix_rows_reconstructed_as_bytes') != 19060
                or work.get('single_rows_completed') != 19060
                or work.get('screen_calls_completed') != 1):
            raise ValueError('complete original fixed-family coverage')
        result['status'] = 'COMPLETE'
    except BaseException:
        result['error'] = traceback.format_exc()
    finally:
        result.update(work=dict(work), stage_costs=stage_costs, screen_prefix=screen_prefix,
                      process_cpu_seconds=time.process_time(),
                      wall_seconds=time.monotonic() - start,
                      cost_scope='Whole child CPU includes imports/authentication/arithmetic/output so far; final RESULT/exit and owner packaging are separately observed.',
                      scientific_scope='Existing fit53 hard-margin proxy; semantic alias only under authenticated deterministic shared-score source; no edit or generalization claim.')
        try:
            store.save('RESULT.json', result, final=True)
        finally:
            store.close()
    return 0 if result['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('protocol_path protocol_sha256 inputs_path output_path')
    raise SystemExit(execute(*sys.argv[1:]))
