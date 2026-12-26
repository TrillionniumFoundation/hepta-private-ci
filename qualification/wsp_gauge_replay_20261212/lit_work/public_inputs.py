"""Acquire immutable public inputs. No pickle, no remote code execution."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

INDEX = json.loads(Path(__file__).with_name('inputs.json').read_text())

def verify(root, download=False):
    root = Path(root)
    for relative, meta in INDEX.items():
        path = root / relative
        if not path.exists() and download:
            with urlopen(meta['url'], timeout=90) as rx:
                raw = rx.read()
            if hashlib.sha256(raw).hexdigest() != meta['sha256']:
                raise ValueError(relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta['sha256']:
            raise ValueError(f'Mismatched input {relative}')
    return root

if __name__ == '__main__':
    import sys
    verify(sys.argv[1], True)
    print('Verified', len(INDEX), 'published inputs.')
