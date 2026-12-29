"""One local source-only preparation; retain the exact child command and streams."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
BUILDER = ROOT / 'freeze_revision.py'


def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with (OUT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if (OUT / name).read_bytes() != raw:
        raise OSError('Complete control readback failed')


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))


def main():
    compile(ast.parse(BUILDER.read_bytes(), filename=str(BUILDER)), str(BUILDER), 'exec', dont_inherit=True)
    argv = [sys.executable, '-B', str(BUILDER)]
    request = {'schema': 'ndu.n7.fee-projection.source-preparation.request.v1',
        'argv': argv, 'cwd': str(ROOT), 'source': pin(BUILDER),
        'driver': pin(Path(__file__).resolve()), 'wall_limit_seconds': 60,
        'CPU_seconds': 30, 'AS_bytes': 512 * 1024**2, 'individual_output_bytes': 4 * 1024**2,
        'scope': 'create-only source materialization, full byte readback and AST/compile-only',
        'candidate_imports_or_calls': 0, 'scientific_STARTs': 0, 'new_target_media_embedding_reads': 0}
    save('REQUEST.json', request)
    start = time.monotonic()
    error, code = None, None
    with (OUT / 'stdout.original').open('xb') as stdout, (OUT / 'stderr.original').open('xb') as stderr:
        try:
            completed = subprocess.run(argv, cwd=ROOT, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
                stdout=stdout, stderr=stderr, timeout=60, check=False, preexec_fn=limits)
            code = completed.returncode
        except BaseException as exc:
            error = {'type': type(exc).__name__, 'message': str(exc)}
        finally:
            for stream in (stdout, stderr):
                stream.flush()
                os.fsync(stream.fileno())
    process = {'schema': 'ndu.n7.fee-projection.source-preparation.process.v1', 'exit_code': code,
        'elapsed_seconds': time.monotonic() - start, 'error': error,
        'request': pin(OUT / 'REQUEST.json'), 'stdout': pin(OUT / 'stdout.original'),
        'stderr': pin(OUT / 'stderr.original'), 'builder_after': pin(BUILDER),
        'source_unchanged': pin(BUILDER) == request['source'], 'new_scientific_calls': 0}
    save('PROCESS.json', process)
    print(json.dumps(process, sort_keys=True))
    if code != 0 or error is not None or not process['source_unchanged']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
