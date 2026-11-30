"""Check gradients, repeated hits, batching, serialization and a fit on raw CMU-MOSI observations."""
import argparse
import json
from pathlib import Path
import tempfile

import numpy as np
import torch
from torch.nn import functional as F
from network import HeptaContinuousSpikingNetwork


def main(table,panel,contract='shared_wall_put'):
    torch.set_num_threads(1);torch.manual_seed(81306)
    table=json.loads(table.read_bytes())
    m=HeptaContinuousSpikingNetwork(3,4,1,depth=3,table=table,contract=contract)
    data=np.load(panel);ids=np.flatnonzero(data['partition']==0)[:32]
    # Three actual training observations per utterance, with no held-video use or random labels.
    x=np.stack([(data['text'][ids]!=0).sum(1)/64,data['audio'][ids,0,0],data['face'][ids,0,0]],axis=1)
    x=torch.from_numpy(x).double();y=torch.from_numpy(data['y'][ids]).double().unsqueeze(-1)
    xs=x[:5].clone().requires_grad_(True)
    trace=m(xs);assert trace.boundary.shape==(5,3,4)
    assert torch.all(trace.at_least_two<=trace.at_least_one+1e-15)
    assert torch.all((trace.at_least_one>=0)&(trace.at_least_one<=1))
    one_by_one=torch.stack([m(v).prediction for v in xs])
    batch_error=float((one_by_one-trace.prediction).abs().max().detach())
    assert batch_error<1e-12
    assert torch.autograd.gradcheck(lambda a:m(a).prediction,(xs,),eps=1e-5,atol=1e-8,rtol=1e-5)
    assert torch.allclose(m(xs.float()).prediction,trace.prediction,atol=1e-7,rtol=1e-6)
    try:m.cell.coordinate(torch.tensor(table['knots'][-1]+.000001,dtype=torch.float64),torch.tensor(.22),torch.tensor(.025),torch.tensor(.018))
    except ValueError:pass
    else:raise AssertionError('out-of-table endpoint was silently accepted')
    direction={}
    for name,param in m.named_parameters():
        grad=torch.autograd.grad(m(xs).prediction.square().mean(),param)[0]
        vector=torch.randn_like(param);vector/=vector.norm()
        with torch.no_grad():
            origin=param.clone();step=1e-5
            param.copy_(origin+step*vector);up=m(xs).prediction.square().mean().item()
            param.copy_(origin-step*vector);down=m(xs).prediction.square().mean().item()
            param.copy_(origin)
        direction[name]={'autograd':float((grad*vector).sum().detach()),'finite_difference':(up-down)/(2*step)}
    maxdiff=max(abs(z['autograd']-z['finite_difference']) for z in direction.values());assert maxdiff<1e-8
    forced=m(xs,.1)
    assert torch.allclose(forced.at_least_one,torch.ones_like(forced.at_least_one))
    assert torch.all((forced.at_least_two>0)&(forced.at_least_two<1))
    opt=torch.optim.Adam(m.parameters(),lr=.03)
    before=F.mse_loss(m(x).prediction,y).item()
    for _ in range(30):
        opt.zero_grad();loss=F.mse_loss(m(x).prediction,y);loss.backward();opt.step()
    after=F.mse_loss(m(x).prediction,y).item();assert after<before
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'state.pt';torch.save(m.state_dict(),path)
        fresh=HeptaContinuousSpikingNetwork(3,4,1,3,table,contract=contract)
        fresh.load_state_dict(torch.load(path,weights_only=True))
        for a,b in zip(m(x),fresh(x)):assert torch.equal(a,b)
    return dict(input_shape=list(xs.shape),wall_trace_shape=list(trace.boundary.shape),real_training_utterances=len(x),
        loss_before=before,loss_after=after,depth=3,independent_batch_error=batch_error,
        all_parameter_gradients=direction,max_parameter_direction_error=maxdiff,finite_starting_walls=trace.boundary[0].detach().tolist(),
        pre_crossed_one=forced.at_least_one.min().item(),pre_crossed_two_range=[forced.at_least_two.min().item(),forced.at_least_two.max().item()],
        restart_bitwise_equal=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('table',type=Path);p.add_argument('panel',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--contract',choices=['shared_wall_put','original_smooth'],default='shared_wall_put')
    a=p.parse_args();r=main(a.table,a.panel,a.contract);a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
