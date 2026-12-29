"""Rebuild the default reference-owner HIA implementation identities without importing a compiler."""
import hashlib
import json
import sys
from pathlib import Path


def compute(spec,record,root):
    files = dict(spec['common'],**record['files'])
    order = list(spec['python_order'])
    dispatch = 'hepta/hia_binary64_profile_dispatch.py'
    if dispatch in files:
        order.append(dispatch)
    def read(k):
        b = (root/k).read_bytes()
        blob = hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
        if {'git_blob':blob,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}!=files[k]:
            raise ValueError('identity '+k)
        return b
    for k,specification in spec['entry_identities'].get(record['ref'],{}).items():
        if k in files and files[k]!=specification:
            raise ValueError('inconsistent inventory')
        files[k] = specification
        read(k)
    h = hashlib.sha256()
    def append(k,v=b''):
        h.update(k.encode('ascii')+b'\0'+v+b'\0')
    for k in order:
        append(Path(k).name,read(k))
    append('native-machine-encoding')
    append('native-machine-plan')
    for name,path in spec['abi_rows']:
        append(name,read(path))
        append('native-'+name[:-4])
    if h.hexdigest()!=record['implementation_sha256']:
        raise ValueError('implementation digest')
    return h.hexdigest()


if __name__=='__main__':
    if len(sys.argv)!=5:
        raise SystemExit('origins.py ROOT_7ABCF220 ROOT_0833B58F ROOT_11CE24D7 ROOT_632C7A92')
    path=Path(__file__).resolve().parents[3]/'research/hcsn_cell_u32_hia_actual_20261229/ORIGINS.json'
    spec=json.loads(path.read_bytes())
    hashes={x['ref']:compute(spec,x,p) for x,p in zip(spec['identities'],map(Path,sys.argv[1:]),strict=True)}
    print(json.dumps(hashes,indent=2,sort_keys=True))
