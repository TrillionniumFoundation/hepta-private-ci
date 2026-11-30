"""A continuous spiking network whose only inter-block sample message is a contract's positive free boundary."""
from pathlib import Path
import json
import sys
from typing import NamedTuple

import torch
from torch import nn
from torch.nn import functional as F

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'lamperti'))
from torch_rollover import RolloverCountCell


class BoundaryTrace(NamedTuple):
    prediction:torch.Tensor
    boundary:torch.Tensor
    at_least_one:torch.Tensor
    at_least_two:torch.Tensor


class HeptaContinuousSpikingNetwork(nn.Module):
    """Vector-valued inputs predict independent-window renewal laws in a sequence of cells.

    A forward call accepts arbitrary leading batch dimensions. Each block receives the
    preceding contract wall. It sends a new scaled contract wall, computed from its
    local renewal probabilities. For a stochastic wall within a window use the indexed
    bridge transport; reusing a fixed-window call is a different physical assumption.
    """

    def __init__(self,input_size,hidden_size,output_size,depth=2,table=None,wall_span=.22,contract='shared_wall_put'):
        super().__init__()
        if min(input_size,hidden_size,output_size,depth)<1 or wall_span<=0:
            raise ValueError('positive dimensions and wall span required')
        if contract not in ('shared_wall_put','original_smooth'):
            raise ValueError("contract must be 'shared_wall_put' or 'original_smooth'")
        if table is None:
            folder=Path(__file__).resolve().parent
            filename=(folder/'native_smooth_table.json' if contract=='original_smooth'
                      else folder.parent/'lamperti/price_table.json')
            table=json.loads(filename.read_bytes())
        if contract=='original_smooth':
            check=table.get('compatibility',{})
            sides=[check.get('normalized_loss_left_derivative'),check.get('normalized_loss_right_derivative')]
            if 'credit' not in table or None in sides or abs(sides[0]-sides[1])>1.e-9:
                raise ValueError('shared smooth-pasting must hold for both original prices')
        self.cell=RolloverCountCell(table)
        self.entry=nn.Linear(input_size,hidden_size)
        self.links=nn.ModuleList(nn.Linear(2*hidden_size,hidden_size) for i in range(depth-1))
        self.readout=nn.Linear(2*hidden_size,output_size)
        self.register_buffer('base_wall',torch.tensor(float(table['boundary']),dtype=torch.float64))
        self.register_buffer('physical',torch.tensor([.20,.08,1.,.22,-.25],dtype=torch.float64))
        self.raw_equity=nn.Parameter(torch.full((depth,hidden_size),float(torch.log(torch.expm1(torch.tensor(.025,dtype=torch.float64))))))
        self.raw_put=nn.Parameter(torch.full((depth,hidden_size),float(torch.log(torch.expm1(torch.tensor(.018,dtype=torch.float64))))))
        self.depth=depth;self.wall_span=wall_span
        self.double()

    def forward(self,inputs,asset_in_base_units=1.38):
        """Return predictions and all genuine walls/hit tails; asset is positive and broadcastable.

        The trace's penultimate axis indexes layers. To force a fresh hit the receiving
        asset may start on or below a wall. Inputs/parameters can be moved using .to().
        Positive margins must be in the frozen financial price table.
        """
        inputs=inputs.to(dtype=self.base_wall.dtype)
        asset=torch.as_tensor(asset_in_base_units,device=inputs.device,dtype=inputs.dtype)
        if torch.any(asset<=0):raise ValueError('receiving assets must be positive')
        reset,dead,t,noise,mu=self.physical.unbind()
        boundary=self.base_wall*torch.exp(self.wall_span*torch.tanh(self.entry(inputs)))
        walls=[];ones=[];twos=[]
        for i in range(self.depth):
            # Recover the state using the actual transmitted boundary and fixed local asset.
            x=asset*self.base_wall/boundary-1
            ke,kp=F.softplus(self.raw_equity[i]),F.softplus(self.raw_put[i])
            one=self.cell(x,reset,dead,t,noise,ke,kp,mu,1)
            two=self.cell(x,reset,dead,t,noise,ke,kp,mu,2)
            walls.append(boundary);ones.append(one);twos.append(two)
            rates=torch.cat((one,two),dim=-1)
            if i<len(self.links):
                boundary=self.base_wall*torch.exp(self.wall_span*torch.tanh(self.links[i](rates)))
        return BoundaryTrace(self.readout(rates),torch.stack(walls,-2),torch.stack(ones,-2),torch.stack(twos,-2))
