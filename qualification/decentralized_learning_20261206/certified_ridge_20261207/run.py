"""Retain one bounded native certificate execution and raw IEEE traces."""
import base64
import gzip
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUST = Path('/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin')


def execute(name, command, timeout=240):
    started = time.time()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    (ROOT / (name + '.stdout.jsonl')).write_text(result.stdout)
    (ROOT / (name + '.stderr.log')).write_text(result.stderr)
    entry = {'command': command, 'exit_code': result.returncode,
             'wall_seconds': time.time() - started,
             'stdout_sha256': hashlib.sha256(result.stdout.encode()).hexdigest(),
             'stderr_sha256': hashlib.sha256(result.stderr.encode()).hexdigest()}
    (ROOT / (name + '.command.json')).write_text(json.dumps(entry, indent=2) + '\n')
    print(json.dumps({'name': name, **entry}), flush=True)
    if result.returncode:
        print(result.stderr, flush=True)
        raise SystemExit(result.returncode)


def main():
    manifest = {'machine': platform.platform(), 'python': sys.version, 'files': {}}
    for name in ['ridge.rs', 'certificate.rs', 'qualify.rs', 'native_baseline.rs', 'PROTOCOL.json', 'exact_reference.py', 'run.py']:
        content = (ROOT / name).read_bytes()
        manifest['files'][name] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()}
    assert manifest['files']['native_baseline.rs']['git_blob'] == '908c1139c2ea63806400596bea9eb122740a37ca'
    (ROOT / 'SOURCE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    execute('compile', [str(RUST / 'rustc'), '--edition=2024', '-C', 'opt-level=3', 'qualify.rs', '-o', 'qualify'])
    execute('run', [str(ROOT / 'qualify')])
    execute('exact', [sys.executable, str(ROOT / 'exact_reference.py')])
    trace_manifest = {}
    for path in sorted(ROOT.glob('trace-p*-n*.json')):
        raw = path.read_bytes()
        compressed = gzip.compress(raw, mtime=0)
        path.with_suffix('.json.gz').write_bytes(compressed)
        path.with_suffix('.json.gz.base64').write_text(base64.b64encode(compressed).decode() + '\n')
        trace_manifest[path.name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                                    'gzip_bytes': len(compressed), 'gzip_sha256': hashlib.sha256(compressed).hexdigest()}
    (ROOT / 'TRACE_MANIFEST.json').write_text(json.dumps(trace_manifest, indent=2) + '\n')
    records = [json.loads(line) for line in (ROOT / 'run.stdout.jsonl').read_text().splitlines()]
    summaries = []
    for p in [4, 15, 65]:
        timing = {r['mode']: r['seconds'] for r in records if r['kind'] == 'timing' and r['p'] == p}
        median = {mode: sorted(samples)[len(samples) // 2] for mode, samples in timing.items()}
        summaries.append({'p': p, 'median_seconds': median,
                          'stats_native_div_certified_qr': median[0] / median[2],
                          'full_qr_div_certified_qr': median[1] / median[2]})
    output = {'schema': 'hepta.certified-ridge.observed.v1', 'timing': summaries,
              'quality_records': [r for r in records if r['kind'] != 'timing'],
              'native_integration': False, 'independent_task_quality': False,
              'production_pouw': False, 'end_to_end_training_speedup': False}
    (ROOT / 'OBSERVED.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output), flush=True)


if __name__ == '__main__':
    main()
