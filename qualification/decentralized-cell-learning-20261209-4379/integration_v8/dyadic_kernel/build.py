"""Build the fixed private payload from verified sources only, no provider requests."""
from pathlib import Path
import ast,base64,hashlib,json,sys,tempfile,runpy
import cases
root=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def build(raw):
    protocol=(root/'PROTOCOL.json').read_bytes()
    p=json.loads(protocol)
    assert sha(raw)==p['source_archive_sha256']
    assert sha(cases.blob())==p['synthetic_bytes_sha256']
    src=(root/'launcher.py').read_bytes()
    base=sha(src)
    for file,key in [('dynamic.py',b'__DYNAMIC__'),('kernel.c',b'__KERNEL__'),('kernels.py',b'__NUMERIC__'),('cases.py',b'__CASES__')]:
        data=(root/file).read_bytes()
        assert sha(data)==p['scripts'][file] and src.count(key)==1
        src=src.replace(key,base64.b64encode(data))
    src=src.replace(b'__SOURCE_TAR__',base64.b64encode(raw)).replace(b'__PROTOCOL__',sha(protocol).encode())
    compile(src,'payload.py','exec')
    return src,dict(request_id='hepta-operator-dynamic-cpu-4379-20261210-v1',source_archive_sha256=sha(raw),
                    protocol_sha256=sha(protocol),launcher_sha256=base,payload_sha256=sha(src),payload_bytes=len(src),
                    accelerator='cpu',internet=False,visibility='private_notebook',timeout=600,output='dynamic_evidence.tar.xz')
if __name__=='__main__':
    raw=Path(sys.argv[1]).read_bytes()
    payload,pins=build(raw)
    for k,v in [('payload.py',payload),('FREEZE.json',json.dumps(pins,indent=2).encode())]:
        p=root/k
        if p.is_file():assert p.read_bytes()==v
        else:
            with p.open('xb') as f:f.write(v)
    with tempfile.TemporaryDirectory() as tmp:
        x=runpy.run_path(str(root/'payload.py'))
        folder=Path(tmp)
        db=x['prepare'](folder)
        assert all((folder/k).read_bytes()==(root/k).read_bytes() for k in ('cases.py','dynamic.py','kernel.c','kernels.py'))
        assert len(list(p for p in db.rglob('*') if p.is_file()))==22
    print(pins)
