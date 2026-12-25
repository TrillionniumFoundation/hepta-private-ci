"""Rebuild pinned public WEBench accounting in a new output directory."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(body, pin):
    require(len(body) == pin['bytes'], 'Pinned byte count mismatch')
    require(hashlib.sha256(body).hexdigest() == pin['sha256'], 'Pinned SHA256 mismatch')
    require(hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == pin['git_blob_sha'], 'Pinned Git blob mismatch')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--existing-inputs', type=Path)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    destination = args.output.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    for name in ['audit_webench.py', 'WEBENCH_PROTOCOL.json', 'UPSTREAM_SOURCE_PINS.json']:
        shutil.copyfile(ROOT / name, destination / name)
    protocol = json.loads((destination / 'WEBENCH_PROTOCOL.json').read_text())
    require(hashlib.sha256((destination / 'audit_webench.py').read_bytes()).hexdigest() == protocol['source_sha256'], 'Frozen audit source mismatch')
    pins = json.loads((destination / 'UPSTREAM_SOURCE_PINS.json').read_text())
    receipts = []
    for pin in pins:
        require(pin['repository'] == 'StanfordBioinformatics/WEBench', 'Unexpected source repository')
        require(pin['commit'] == protocol['upstream_commit'], 'Unexpected source revision')
        relative = Path(pin['path'])
        require(not relative.is_absolute() and '..' not in relative.parts and 0 <= pin['bytes'] <= 1048576, 'Unsafe source path or size')
        if args.existing_inputs:
            body = (args.existing_inputs / relative).read_bytes()
        else:
            url = 'https://raw.githubusercontent.com/' + pin['repository'] + '/' + pin['commit'] + '/' + pin['path']
            with urllib.request.urlopen(url, timeout=30) as response:
                body = response.read(pin['bytes'] + 1)
        verify(body, pin)
        target = destination / 'upstream/webench' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(body)
        receipts.append({key: pin[key] for key in ['repository', 'commit', 'path', 'bytes', 'sha256', 'git_blob_sha']})
    (destination / 'INPUT_REBUILD_RECEIPT.json').write_text(json.dumps(receipts, indent=2) + '\n')
    if not args.prepare_only:
        subprocess.run([sys.executable, str(destination / 'audit_webench.py')], cwd=destination, timeout=30, check=True)
    print(json.dumps({'inputs_verified': len(receipts), 'accounting_executed': not args.prepare_only,
                      'new_model_runs': 0, 'output': str(destination)}))


if __name__ == '__main__':
    main()
