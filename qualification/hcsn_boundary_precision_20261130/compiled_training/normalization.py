"""Can task loss identify prices or endpoint parameters after full gain normalization?"""
import json
from pathlib import Path
from train import DTYPE, EditableWallBank, torch, characters

def evaluate():
    torch.set_num_threads(1)
    torch.manual_seed(98321)
    net=EditableWallBank(7)
    for name in ("table","low","high"):getattr(net,name).requires_grad_(True)
    inputs=torch.rand(12,6,dtype=DTYPE)
    cotangent=torch.randn(12,7,dtype=DTYPE)/12
    params=[net.table,net.low,net.high]; out={}
    def graph(live):
        g=net.terminal_walls(torch.zeros(1,6,dtype=DTYPE))[0]@net.sign[:,1:]
        f=(net.terminal_walls(inputs)@net.sign[:,1:])/(g if live else g.detach())
        return net.readout(f),float(g.abs().min().detach())
    for live in (False,True):
        logits,mingain=graph(live)
        grads=torch.autograd.grad((logits*cotangent).sum(),params)
        out["recompute" if live else "stop_gradient"]=dict(
             price_gradient_max=float(grads[0].abs().max()),
             low_gradient_max=float(grads[1].abs().max()),high_gradient_max=float(grads[2].abs().max()),
             minimum_abs_gain=mingain)
    with torch.no_grad():
        original,_=graph(True)
        net.table.add_(.002*torch.randn_like(net.table))
        net.low.copy_((net.low.logit()+.01*torch.randn_like(net.low)).sigmoid())
        net.high.copy_((net.high.logit()+.01*torch.randn_like(net.high)).sigmoid())
        after,m=graph(True)
        frozen=(net.terminal_walls(inputs)@net.sign[:,1:])/net.gain
        literal=net.readout(characters(inputs))
        out['finite_perturbation']=dict(
            minimum_abs_gain=m,relative_endpoint_order_preserved=bool(torch.all(net.low<net.high)),
            live_normalization_max_change=float((after-original).abs().max()),
            frozen_denominator_max_change=float((net.readout(frozen)-original).abs().max()),
            new_analytic_oracle_max_error=float((after-literal).abs().max()))
    return out

if __name__=="__main__":
    val=evaluate()
    assert max(val["recompute"][k] for k in ("price_gradient_max","low_gradient_max","high_gradient_max"))<1.e-6
    assert val['finite_perturbation']['live_normalization_max_change']<1.e-8
    Path(__file__).with_name("normalization.json").write_text(json.dumps(val,indent=1)+"\n")
