"""Generate deterministic FP64 full-geometry reference values, independent of the T4 request."""
import json
from pathlib import Path
import torch
import count_gpu as stage

torch.set_num_threads(1)
rows=[]
for geometry in [(4,8,16,6,4),(8,32,32,8,6),(12,64,32,12,8)]:
    data,params=stage.generate(geometry,'cpu',torch.float64)
    y1,l1,g1=stage.gradients('cpu',stage.exact,data,params)
    y2,l2,g2=stage.gradients('cpu',stage.normal,data,params)
    rows.append(dict(shape=list(geometry),exact_brier=l1.item(),normal_brier=l2.item(),
                     mean_absolute_tail_difference=(y1-y2).abs().mean().item(),
                     max_absolute_tail_difference=(y1-y2).abs().max().item(),
                     mean_tails_exact=y1.mean(dim=(0,1,2)).tolist(),mean_tails_normal=y2.mean(dim=(0,1,2)).tolist(),
                     grad_relative_l2=[((a-b).norm()/a.norm()).item() for a,b in zip(g1,g2)],
                     exact_gradient_norms=[g.norm().item() for g in g1]))
Path('full-reference.json').write_text(json.dumps(dict(device='cpu',dtype='torch.float64',torch=str(torch.__version__),task='Deterministic forward and recurrent gradient references; no timing',rows=rows),indent=2,allow_nan=False)+'\n')
