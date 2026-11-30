"""Extract the upstream fixed panels after rechecking the complete official byte streams."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
import torch
root=Path(__file__).resolve().parent
manifest=json.loads((root.parent/'manifest.json').read_text())['partitions']
data=Path(sys.argv[1]);rows={}
for part in ('validation','test'):
    b=(data/(part+'.bytes')).read_bytes();assert hashlib.sha256(b).hexdigest()==manifest[part]['stream_sha256']
    blocks=torch.from_numpy(np.frombuffer(b,dtype='uint8').copy()).unfold(0,22,21)
    pos=torch.linspace(0,len(blocks)-1,512).round().long()
    rows[part]=blocks[pos].numpy()
np.savez_compressed(root/'fixed-panels.npz',**rows)
print(hashlib.sha256((root/'fixed-panels.npz').read_bytes()).hexdigest())
