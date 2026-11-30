"""Validate model parameters from native checkpoints or the portable bound archive."""
import hashlib
from io import BytesIO
import json
import struct
from zipfile import ZipFile
import torch
from seal import HERE,WORK,sha


def tensor_signature(state):
    h=hashlib.sha256()
    for name in sorted(state):
        t=state[name].detach().cpu().contiguous()
        header=json.dumps([name,str(t.dtype),list(t.shape)],separators=(',',':')).encode()
        h.update(struct.pack('>I',len(header)));h.update(header);h.update(t.numpy().tobytes())
    return h.hexdigest()


def load_state(net,name,selection):
    src=WORK/name/'selected.pt'
    if src.is_file():
        assert sha(src)==selection['selected_sha']
        state=torch.load(src,map_location='cpu',weights_only=True)
    else:
        location=HERE/'selected-weights.zip'
        with ZipFile(location) as z:
            meta=json.loads(z.read('manifest.json'))[name]
            assert meta['full_selected_pt_sha256']==selection['selected_sha']
            raw=z.read(name+'.pt');assert hashlib.sha256(raw).hexdigest()==meta['parameter_file_sha256']
            parameters=torch.load(BytesIO(raw),map_location='cpu',weights_only=True)
            assert set(parameters)=={k for k,v in net.named_parameters()}
            state={**dict(net.named_buffers()),**parameters}
    assert tensor_signature(state)==selection['selected_tensor_sha256']
    net.load_state_dict(state)
    return net
