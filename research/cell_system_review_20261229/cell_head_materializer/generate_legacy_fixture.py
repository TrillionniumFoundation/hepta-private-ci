import hashlib,struct
from pathlib import Path
p=Path("/tmp/hepta_rsi_1596/materializer_e3a_staging/review");p.mkdir(parents=True,exist_ok=True)
cell=b"cell:0"; q=1<<24
b=b"hepta.neuron.cell-head.v1"+struct.pack(">Q",len(cell))+cell+struct.pack(">Q",7)+hashlib.sha256(b"cell-head-test-encoder").digest()
b+=struct.pack(">QQq",3,2,12)
for values in [[q,0,0,0,q,0,q,q,0,0,0,q],[0,0,0,0]]:
 b+=struct.pack(">Q",len(values))+b"".join(struct.pack(">q",v) for v in values)
(p/"LEGACY_HEAD_CANONICAL.bin").write_bytes(b)
print(len(b),hashlib.sha256(b).hexdigest())
