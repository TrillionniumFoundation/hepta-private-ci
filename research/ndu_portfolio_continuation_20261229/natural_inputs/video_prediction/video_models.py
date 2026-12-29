"""Context frames become actual HCSN states; future frames are generated freely."""
from dataclasses import asdict
from pathlib import Path
import sys

import torch
from torch import nn

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'image_reconstruction'))
from image_models import pinned_types, gradients, changes
from text_models import UPSTREAM_SHA256

ARCHITECTURE=dict(context_frames=4,future_frames=4,height=32,width=32,channels=3,
    hcsn_width=32,hcsn_layers=2,row_input_dim=96,decoder_width=64,mlp_width=14,
    dt_min=.05,dt_max=1.,dtype='float32',generation='four free-running outputs; no teacher forcing')


def row_events(frames):
    if frames.ndim!=5 or list(frames.shape[2:])!=[3,32,32]:
        raise ValueError('expected [batch,time,3,32,32] real frame tensor')
    return frames.permute(0,1,3,4,2).reshape(frames.shape[0],frames.shape[1]*32,96)


class HCSNVideo(nn.Module):
    def __init__(self,types):
        super().__init__();Config,Stem=types
        config=Config(width=32,layers=2,input_dim=96,vocab_size=256,heads={},dt_min=.05,dt_max=1.)
        self.stem=Stem(config)
        for site in (self.stem.blocks[-1].gate,self.stem.blocks[-1].out):
            site.requires_grad_(False)
        self.decoder=nn.Sequential(nn.Linear(128,64),nn.Tanh(),nn.Linear(64,3072),nn.Sigmoid())
        self.configuration=dict(kind='hcsn_state',architecture=ARCHITECTURE,hcsn_config=asdict(config),
            upstream_sha256=UPSTREAM_SHA256,decoder_input='actual b/ready states of both layers only',
            evolution='same pinned HCSN stem consumes each predicted frame with prior actual state; no detach')

    def decode(self,state):
        if len(state)!=4 or any(t.ndim!=2 or t.shape[-1]!=32 for t in state):
            raise ValueError('four actual HCSN [batch,32] states required')
        return self.decoder(2*torch.cat(state,dim=-1)-1).reshape(-1,3,32,32)

    def encode(self,context,trace=False):
        if context.shape[1]!=4:raise ValueError('exactly four observed frames required')
        output=self.stem(row_events(context),return_edit_cache=trace)
        states=[tensor for pair in output['state'] for tensor in pair]
        return dict(states=states,encoded=output['cache']['embedding'] if trace else None)

    def advance(self,state,predicted_frame):
        pairs=[(state[0],state[1]),(state[2],state[3])]
        result=self.stem(row_events(predicted_frame[:,None]),state=pairs)
        return [tensor for pair in result['state'] for tensor in pair]

    def rollout(self,state,trace=False):
        predictions=[];trajectory=[]
        for horizon in range(4):
            trajectory.append(state);frame=self.decode(state);predictions.append(frame)
            if horizon<3:state=self.advance(state,frame)
        return dict(prediction=torch.stack(predictions,dim=1),trajectory=trajectory,
            generated_frames=predictions if trace else None)

    def forward(self,context,trace=False):
        encoded=self.encode(context,trace);result=self.rollout(encoded['states'],trace)
        return dict(result,states=encoded['states'],encoded=encoded['encoded'])


class MLPVideo(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder=nn.Linear(4*3072,14);self.body=nn.Linear(14,14);self.decoder=nn.Linear(14,3072)
        self.configuration=dict(kind='mlp',architecture=ARCHITECTURE,
            decoder_input='14-dimensional actual MLP recurrent latent only',
            evolution='same tanh body advances latent between outputs; original context is not retained externally')

    def decode(self,state):
        if len(state)!=1 or state[0].ndim!=2 or state[0].shape[-1]!=14:
            raise ValueError('one actual MLP [batch,14] state required')
        return torch.sigmoid(self.decoder(state[0])).reshape(-1,3,32,32)

    def encode(self,context,trace=False):
        if list(context.shape[1:])!=[4,3,32,32]:raise ValueError('four context frames required')
        encoded=torch.tanh(self.encoder(context.reshape(context.shape[0],-1)))
        state=torch.tanh(self.body(encoded))
        return dict(states=[state],encoded=encoded if trace else None)

    def rollout(self,state,trace=False):
        predictions=[];trajectory=[]
        for horizon in range(4):
            trajectory.append(state);predictions.append(self.decode(state))
            if horizon<3:state=[torch.tanh(self.body(state[0]))]
        return dict(prediction=torch.stack(predictions,dim=1),trajectory=trajectory,
            generated_frames=predictions if trace else None)

    def forward(self,context,trace=False):
        encoded=self.encode(context,trace);result=self.rollout(encoded['states'],trace)
        return dict(result,states=encoded['states'],encoded=encoded['encoded'])


def make_model(kind,types):
    if kind=='hcsn_state':return HCSNVideo(types)
    if kind=='mlp':return MLPVideo()
    raise ValueError('unknown video model')


def parameter_manifest(model):
    items=[dict(name=name,parameters=value.numel(),trainable=value.requires_grad) for name,value in model.named_parameters()]
    allocated=sum(x['parameters'] for x in items);active=sum(x['parameters'] for x in items if x['trainable'])
    hcsn=isinstance(model,HCSNVideo)
    if (allocated,active)!=((219488,217376) if hcsn else (218336,218336)):
        raise ValueError('actual video parameter count differs from frozen architecture')
    return dict(allocated_parameters=allocated,active_parameters=active,tensors=items,
        dense_forward_macs_per_context_and_four_outputs=3342336 if hcsn else 344848,
        inactive_terminal_gate_out_macs=458752 if hcsn else 0,
        cost_scope='Context encoding and all four free-running frame heads, including three HCSN predicted-frame advances; excludes scans, nonlinearities, backward and overhead')
