"""Package only deployed local edit heads and predeclared development feature probes."""
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import numpy as np
import torch

here=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'independent/alphaedit'))
from study import load_inputs,POSITIONS,SEEDS
with np.load(here.parent/'compact_weights.npz') as weights:
    buf={k:weights[k] for k in weights.files}
with torch.inference_mode():
    torch.set_num_threads(1)
    for seed in SEEDS:
        c=load_inputs(seed,False)
        # 32 old training keys, 32 other dev keys, 8 selected keys and their 20% shrunk inputs.
        model=c['model']
        holder=[]
        h=model.img.readout.register_forward_pre_hook(lambda _,args:holder.append(args[0].clone()))
        model.img(c['images'][2048+POSITIONS]*.8)
        h.remove()
        others=np.setdiff1d(np.arange(256),POSITIONS)[:32]
        key=torch.cat([c['keys'][:32],c['keys'][2048+others],c['keys'][2048+POSITIONS],holder[0]])
        l=model.img.readout
        buf.update({f'key_{seed}':key.numpy(),f'W_{seed}':l.weight.numpy(),f'b_{seed}':l.bias.numpy()})
f=io.BytesIO(); np.savez_compressed(f,**buf); raw=f.getvalue()
template=(here/'task_template.py').read_text()
src=template.replace('__PACKED_B64__',base64.b64encode(raw).decode()).replace('__PACKED_SHA__',hashlib.sha256(raw).hexdigest())
out=Path(sys.argv[2]);out.write_text(src)
print(json.dumps(dict(bytes=out.stat().st_size,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
    packed_data_sha256=hashlib.sha256(raw).hexdigest())))
