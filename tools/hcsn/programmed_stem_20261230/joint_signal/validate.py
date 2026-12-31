"""Two independent physical readbacks. Source application is an upstream producer only."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import tempfile
import numpy as np
import organ
from organ import HERE,NBITS,OFFSET,PIN,require
import score
from tasks import tasks

FILES={
    'parent':('8ef0c11abbffea0de762c9a03d17d488da5e72e19e041f7f9d1d91aa55c1862a',
              'b0d1c1d8a9c1f8b3cb878071d37062e0b21ea2091e6fd1848b3fbd62f64b818d'),
    'linked':('d05f15bd0f93b0ea19a321ecb17556e65ba4070beb86c8e19f1267a1ad5369bd',
              'efaae1a20a9cc39d5b9654b5106cce80370c057f79674d4206dcf34fb665d02e')}


def physical(tag):
    folder=HERE.parents[1]/'work'/'signal'/tag
    projection,weights=FILES[tag]
    b=(folder/'signal34.u8').read_bytes()
    require(len(b)==71680 and sha256(b).hexdigest()==projection)
    layer=np.frombuffer(b,'u1')
    require(layer.max()==1)
    # Read only after recovering the output block. The dense matrix is fingerprinted only.
    head=organ.open_layer(layer.reshape(2560,28))
    h=sha256()
    with (folder/'signal34.f32').open('rb') as f:
        for part in iter(lambda:f.read(1048576),b''):
            h.update(part)
    require(h.hexdigest()==weights)
    return head,layer


def check(tag,keep=False):
    # Separate producer and consumer. From here on, the emitter cannot open an
    # authored bank, previously generated signal or media archive through Python.
    raw=list(tasks(True))
    def forbid(event,args):
        if event=='open' and isinstance(args[0],str):
            name=Path(args[0]).name
            if name in ('PAYLOAD.json','WEIGHTS.json','author.py','read10.u8','visual34.u8'):
                raise RuntimeError('unexpected output dependency')
    sys.addaudithook(forbid)
    head,layer=physical(tag)
    require('author' not in sys.modules)
    folder=HERE/'.scratch'
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        media=Path(work)
        if keep:
            media=folder/('rendered_'+tag)
            media.mkdir(mode=0o700)
        result=score.assessment(head,True,Path(work),media,inputs=raw)
    return dict(view=tag,physical=FILES[tag],stream=sha256(layer[OFFSET:OFFSET+NBITS].tobytes()).hexdigest(),
                reads=sha256(b''.join(w.encode('ascii') for w,t in raw)).hexdigest(),
                metrics=result)


if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in FILES:
        raise SystemExit('validate.py parent | linked')
    print(json.dumps(check(sys.argv[1]),indent=1,sort_keys=True))
