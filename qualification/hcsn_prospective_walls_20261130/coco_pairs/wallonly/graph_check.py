"""Intervene at the strict port and verify the exported and received quantities."""
import json
from pathlib import Path
import torch
from net import GAIN,MODES,ROOT,WallPair
HERE=Path(__file__).resolve().parent


def main():
    out={}
    for mode in MODES:
        torch.manual_seed(17)
        model=WallPair(mode,2048,json.loads((ROOT/'quotes.json').read_text())).eval()
        tokens=torch.tensor([[8,10,12,16,5,7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],
                             [5,7,6,2,8,9,4,6,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]])
        net=model.txt;captured={}
        def post(key):
            def store(_,args,output):captured[key]=output.detach().clone()
            return store
        def pre(key):
            def store(_,args):captured[key]=args[0].detach().clone()
            return store
        handles=[net.first.register_forward_hook(post('w1')),net.link.register_forward_pre_hook(pre('link_in')),
                 net.second.register_forward_pre_hook(pre('second_in')),net.second.register_forward_hook(post('w2')),
                 net.readout.register_forward_pre_hook(pre('read_in'))]
        baseline=net(tokens)
        for h in handles:h.remove()
        mask=tokens!=0
        w1err=(captured['link_in']-captured['w1']/GAIN).abs().max().item()
        w2err=(captured['second_in']-net.link(captured['w1']/GAIN)).abs().max().item()
        pool=(mask[:,:,None]*captured['w2']).sum(1)/(GAIN*mask.sum(1,keepdim=True))
        headerr=(pool-captured['read_in']).abs().max().item()
        pred=torch.nn.functional.normalize(net.readout(pool),dim=-1)
        assert w1err==w2err==headerr==0. and (pred-baseline).abs().max()<1e-6
        # If the lower wall is clamped, changing all source tokens cannot change the output.
        h=net.first.register_forward_hook(lambda _,args,v:torch.zeros_like(v))
        new=tokens.clone();new[mask]=1
        blocked=(net(tokens)-net(new)).abs().max().item();h.remove()
        assert blocked==0.
        # Hostile padded feature values must be unable to change physical state or pooled result.
        f=torch.randn(2,24,32);g=f.clone();g[~mask]=torch.randn_like(g[~mask])*100
        pad=(net.first(f,mask)-net.first(g,mask)).abs().max().item()
        assert pad==0.
        # Direct physical witness: with identical inputs, turn off put force; all
        # initial emitted walls agree and later walls can differ only via hidden transport.
        seq=torch.sin(torch.arange(24*32).reshape(1,24,32)*.013)
        keep=torch.ones(1,24,dtype=torch.bool)
        saved=net.first.mode;net.first.mode='full';full=net.first(seq,keep)
        net.first.mode='no_put';cut=net.first(seq,keep);net.first.mode=saved
        gap=(full-cut).abs().max(-1).values.squeeze()
        assert gap[0]==0 and gap[1:].max()>1e-6
        ag=(baseline[:,0].sum()+baseline[:,3].sum())
        active={k:v for k,v in net.named_parameters() if 'gain_' in k and v.requires_grad}
        grads=torch.autograd.grad(ag,list(active.values()),allow_unused=True)
        out[mode]=dict(port_error=w1err,second_input_error=w2err,pool_error=headerr,clamped_port_output_change=blocked,
                       padded_input_wall_change=pad,first_wall_full_minus_no_put=float(gap[0]),later_max=float(gap[1:].max().detach()),
                       gradient={k:None if v is None else float(v.norm()) for k,v in zip(active,grads)})
    (HERE/'graph-check.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    torch.set_num_threads(1);main()
