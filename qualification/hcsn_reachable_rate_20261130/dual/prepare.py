"""Recover the exact eight repository blobs used in the original financial model."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile


ROOT = Path(__file__).resolve().parent
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"


def get_blob(entry, cache_path):
    if cache_path is not None and cache_path.is_file():
        return cache_path.read_bytes()
    # Authenticate with gh locally or with a read-only GH_TOKEN on Actions.
    response = subprocess.check_output([
        "gh", "api", f"repos/{REPOSITORY}/git/blobs/{entry['git_blob']}",
    ])
    metadata = json.loads(response)
    if metadata['encoding'] != 'base64' or metadata['sha'] != entry['git_blob']:
        raise ValueError('Unexpected blob response')
    return base64.b64decode(metadata['content'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-cache', type=Path)
    args = parser.parse_args()
    sources = json.loads((ROOT/'vendor_sources.json').read_text())
    for relative, entry in sources.items():
        dest = ROOT/'vendor'/relative
        candidate = dest if dest.is_file() else (args.source_cache/relative if args.source_cache else None)
        raw = get_blob(entry, candidate)
        git_digest = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
        if git_digest != entry['git_blob'] or hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError(f'Immutable source mismatch for {relative}')
        dest.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
            temp.write(raw)
        os.replace(temp.name, dest)
    print(f"Verified {len(sources)} original source blobs")


if __name__=='__main__':
    main()
