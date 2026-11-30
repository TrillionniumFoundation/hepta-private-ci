"""Independent prefix, layer-dependency, binary transmission, and gradient checks at true trunk scale."""
import argparse
import json
from pathlib import Path
import torch
from wiki_model import Big,D,T,V
from lm import table_tensor


def verify(table):
    result={}
    torch.manual_seed(9401)
    x=torch.randint(V,(3,T))
    for arm in ("physical","reference","lif","transformer"):
        torch.manual_seed(17)
        m=Big(arm,table)
        d={"parameters":sum(p.numel() for p in m.parameters()),"block_parameters":sum(p.numel() for p in m.blocks.parameters())}
        embed=m.embed(x).detach().requires_grad_(True)
        z=m.head(m.norm(m.blocks(embed+m.pos)))
        grad=torch.autograd.grad(z[:,15].square().sum(),embed)[0]
        d["future_embedding_gradient"]=float(grad[:,16:].abs().max())
        assert d["future_embedding_gradient"]==0
        m.zero_grad()
        m(x).square().mean().backward()
        d["block_param_grad_l2"]=[sum(float(p.grad.detach().double().square().sum()) for p in block.parameters() if p.grad is not None)**.5 for block in m.blocks]
        assert min(d["block_param_grad_l2"])>0
        with torch.no_grad():
            xx=x.clone();xx[:,16:]=(xx[:,16:]+73)%V
            d["suffix_max_logit_difference"]=float((m(x)[:,:16]-m(xx)[:,:16]).abs().max())
            assert d["suffix_max_logit_difference"]<1e-5
            h=m.blocks[0].register_forward_hook(lambda mod,args,out:torch.zeros_like(out))
            d["zero_first_wire_input_difference"]=float((m(x)-m((x+7)%V)).abs().max());h.remove()
            assert d["zero_first_wire_input_difference"]==0
        if arm=="lif":
            wires=[]
            def observe(mod,args):wires.append(torch.unique(args[0]).tolist())
            handle=m.blocks[0].mix.register_forward_pre_hook(observe)
            with torch.no_grad():m(x)
            handle.remove();d["first_layer_distinct_wire_values"]=wires[0]
            assert wires[0]==[0.,1.]
        result[arm]=d
    assert max(q["parameters"] for q in result.values())/min(q["parameters"] for q in result.values())<1.05
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("table",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    a.out.write_text(json.dumps(verify(table_tensor(json.loads(a.table.read_text()))),sort_keys=True,indent=2)+"\n")
