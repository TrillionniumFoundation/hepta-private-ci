"""Compose the fixed payload. Input archives must be supplied locally."""
from pathlib import Path
import base64,hashlib,json,sys,runpy,tempfile
import launcher
root=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def build(input_archive,shape,protocol):
    assert sha(input_archive)==launcher.INPUT_SHA
    assert sha(shape)==launcher.PROBE_SHA
    assert sha(protocol)==launcher.PROTOCOL_SHA
    base=(root/'launcher.py').read_bytes()
    assert base.count(b'__FROZEN_INPUTS__')==base.count(b'__FROZEN_PROBE__')==1
    src=base.replace(b'__FROZEN_INPUTS__',base64.b64encode(input_archive)).replace(b'__FROZEN_PROBE__',base64.b64encode(shape))
    compile(src,'payload.py','exec')
    meta=dict(request_id='hepta-operator-shape-cpu-4379-20261210-v1',input_sha256=sha(input_archive),
              shape_sha256=sha(shape),protocol_sha256=sha(protocol),launcher_sha256=sha(base),
              payload_sha256=sha(src),payload_bytes=len(src),accelerator='cpu',visibility='private_notebook',
              internet=False,timeout=600,output='shape_evidence.tar.xz')
    return src,meta
if __name__=='__main__':
    p=Path(sys.argv[1])
    base=root.parent/'dyadic'
    payload,pins=build(p.read_bytes(),(base/'shape.py').read_bytes(),(base/'PROTOCOL.json').read_bytes())
    for name,buf in [('payload.py',payload),('FREEZE.json',json.dumps(pins,indent=2).encode())]:
        dst=root/name
        if dst.is_file():assert dst.read_bytes()==buf
        else:
            with dst.open('xb') as f:f.write(buf)
    with tempfile.TemporaryDirectory(prefix='shape-source-check-') as tmp:
        params=runpy.run_path(str(root/'payload.py'))
        tree=params['prepare'](Path(tmp))
        assert len(list(k for k in tree.rglob('*') if k.is_file()))==22
    print(pins)
