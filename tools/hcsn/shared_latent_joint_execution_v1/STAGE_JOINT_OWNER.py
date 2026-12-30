"""Create one isolated normal-compute input directory from a fully pinned payload."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path('/home/qian-qi/ndu-joint-law-r370-282018-colab-v1')
NAMES = {'JOINT_LINK_CPU600.py', 'JOINT_LAW_SOURCE_ONLY_282018_v1.zip',
         'JOINT_LAW_LINK_V11_SOURCE_ONLY_282018_v1.zip', 'PRIVATE_INPUT_MANIFEST.json'}


def main():
    raw = sys.stdin.buffer.read(1048577)
    if len(raw) > 1048576:
        raise ValueError('fixed stage payload cap')
    data = json.loads(raw)
    if set(data['files']) != NAMES or data['root'] != str(ROOT):
        raise ValueError('fixed new source namespace mismatch')
    decoded = {}
    for name, row in data['files'].items():
        content = base64.b64decode(row['base64'], validate=True)
        if len(content) != row['bytes'] or hashlib.sha256(content).hexdigest() != row['sha256']:
            raise ValueError('stage input full identity mismatch')
        decoded[name] = content
    ROOT.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name, content in decoded.items():
        with (ROOT / name).open('xb') as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if (ROOT / name).read_bytes() != content:
            raise OSError('complete stage readback mismatch')
    print(json.dumps({'state': 'STAGED_ONLY_NOT_EXECUTED', 'root': str(ROOT),
                      'files': {name: {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                                for name, raw in decoded.items()},
                      'provider_calls': 0, 'candidate_imports': 0, 'candidate_runs': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
