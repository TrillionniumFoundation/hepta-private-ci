"""Rebuild the exact source payload without a provider call."""
from pathlib import Path
import json,hashlib,base64,zlib
root=Path(__file__).resolve().parent
sha=lambda x:hashlib.sha256(x).hexdigest()
files=('digits.py','MOMENTS.json','integer.py','certified.py','solver.c','trial.py')
def build():
    protocol=(root/'PROTOCOL.json').read_bytes()
    p=json.loads(protocol)
    pieces={}
    for name in files:
        content=(root/name).read_bytes()
        assert sha(content)==p['inputs'][name]
        pieces[name]=[sha(content),base64.b64encode(zlib.compress(content,9)).decode()]
    src=(root/'launcher.py').read_bytes()
    assert sha(src)==p['launcher']
    blob=src.replace(b'__BLOBS__',json.dumps(pieces,separators=(',',':')).encode()).replace(b'__PROTO__',sha(protocol).encode())
    compile(blob,'payload.py','exec')
    return blob,dict(request_id='hepta-rounding-digits-cpu-4379-20261210-v1',protocol_sha256=sha(protocol),
           payload_sha256=sha(blob),payload_bytes=len(blob),output='ROUNDING.json.xz',accelerator='cpu',
           visibility='private_notebook',internet=False,timeout=600)
if __name__=='__main__':
    payload,meta=build()
    for key,body in [('payload.py',payload),('FREEZE.json',json.dumps(meta,indent=2).encode())]:
        p=root/key
        if p.exists():assert p.read_bytes()==body
        else:
            with p.open('xb') as f:f.write(body)
    print(meta)
