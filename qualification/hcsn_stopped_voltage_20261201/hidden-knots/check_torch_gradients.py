"""Check all ten gradient coordinates against independent PyTorch automatic BP."""
import json
import sys
from math import pi
from pathlib import Path
import numpy as np
import torch



def main():
    torch.set_num_threads(1)
    if len(sys.argv)>2:
        archive=np.load(sys.argv[2],allow_pickle=False)
        raw,loss,grad=archive["theta"],float(archive["loss"]),archive["gradient"]
        input_x,times,seen=archive["x"],archive["t"],archive["seen"]
    else:
        from hidden_terminal import TRUE_W,generate,objective
        data,_,_=generate(18529,17)
        raw=np.r_[[-.34,.31],(TRUE_W*.75).ravel()]
        loss,grad=objective(raw,data)
        input_x,times,seen=data.x,data.t,data.seen
    z=torch.tensor(raw,dtype=torch.float64,requires_grad=True)
    t=torch.from_numpy(times)
    x=torch.from_numpy(input_x)
    h=torch.column_stack((torch.ones_like(x),x,*[torch.relu(x-z[i]) for i in range(2)]))
    u,v=(h @ z[2:].reshape(4,2)).exp().T
    u=u[:,None];v=v[:,None]
    A=torch.special.log_ndtr((u-v*t)/t.sqrt())
    B=2*u*v+torch.special.log_ndtr(-(u+v*t)/t.sqrt())
    ls=A+(-(B-A).clamp_max(-1e-15).expm1()).log()
    lf=u.log()-.5*np.log(2*pi)-1.5*t.log()-(u-v*t).square()/(2*t)
    tl=-torch.where(torch.from_numpy(seen),lf,ls).mean()
    tl.backward()
    result=dict(torch=torch.__version__,dtype="float64",rows=t.numel(),loss_error=abs(tl.item()-loss),
                max_grad_error=float(np.max(abs(z.grad.numpy()-grad))),reverse_mode=z.grad.tolist(),
                implementation=grad.tolist())
    assert result["loss_error"]<1e-12 and result["max_grad_error"]<1e-12
    text=json.dumps(result,indent=2)+"\n"
    if len(sys.argv)>1:
        Path(sys.argv[1]).write_text(text)
    print(text)


if __name__=="__main__":
    main()
