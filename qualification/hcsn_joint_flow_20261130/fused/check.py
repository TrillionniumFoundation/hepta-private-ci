import copy
import json
from pathlib import Path
import sys
import torch

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs'
sys.path.insert(0,str(BASE/'wallonly'))
from net import Population
from fused import FusedPopulation,load

def run():
    rows=[]
    quotes=json.loads((BASE/'quotes.json').read_text())
    torch.set_num_threads(1)
    for dtype in [torch.float64,torch.float32]:
        torch.manual_seed(45013)
        p=Population(5,'full',quotes).to(dtype)
        q=FusedPopulation(copy.deepcopy(p))
        mask=torch.ones(3,9,dtype=torch.bool)
        mask[0,1::2]=False;mask[1,:]=False
        u=torch.randn(3,9,5,dtype=dtype,requires_grad=True)
        v=u.detach().clone().requires_grad_()
        target=torch.randn_like(u)
        def get(mod,arg):
            mod.zero_grad(); y=mod(arg,mask);(y*target).sum().backward()
            return y.detach(),dict(x=arg.grad,**{k:p.grad for k,p in mod.named_parameters()})
        a,ga=get(p,u);b,gb=get(q,v)
        errors={k:float((ga[k]-gb[k]).abs().max()) for k in ga}
        dy=float((a-b).abs().max())
        limit=2e-11 if dtype==torch.float64 else 3e-5
        assert dy<limit and max(errors.values())<limit,(dy,errors)
        row=dict(dtype=str(dtype),forward=dy,grad=errors)
        if dtype==torch.float64:
            vec=torch.randn_like(u);vec/=vec.norm()
            h=1e-5
            with torch.no_grad():
                diff=float(((q(u+h*vec,mask)-q(u-h*vec,mask))*target).sum()/(2*h))
            row['direction_error']=abs(diff-float((gb['x']*vec).sum()))
            assert row['direction_error']<3e-8
        rows.append(row)
    (HERE/'checks.json').write_text(json.dumps(rows,indent=2)+'\n')
    print(rows)
if __name__=='__main__':
    run()
