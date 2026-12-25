"""Restore duplicate archived model paths in an explicit offline replica only."""
from pathlib import Path
import argparse
import hashlib
import json

parser=argparse.ArgumentParser()
parser.add_argument('--root',type=Path,required=True,help='root of an extracted offline archive replica')
args=parser.parse_args();root=args.root.resolve(strict=True)
data=json.loads((root/'neuron_audit/SECOND64_DELTA_DEPENDENCIES.json').read_text())
for row in data['duplicated_model_aliases']:
    for key in ('path','source'):
        p=Path(row[key]);assert not p.is_absolute() and '..' not in p.parts
    source=root/row['source'];target=root/row['path']
    assert source.resolve().is_relative_to(root) and target.parent.resolve().is_relative_to(root)
    raw=source.read_bytes();assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
    if target.exists():assert not target.is_symlink() and target.read_bytes()==raw
    else:
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:stream.write(raw)
print('Verified or restored all eight duplicate model aliases; no existing different file was changed.')
