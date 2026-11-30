"""Causal PyTorch readout of 64 continuous physical six-step terminal walls."""
from pathlib import Path
import json

import torch
from torch import nn


class EditableWallBank(nn.Module):
    """One scalar input per tick, one terminal-wall bank and an editable affine readout.

    Inputs are probabilities in [0,1]. A differentiable encoder can supply them by sigmoid.
    The physical process is restarted over each six-tick receptive field. The streaming
    state contains five past inputs; −1 marks a tick before the start of the stream. Use the full finite-volume cell for persistent
    within-cell population/refractory state over longer horizons.
    """
    def __init__(self, outputs, source=None, dtype=torch.float64):
        super().__init__()
        root = Path(source) if source else Path(__file__).resolve().parent
        q = json.loads((root/"tables.json").read_text())
        c = json.loads((root/"conditioning.json").read_text())
        self.register_buffer("table", (torch.tensor(q["full"],dtype=dtype)-q["center"]).reshape(8,8)/q["scale"])
        self.register_buffer("low", torch.tensor(c["low"],dtype=dtype))
        self.register_buffer("high", torch.tensor(c["high"],dtype=dtype))
        idx = torch.arange(64)
        bits = ((idx[:,None] >> torch.arange(5,-1,-1)) & 1).bool()
        self.register_buffer("bits",bits)
        sign = 1-2*(bits.sum(1)[idx[:,None]&idx] % 2)
        self.register_buffer("sign",sign.to(dtype))
        gain = self.terminal_walls(torch.zeros(1,6,dtype=dtype))[0] @ self.sign
        if not torch.all(gain[1:].abs()>1e-10):
            raise ValueError("at least one required nonconstant mode is absent")
        self.register_buffer("gain",gain[1:])
        self.readout = nn.Linear(63,outputs,bias=True,dtype=dtype)

    def _three_words(self,probs):
        bits=self.bits[:8,-3:]
        return torch.where(bits,probs.unsqueeze(-2),1-probs.unsqueeze(-2)).prod(-1)

    def terminal_walls(self,history):
        flipped=torch.where(self.bits,1-history.unsqueeze(-2),history.unsqueeze(-2))
        p=self.low+(self.high-self.low)*flipped
        p=torch.where(history.unsqueeze(-2)<0,0.5,p)
        left=self._three_words(p[...,:3])
        right=self._three_words(p[...,3:])
        return ((left @ self.table)*right).sum(-1)

    def forward(self,probs,state=None):
        if probs.ndim!=2:
            raise ValueError("expected probabilities in a [batch, time] matrix")
        if state is None:
            state=probs.new_full((probs.size(0),5),-1.0)
        if state.shape!=(probs.size(0),5):
            raise ValueError("state must contain the five previous inputs of each sequence")
        path=torch.cat((state,probs),dim=1)
        if probs.size(1)==0:
            return probs.new_empty((probs.size(0),0,self.readout.out_features)),state
        walls=self.terminal_walls(path.unfold(1,6,1))
        features=(walls @ self.sign[:,1:])/self.gain
        return self.readout(features),path[:,-5:].clone()

    @torch.no_grad()
    def set_vertex_values_(self,values):
        if values.shape!=(64,self.readout.out_features):
            raise ValueError("one requested output vector per six-bit history is required")
        coef = (self.sign.T @ values.to(self.sign))/64
        self.readout.weight.copy_(coef[1:].T)
        self.readout.bias.copy_(coef[0])
        return self

    @torch.no_grad()
    def edit_vertex_(self,word,delta):
        if not isinstance(word,int) or not 0<=word<64:
            raise ValueError("word must be a six-bit integer")
        delta=torch.as_tensor(delta,device=self.sign.device,dtype=self.sign.dtype)
        if delta.shape!=(self.readout.out_features,):
            raise ValueError("delta must have one entry per output")
        self.readout.weight.add_(delta[:,None]*(self.sign[word,1:]/64))
        self.readout.bias.add_(delta/64)
        return self
