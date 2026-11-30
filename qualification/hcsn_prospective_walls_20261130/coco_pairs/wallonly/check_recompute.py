import json
import torch
from net import WallPair,ROOT
from pathlib import Path
torch.set_num_threads(1)
torch.manual_seed(17)
m=WallPair('full',2048,json.loads((ROOT/'quotes.json').read_text())).train()
v=torch.randn((3,16,12));t=torch.randint(1,2048,(3,24));t[:,16:]=0
def test(flag):
    m.zero_grad(set_to_none=True)
    for tower in (m.img,m.txt):
        tower.first.recompute=flag;tower.second.recompute=flag
    out=m.img(v)@m.txt(t).T
    (out*torch.arange(9).reshape(3,3)).sum().backward()
    return out.detach(),{n:p.grad.detach().clone() for n,p in m.named_parameters() if p.grad is not None}
a,aa=test(False);b,bb=test(True)
assert set(aa)==set(bb)
err=max((aa[k]-bb[k]).abs().max().item() for k in aa);y=(a-b).abs().max().item()
assert y<1e-6 and err<3e-5
(Path(__file__).resolve().parent/'recompute.json').write_text(json.dumps({'forward_max_error':y,'backward_max_error':err,'tested_tensors':len(aa)},indent=2)+'\n')
