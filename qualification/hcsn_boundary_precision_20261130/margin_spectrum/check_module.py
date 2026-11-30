"""Check state handoff, causality, end-to-end BP and direct edits through the ordinary model."""
import io
import json
from pathlib import Path

import torch
from torch import nn

from wall_bank import EditableWallBank


def run():
    torch.manual_seed(18461);torch.set_num_threads(1)
    m=EditableWallBank(4)
    x=torch.rand(7,24,dtype=torch.float64)
    whole,state=m(x); parts=[];carry=None
    for block in (x[:,:1],x[:,1:1],x[:,1:7],x[:,7:18],x[:,18:]):
        v,carry=m(block,carry);parts.append(v)
    delta_stream=(whole-torch.cat(parts,1)).abs().max().item()
    shifted=x.clone();shifted[:,12:]=1-shifted[:,12:]
    prefix=(m(shifted)[0][:,:12]-whole[:,:12]).abs().max().item()
    # Directly average all choices of the five missing bits, as the archived finite-word model does.
    histories=torch.full((3,6),-1.,dtype=m.table.dtype);histories[:,-1]=torch.tensor([0.,.43,1.])
    fraction=torch.where(m.bits[None,:,-1],1-histories[:,-1,None],histories[:,-1,None])
    current=m.low[-1]+(m.high[-1]-m.low[-1])*fraction
    means=m.table.flatten().reshape(32,2).mean(0)
    initial_error=float((m.terminal_walls(histories)-((1-current)*means[0]+current*means[1])).abs().max())
    assert initial_error<1e-12
    src=io.BytesIO();torch.save(m.state_dict(),src);src.seek(0)
    restored=EditableWallBank(4)
    restored.load_state_dict(torch.load(src,weights_only=True))
    replay=(restored(x,state)[0]-m(x,state)[0]).abs().max().item()
    h=m.bits.double()
    old,_=m(h);m.edit_vertex_(35,[0.25,-.75,1.,0.])
    y=m(h)[0][:,-1]-old[:,-1];target=torch.zeros_like(y);target[35]=torch.tensor([.25,-.75,1.,0.])
    vertex=(y-target).abs().max().item()
    full_values=torch.randn(64,4,dtype=torch.float64)
    m.set_vertex_values_(full_values)
    written=(m(h)[0][:,-1]-full_values).abs().max().item()
    sender=nn.Linear(3,1,dtype=torch.float64)
    stimulus=torch.randn(7,24,3,dtype=torch.float64)
    def objective():
        return (m(sender(stimulus).squeeze(-1).sigmoid())[0]-x.unsqueeze(-1)).square().mean()
    loss=objective();loss.backward()
    sender_derivative=float(sender.weight.grad[0,0])
    eps=1e-5
    with torch.no_grad():
        saved=sender.weight[0,0].item()
        sender.weight[0,0]=saved+eps;hi=objective().item()
        sender.weight[0,0]=saved-eps;lo=objective().item()
        sender.weight[0,0]=saved
    fd=(hi-lo)/(2*eps)
    update=torch.optim.SGD([*sender.parameters(),*m.parameters()],lr=.01)
    update.step();after=objective().item()
    assert max(delta_stream,prefix,replay,vertex,written)<1e-8
    assert abs(fd-sender_derivative)<1e-7 and after<loss.item()
    result=dict(stream_output_error=delta_stream,stream_state_error=(carry-state).abs().max().item(),
        future_to_past_leakage=prefix,first_tick_literal_half_padding_error=initial_error,cold_weight_replay_error=replay,one_edit_all_contexts_error=vertex,
        all_outputs_direct_write_error=written,bp_sender_grad=sender_derivative,finite_difference=fd,
        initial_loss=loss.item(),after_one_sgd_update=after,torch=str(torch.__version__))
    Path(__file__).with_name("module_check.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    run()
