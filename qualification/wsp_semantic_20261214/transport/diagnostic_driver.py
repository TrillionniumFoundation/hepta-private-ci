"""Execute a frozen diagnostic binary against the previous immutable inputs."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import zlib


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected):
    raw = Path(path).read_bytes()
    assert sha(raw) == expected, str(path)
    return raw


def main():
    cfg = json.load(sys.stdin)
    start = time.monotonic()
    root = Path(cfg['output'])
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    build = json.loads(pinned(cfg['build'], cfg['build_sha256']))
    binary = Path(cfg['binary'])
    pinned(binary, build['binary_sha256'])
    crate = Path(cfg['crate'])
    pinned(crate / 'src/bin/transport-diagnostic.rs', build['additional_source_sha256'])
    for name, expected in build['pinned_source'].items():
        pinned(crate / name, expected)
    request = json.loads(pinned(cfg['prior_request'], cfg['prior_request_sha256']))
    pinned(request['probabilities'], request['probabilities_sha256'])
    pinned(request['packet'], request['packet_sha256'])
    request['output'] = str(root / 'result.json')
    frozen = (json.dumps(request, sort_keys=True, separators=(',', ':')) + '\n').encode()
    (root / 'request.private.json').write_bytes(frozen)
    print('FROZEN_DIAGNOSTIC_REQUEST', sha(frozen), flush=True)
    run = subprocess.run([str(binary)], input=frozen, capture_output=True, timeout=180)
    (root / 'run.log').write_bytes(run.stdout + run.stderr)
    assert run.returncode == 0, run.stderr[-2000:]
    raw = (root / 'result.json').read_bytes()
    result = json.loads(raw)
    assert result['complete'] and len(result['law_reports']) == 28 and len(result['nonzero_controls']) == 8
    for name, expected in build['pinned_source'].items():
        pinned(crate / name, expected)
    pinned(request['probabilities'], request['probabilities_sha256'])
    result.update(
        binary_sha256=build['binary_sha256'],
        source_sha256=build['additional_source_sha256'],
        native_result_sha256=sha(raw),
        source_files_unchanged=True,
        request_sha256=sha(frozen),
        driver_seconds=time.monotonic() - start,
    )
    published = (json.dumps(result, indent=2, allow_nan=False) + '\n').encode()
    (root / 'public_result.json').write_bytes(published)
    print('RESULT', sha(published), base64.b64encode(zlib.compress(published, 9)).decode(), flush=True)


if __name__ == '__main__':
    main()
