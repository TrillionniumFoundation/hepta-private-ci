"""Export only the source B coordinates for private exact-real verification."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np

cfg=json.load(sys.stdin)
data=Path(cfg['adapter']).read_bytes()
sha=hashlib.sha256(data).hexdigest()
assert sha=='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
n=int.from_bytes(data[:8],'little');head=json.loads(data[8:8+n])
key='model.scorer.1.B';item=head[key]
assert item['dtype']=='F32'and item['shape']==[4,2]
lo,hi=item['data_offsets']
b=np.frombuffer(data[8+n+lo:8+n+hi],dtype='<f4').reshape(4,2)
record=dict(schema='hepta.wsp.fixed-source-b.v1',adapter_sha256=sha,
            tensor=key,rows=b.astype('float64').tolist())
path=Path(sys.argv[1])/'basis.json'
path.write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(dict(basis_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),rows=4,cols=2)))
