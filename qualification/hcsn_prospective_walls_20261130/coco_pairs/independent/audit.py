"""Independent COCO harness audit on construction-only fixtures. No cohort/held files."""
import argparse
import ast
import hashlib
import itertools
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
import torch
from physics import run as physics

def brute(rank,positive,k):
    # Exact tie-order average by enumeration, independent of the evaluator's counting formulas.
    groups=[np.where(rank==u)[0].tolist() for u in sorted(set(rank),reverse=True)]
    good,total=0,0
    for seq in itertools.product(*(itertools.permutations(g) for g in groups)):
        selected=list(itertools.chain.from_iterable(seq))[:k]
        good+=int(any(positive[i] for i in selected));total+=1
    return good/total

def ranks(fit):
    cases=[np.zeros((4,7)),np.vstack((np.ones(7),np.zeros((3,7)))),np.array([[2,2,2,1,0,2,1],[1,2,0,2,2,2,2],[2,1,2,2,0,1,0],[0,3,2,0,1,1,0]])]
    owner=np.array([0,0,0,1,2,2,3])
    max_error=0;macro_difference=0
    for s in cases:
        computed=fit.scores(np.eye(4),s.T,owner)
        for j,k in enumerate((1,5,10)):
            im=np.array([brute(s[i],owner==i,k) for i in range(4)])
            tc=np.array([brute(s[:,l],np.arange(4)==o,k) for l,o in enumerate(owner)])
            tx=np.array([tc[owner==i].mean() for i in range(4)])
            max_error=max(max_error,abs(computed['image_to_text'][j]-im.mean()),
                          abs(computed['text_to_image'][j]-tx.mean()),
                          float(abs(computed['per_image'][:,j]-(im+tx)/2).max()))
            macro_difference=max(macro_difference,abs(tc.mean()-tx.mean()))
            if 'text_to_image_caption_weighted' in computed:
                max_error=max(max_error,abs(computed['text_to_image_caption_weighted'][j]-tc.mean()))
    assert max_error<1e-12
    return dict(max_error_against_exhaustive_tie_permutations=float(max_error),
            largest_caption_vs_image_macro_on_fixture=float(macro_difference))

def causal(model,quotes):
    torch.manual_seed(71679);out=[]
    mask=torch.tensor([[True,True,True,False,False,False],[True,True,False,False,False,False]])
    x=torch.randn(2,6,3)
    for body in (model.PricedCell(3,False,quotes),model.PricedCell(3,True,quotes),model.LIF(3)):
        xg=x.clone().requires_grad_();raw=body(xg,mask)
        v=torch.randn_like(xg)*30;perturbed=body(torch.where(mask[:,:,None],x,v),mask)
        g=torch.autograd.grad(raw.sum(),xg)[0];assert (g[~mask]==0).all()
        gap=float((perturbed-raw).abs().max().detach());assert gap==0
        compressed=max(float((body(x[i:i+1][...,mask[i],:],torch.ones(1,int(mask[i].sum()),dtype=torch.bool))-raw[i:i+1]).abs().max().detach()) for i in range(2))
        assert compressed<2e-6
        out.append(dict(model=type(body).__name__,cut=getattr(body,'cut',None),mask_state_error=gap,compressed_error=compressed))
    tower={}
    for arm in ('price','price_off','lif','transformer'):
        net=model.Tower('text',arm,10,quotes);net.eval()
        toks=torch.zeros(3,24,dtype=torch.long);toks[:,:3]=torch.tensor([2,3,4])
        vals=net(toks);(vals[:,0]*torch.tensor([1.,2.,3.])).sum().backward()
        tailgrad=float(net.pos.grad[3:].abs().max());padgrad=float(net.encode.weight.grad[0].abs().max())
        assert tailgrad==0 and padgrad==0
        active_grad=sum(p.numel() for p in net.parameters() if p.grad is not None)
        with torch.no_grad():
            net.pos[3:]+=torch.randn_like(net.pos[3:])*9
            alt=net(toks);empty=net(torch.zeros_like(toks))
        err=float((vals-alt).abs().max().detach());assert err<2e-6
        tower[arm]=dict(right_pad_positional_change=err,pad_position_gradient=tailgrad,pad_token_gradient=padgrad,
            empty_caption_finite=bool(torch.isfinite(empty).all()),nominal_parameters=sum(p.numel() for p in net.parameters()),
            gradient_connected_parameters=active_grad,declared_trainable_parameters=sum(p.numel() for p in net.parameters() if p.requires_grad))
    return dict(body=out,tower=tower)

def guard_original(source):
    tree=ast.parse((source/'score.py').read_text())
    pattern="seal['steps'] != 256"
    nodes=[n for n in ast.walk(tree) if isinstance(n,ast.If) and ast.unparse(n.test).startswith(pattern)]
    if not nodes:return dict(status='original guard replaced; inspect or use new strict guard test')
    expression=compile(ast.Expression(nodes[0].test),'<original scoring guard>','eval')
    with tempfile.TemporaryDirectory() as t:
        w=Path(t)/'fixture.pt';w.write_bytes(b'deterministic synthetic checkpoint')
        baseline=dict(steps=256,selected=64,arm='price',seed=17,curves=[{'step':64,'dev':{'mean':[0,.5,0]}},
            {'step':128,'dev':{'mean':[0,.3,0]}},{'step':256,'dev':{'mean':[0,.4,0]}}],
            selected_sha256=hashlib.sha256(w.read_bytes()).hexdigest())
        malformed=[dict(arm='lif',seed=73),dict(selected=128),
                   dict(curves=[{'step':128}]*3),dict(cohort_sha256='wrong-input')]
        results=[bool(eval(expression,dict(seal={**baseline,**bad},w=w,hashlib=hashlib))) for bad in malformed]
        assert results==[False]*len(malformed)
    return dict(rejected_by_actual_code=results,fixtures=['different identity','wrong selection','invalid budgets','different input'],
                status='original guard accepted all four malformed fixtures')

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--result',type=Path,required=True)
    a=p.parse_args();src=a.source.resolve();sys.path.insert(0,str(src))
    import model,fit
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    # Only the five named programs and two endpoints' price quotes are read.
    quotes=json.loads((src/'quotes.json').read_text())
    dig={name:hashlib.sha256((src/name).read_bytes()).hexdigest() for name in ['model.py','fit.py','score.py','inputs.py','panel.py','quotes.json']}
    record=dict(source_sha256=dig,torch=str(torch.__version__),physics=physics(model,quotes),
            retrieval=ranks(fit),time_masks=causal(model,quotes),old_seal_test=guard_original(src))
    a.result.write_text(json.dumps(record,indent=2)+'\n')
if __name__=='__main__':main()
