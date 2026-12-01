"""Recover exact original GPU artifacts from <=400 KiB native binary parts.

Run this file after checkout, before analyze.py / replay.py / diagnostics.py.
Existing matching outputs are verified and retained; differing outputs are
never overwritten. No network, credentials, NumPy, or Torch is required.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def recover(destination):
    manifest=json.loads((HERE/'artifacts/manifest.json').read_text())
    destination.mkdir(parents=True,exist_ok=True)
    outputs=[]
    for item in manifest['files']:
        encoded=bytearray()
        for part in item['parts']:
            path=HERE/'artifacts'/part['path']
            data=path.read_bytes()
            assert len(data)==part['bytes']<=409600
            assert len(encoded)==part['offset']
            assert hashlib.sha256(data).hexdigest()==part['sha256']
            encoded.extend(data)
        assert len(encoded)==item['encoded_bytes']
        assert hashlib.sha256(encoded).hexdigest()==item['encoded_sha256']
        if item['codec']=='gzip':
            raw=gzip.decompress(encoded)
        elif item['codec']=='identity':
            raw=bytes(encoded)
        else:
            raise ValueError('Unsupported artifact codec')
        assert len(raw)==item['bytes']
        assert hashlib.sha256(raw).hexdigest()==item['sha256']
        target=destination/item['name']
        if target.exists():
            assert target.is_file() and not target.is_symlink()
            assert target.stat().st_size==item['bytes']
            assert hashlib.sha256(target.read_bytes()).hexdigest()==item['sha256'], 'Refusing to overwrite a differing existing artifact'
            action='verified_existing'
        else:
            with target.open('xb') as stream:stream.write(raw)
            action='reconstructed'
        outputs.append(dict(path=str(target),bytes=len(raw),sha256=item['sha256'],action=action))
    return outputs


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,default=HERE)
    args=parser.parse_args()
    print(json.dumps(recover(args.output_dir),indent=2))
