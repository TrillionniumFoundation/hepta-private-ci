"""One stdlib-only replay of the pinned official displayed-result script."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_identity(path):
    h = hashlib.sha256()
    n = 0
    with path.open('rb') as source:
        for block in iter(lambda: source.read(65536), b''):
            n += len(block)
            h.update(block)
    return {'bytes': n, 'sha256': h.hexdigest()}

def alarm(signum, frame):
    raise TimeoutError('R0 original record replay alarm')

def main():
    req_path = Path(sys.argv[1])
    req_raw = req_path.read_bytes()
    req = json.loads(req_raw)
    assert req['authorized'] is True
    assert sha(Path(__file__).read_bytes()) == req['source_sha256']
    assert sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
    assert sys.flags.optimize == 0
    assert list(sys.version_info[:3]) == [3, 14, 4]
    assert file_identity(Path(sys.executable).resolve()) == req['interpreter']
    assert sys.path == req['stdlib_sys_path']
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 2**20, 128 * 2**20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 2**20, 8 * 2**20))
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(45)
    output = Path(req['output'])
    output.mkdir(parents=True, exist_ok=False)
    t0, c0 = time.monotonic(), time.process_time()
    stdout, stderr = io.StringIO(), io.StringIO()
    result = {'status': 'started', 'model_imports': 0, 'model_forwards': 0, 'new_fits': 0,
              'external_llm_calls': 0, 'scope': 'displayed-record arithmetic, not native scientific refitting',
              'source_sha256': req['source_sha256'], 'request_sha256': sha(req_raw),
              'source_commit': req['source_commit']}
    before = None
    error = None
    source_root = Path(req['source_root'])
    manifest_path = Path(req['source_manifest'])
    manifest_raw = manifest_path.read_bytes()
    assert sha(manifest_raw) == req['source_manifest_sha256']
    manifest = json.loads(manifest_raw)
    assert len(manifest) == 81
    def snapshot():
        actual = {}
        for rel, expected in sorted(manifest.items()):
            path = source_root / rel
            assert path.is_file() and not path.is_symlink()
            got = file_identity(path)
            assert got == {k: expected[k] for k in ('bytes', 'sha256')}, rel
            actual[rel] = got
        assert sha(manifest_path.read_bytes()) == req['source_manifest_sha256']
        return actual
    try:
        before = snapshot()
        (output / 'SOURCE_BEFORE.json').write_text(json.dumps(before, indent=2, sort_keys=True) + '\n')
        script = source_root / 'scripts/reproduce_tables.py'
        raw = script.read_bytes()
        assert sha(raw) == 'f667ef9e8c46bb0d0f39565cf2fafaf75c6c23dd8afac52f1dd4594b3872531f'
        assert len(raw) == 8832
        namespace = {'__name__': '__main__', '__file__': str(script), '__package__': None,
                     '__builtins__': __builtins__}
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exec(compile(raw, str(script), 'exec', optimize=0), namespace)
        published = json.loads(stdout.getvalue())
        assert published['status'] == 'PASS_DISPLAYED_RESULT_REPLAY'
        assert published['primary']['primary_comparisons'] == 4
        assert published['primary']['final_rows'] == 8
        assert published['primary']['native_updates'] == 12
        assert published['primary']['feedback_stream_rows'] == 24
        assert published['manifest']['files'] == 17
        assert published['rna_calibration']['split_rows'] == 54
        assert published['rna_calibration']['seed_means'] == 18
        assert published['rna_calibration']['summary_groups'] == 6
        assert not any(name.split('.')[0] in ('numpy', 'scipy', 'torch', 'jax') for name in sys.modules)
        result['official_result'] = published
        result['status'] = 'passed_record_arithmetic_only'
    except BaseException as exc:
        error = type(exc).__name__ + ': ' + str(exc)
        result['status'] = 'failed_record_replay'
        result['error'] = error
        result['traceback'] = traceback.format_exc()
    finally:
        signal.alarm(0)
        out_raw, err_raw = stdout.getvalue().encode(), stderr.getvalue().encode()
        (output / 'OFFICIAL.stdout').write_bytes(out_raw)
        (output / 'OFFICIAL.stderr').write_bytes(err_raw)
        try:
            after = snapshot()
            assert before is not None and before == after
            assert req_path.read_bytes() == req_raw
            assert sha(Path(__file__).read_bytes()) == req['source_sha256']
            assert file_identity(Path(sys.executable).resolve()) == req['interpreter']
            (output / 'SOURCE_AFTER.json').write_text(json.dumps(after, indent=2, sort_keys=True) + '\n')
            result['before_after_all_source_files_equal'] = True
        except BaseException as exc:
            result['status'] = 'failed_after_gate'
            result['after_error'] = type(exc).__name__ + ': ' + str(exc)
        result['wall_seconds'] = time.monotonic() - t0
        result['cpu_seconds'] = time.process_time() - c0
        result['max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['rlimits'] = {'cpu': resource.getrlimit(resource.RLIMIT_CPU), 'as': resource.getrlimit(resource.RLIMIT_AS)}
        result['official_stdout'] = {'bytes': len(out_raw), 'sha256': sha(out_raw)}
        result['official_stderr'] = {'bytes': len(err_raw), 'sha256': sha(err_raw)}
        raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
        (output / 'RESULT.json').write_bytes(raw)
        print(json.dumps({'status': result['status'], 'result_bytes': len(raw), 'result_sha256': sha(raw),
                          'model_forwards': 0, 'new_fits': 0}), flush=True)
    return 0 if result['status'] == 'passed_record_arithmetic_only' else 1

if __name__ == '__main__':
    sys.exit(main())
