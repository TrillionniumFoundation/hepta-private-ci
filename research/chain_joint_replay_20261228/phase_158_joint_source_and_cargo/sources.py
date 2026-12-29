"""Capture the eight test-definition files only and check materialized binary identity.
Does not run a compiler or an executable and does not write to the workspace."""
from pathlib import Path
import os,hashlib,base64,zlib,json,re
def collect(folder,mapping,receipts):
    os.nice(12)
    result={};binaries={}
    sha=lambda b:hashlib.sha256(b).hexdigest()
    for name,(oid,digest,size)in mapping.items():
        if not re.fullmatch(r'codex-rs/hepta-(?:ndu|bellman-operator|agentd)/src/[a-z0-9_]+_tests\.rs',name):raise ValueError('test location')
        b=(folder/'joint'/name).read_bytes()
        if len(b)!=size or sha(b)!=digest or b'/home/'in b or b'/Users/'in b:raise ValueError('content')
        result[oid]=b.decode()
    for item in receipts:
        label,=item['native_binaries']
        if label in binaries:continue
        if not re.fullmatch(r'codex_hepta_[a-z_]+-[0-9a-f]{16}',label):raise ValueError('binary name')
        p=folder/'artifacts/debug/deps'/label
        if p.is_file()and not p.is_symlink():
            with p.open('rb')as f:h=hashlib.file_digest(f,'sha256').hexdigest()
            binaries[label]=dict(sha256=h,bytes=p.stat().st_size,executable=os.access(p,os.X_OK))
        else:binaries[label]=None
    data=json.dumps(dict(tests=result,retained=binaries),sort_keys=True,separators=(',',':')).encode()
    print('TESTS',sha(data),base64.b64encode(zlib.compress(data,9)).decode(),flush=True)
if __name__=='__main__':
    import sys
    obs=json.loads(Path('native.json').read_bytes())
    collect(Path(sys.argv[1]),obs['sources'],obs['receipts'])
