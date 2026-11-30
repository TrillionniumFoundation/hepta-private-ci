"""Differentiable local cost-to-wall response of a reversible state chain.

The fixed-contract coefficients describe the Table I example from the adjacent
stopping study. Outputs are first-order changes in the equity stopping wall.
"""
import json
from pathlib import Path

import torch
from torch import nn


class ProspectiveWall(nn.Module):
    def __init__(self, stationary, edges, *, dtype=torch.float64):
        super().__init__()
        p = torch.as_tensor(stationary, dtype=dtype)
        if p.ndim != 1 or p.numel() < 2 or not torch.isfinite(p).all() or (p <= 0).any():
            raise ValueError("stationary must be a finite positive state distribution")
        p = p / p.sum()
        edge_list = [tuple(pair) for pair in edges]
        if not edge_list or any(len(pair)!=2 or not all(isinstance(i,int) for i in pair)
                                or not 0<=pair[0]<pair[1]<len(p) for pair in edge_list):
            raise ValueError("use undirected edges with 0 <= i < j < number of states")
        if len(set(edge_list)) != len(edge_list):
            raise ValueError("duplicate edge")
        i,j = torch.tensor(edge_list,dtype=torch.long).T
        degree = torch.bincount(torch.cat((i,j)),minlength=len(p))
        spec = json.loads(Path(__file__).with_name("coefficients.json").read_text())
        self.max_rate = float(spec["maxRate"])
        self.register_buffer("sqrt_p",p.sqrt())
        self.register_buffer("source",i)
        self.register_buffer("target",j)
        bound = self.max_rate / 2 * torch.minimum(p[i]/degree[i],p[j]/degree[j])
        self.register_buffer("edge_bound",bound)
        self.register_buffer("forward_coeff",torch.tensor(spec["forward"],dtype=dtype))
        self.register_buffer("inverse_coeff",torch.tensor(spec["inverse"],dtype=dtype))
        self.edge_logits = nn.Parameter(torch.zeros(len(i),dtype=dtype))

    def conductance(self):
        return self.edge_bound * self.edge_logits.sigmoid()

    def _scaled_generator(self, values, conductance):
        # Symmetric normalized graph Laplacian L, mapped from [0, max_rate]
        # to [-1,1]. No eigenvectors are used, even at repeated eigenvalues.
        relative = values / self.sqrt_p
        flow = (relative.index_select(-1,self.source)-relative.index_select(-1,self.target))*conductance
        lap = torch.zeros_like(values).index_add(-1,self.source,flow).index_add(-1,self.target,-flow)
        return (2/self.max_rate)*lap/self.sqrt_p-values

    def _apply_series(self, field, coeff):
        if field.shape[-1] != self.sqrt_p.numel():
            raise ValueError("last field dimension must equal the state count")
        y = field * self.sqrt_p
        conductance = self.conductance()
        b1 = torch.zeros_like(y)
        b2 = torch.zeros_like(y)
        for k in range(len(coeff)-1,0,-1):
            b2,b1 = b1,2*self._scaled_generator(b1,conductance)-b2+coeff[k]*y
        return (self._scaled_generator(b1,conductance)-b2+coeff[0]*y)/self.sqrt_p

    def forward(self, cost):
        return self._apply_series(cost,self.forward_coeff)

    def cost_for_wall_shift(self, desired):
        return self._apply_series(desired,self.inverse_coeff)
