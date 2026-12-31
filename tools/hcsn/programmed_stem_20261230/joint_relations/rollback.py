"""Restore the layer-29 candidate for research after negative transfer. No production activation."""
from pathlib import Path
import json,sys,tempfile,os
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from install import Child,Layout,read_manifest,h,tensor,recover,sources,D,E,OLD,NEW
def dry(work):
    g=Layout('10')
    root=work/'binding'
    q=work/'qlang2'
    ref=json.loads((D/'PROJECT.json').read_bytes())
    first=json.loads((E/'quantity_language/REVISION.json').read_bytes())['10']
    reports=json.loads((E/'quantity_fresh/RESULTS.json').read_bytes())
    before=json.loads((D/'SEALED.json').read_bytes())
    assert h((root/'image.u8').read_bytes())==ref['image']
    old=np.fromfile(q/'matrix10.f32','<f4').reshape(g.W,g.W)
    assert h(old.tobytes())==ref['layer29']
    with tempfile.TemporaryDirectory() as temp:
        prog,storage=sources(work/'base',Path(temp))
        with read_manifest(storage,g,work) as r:
            assert r.tensors[NEW]['payload_sha256']==ref['old37']
            layer=tensor(r,NEW)
            assert h(layer.tobytes())==ref['old37']
            revised=Child(r,{OLD:old,NEW:layer})
            y,_,_=recover(revised,g)
            raw=(y[:g.I]>0).astype('u1').tobytes()
            assert h(raw)==ref['old']==first['image']
            assert raw==(q/'image10.u8').read_bytes()
            assert h(y.tobytes())==first['score']
            parent=r.manifest['metadata']['target']
    return dict(schema='hepta.research.rollback.1',purpose='comparison_only',device_authority='DENY_ALL',
           tier='10',parent=parent,overlay={'29':ref['layer29']},restored={'37':ref['old37']},
           prior_candidate=ref['image'],image=h(raw),protected_scores=h(y.tobytes()),
           valid_bits=len(raw),physical_float_references=layer.size,method='previous',
           expected_answer=before['T10_previous']['answer'],qualified=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1])
    print(json.dumps(dry(w),indent=1,sort_keys=True))
