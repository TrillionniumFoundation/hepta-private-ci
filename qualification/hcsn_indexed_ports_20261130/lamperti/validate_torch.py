"""Validate price quadrature and a differentiable two-contract boundary transmission."""
import json
from pathlib import Path
import sys
import torch
from torch_rollover import RolloverCountCell,RolloverBoundaryPair


def test(table,reference,device):
    def t(x):
        return torch.tensor(x,dtype=torch.float64,device=device)
    p=reference['parameters'];x=t(p['x'])
    d,dead,time,a,ke,kp,mu=[t(p[key]) for key in ('d','dead','horizon','a0','kappa_e','kappa_p','mu')]
    ke.requires_grad_();kp.requires_grad_()
    unit=RolloverCountCell(table).to(device)
    errors=[]
    for n in [1,2,3]:
        probability=unit(x,d,dead,time,a,ke,kp,mu,n)
        grad=torch.autograd.grad(probability,[ke,kp])
        expected=reference['count_tails'][n-1]
        errors.append([abs(probability.item()-expected['tail']),abs(grad[0].item()-expected['d_equity_gain']),
                       abs(grad[1].item()-expected['d_put_gain'])])
    assert max(max(row) for row in errors)<3.e-7
    module=RolloverBoundaryPair(table).to(device)
    first=t([.15,.35,.65,.94]);first.requires_grad_()
    upstream_v=t([1.31,1.45,1.25,1.8]);upstream_v.requires_grad_()
    weights=t([.6,-.21,.83,-.34])
    score=lambda:(weights*module(first,upstream_v)[1]).sum()
    params=[('sender_margin',first),('receiver_asset',upstream_v)]+list(module.named_parameters())
    gs=torch.autograd.grad(score(),[p for _,p in params])
    derivative={}
    for (key,parameter),g in zip(params,gs):
        direction=t([.3,.5,-.21,.79]) if parameter.ndim else t(1.)
        h=2.e-5
        with torch.no_grad():
            base=parameter.clone()
            parameter.copy_(base+h*direction);plus=score().item()
            parameter.copy_(base-h*direction);minus=score().item()
            parameter.copy_(base)
        analytic=(g*direction).sum().item();fd=(plus-minus)/(2*h)
        assert abs(fd-analytic)<3.e-8
        derivative[key]=dict(autograd=analytic,finite_difference=fd,absolute_difference=abs(fd-analytic))
    walls,tails=module(first,upstream_v)
    return dict(device=str(device),original_integral_errors=errors,through_two_contracts=derivative,
                receiver_actual_walls=(walls*table['boundary']).detach().cpu().tolist(),
                receiver_tails=tails.detach().cpu().tolist())


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    table=json.loads((root/'price_table.json').read_text());ref=json.loads((root/'results.json').read_text())
    devices=['cpu']+(['cuda'] if torch.cuda.is_available() else [])
    out=dict(torch=str(torch.__version__),gpu=torch.cuda.get_device_name(0) if 'cuda' in devices else None,
             results=[test(table,ref,d) for d in devices])
    Path(sys.argv[1]).write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out),flush=True)
