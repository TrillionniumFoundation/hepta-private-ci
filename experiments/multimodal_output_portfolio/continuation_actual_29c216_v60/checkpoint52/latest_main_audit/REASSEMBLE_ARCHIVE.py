"""Restore one exact original ZIP from its checked transport parts.

Usage: python3 REASSEMBLE_ARCHIVE.py COMPLETE_PEER.zip.parts.json
The destination must be absent; no existing file is overwritten.
"""
from pathlib import Path
import hashlib,json,os,sys
manifest=Path(sys.argv[1]).resolve();m=json.loads(manifest.read_bytes())
assert m['schema']=='ndu.lossless-archive-transport-parts.v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def simple(s):
 assert isinstance(s,str) and s.isascii() and Path(s).name==s and s not in ('','.','..')
 return s
original=simple(m['original_name']);assert original.endswith('.zip')
parts=[];offset=0
assert 1<=len(m['parts'])<=16
for i,p in enumerate(m['parts']):
 name=simple(p['name']);assert name==original+'.part'+str(i).zfill(2) and p['offset']==offset
 body=(manifest.parent/name).read_bytes();assert len(body)<=8<<20
 assert pin(body)=={k:p[k] for k in ('bytes','sha256')}
 parts.append(body);offset+=len(body)
raw=b''.join(parts);assert pin(raw)==m['original_zip']
with (manifest.parent/original).open('xb') as f:
 f.write(raw);f.flush();os.fsync(f.fileno())
assert pin((manifest.parent/original).read_bytes())==m['original_zip']
print(json.dumps({'restored':original,**m['original_zip']},sort_keys=True))
