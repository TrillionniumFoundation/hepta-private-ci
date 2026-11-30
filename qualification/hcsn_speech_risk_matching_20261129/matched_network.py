"""Training-only occupancy matched financial feature on a finite-volume HCSN."""
import torch
from torch import nn
from hepta_spiking.pricing import Contract, Prices
from torch_fv import FiniteVolumeCell, FiniteVolumeHeptaNetwork
from put_pricing import endpoint_put_table


ORDER = (2, 0, 3, 1)


def principal_weight(mark, gain):
    return ((torch.expm1(mark.double()) / gain + 1) / 2).clamp(0,1)


class MatchedCell(FiniteVolumeCell):
    def __init__(self, input_size, width, mode, moments, law, **opts):
        super().__init__(input_size, width, law=law, **opts)
        self.mode = mode
        self.register_buffer("credit_table", self.loss_quotes.detach().clone())
        self.register_buffer("reference_moments", moments.detach().clone().double())
        put = self.loss_quotes.new_tensor(endpoint_put_table(law, self.grid.detach().cpu().numpy(), Prices))
        if mode == "matched_permuted":
            put = put[:, list(ORDER)]
        with torch.no_grad():
            self.loss_quotes.copy_(put)

    def moments_and_scale(self, u):
        u = u.double()
        t = u.unsqueeze(-1)
        matrix = torch.lerp(self.reference_moments[0], self.reference_moments[1], t.unsqueeze(-1))
        c = torch.lerp(self.credit_table[0].double(), self.credit_table[1].double(), t)
        q = torch.lerp(self.loss_quotes[0].double(), self.loss_quotes[1].double(), t)
        c2 = (c.unsqueeze(-2) @ matrix @ c.unsqueeze(-1)).squeeze(-1).squeeze(-1)
        q2 = (q.unsqueeze(-2) @ matrix @ q.unsqueeze(-1)).squeeze(-1).squeeze(-1)
        return c2,q2,torch.sqrt(c2/q2)

    def scale_state(self, state, u):
        if self.mode == "raw_put":
            return state
        gain = self.moments_and_scale(u)[2].to(state.credit_loss.dtype)
        return state._replace(credit_loss=state.credit_loss * gain)

    def initial_state(self, batch_size):
        state = super().initial_state(batch_size)
        return self.scale_state(state, state.log_boundary.new_tensor(.5))

    def step(self, frame, state):
        new = super().step(frame,state)
        return self.scale_state(new, principal_weight(new.log_boundary,self.log_wall_gain))


class MatchedNetwork(FiniteVolumeHeptaNetwork):
    def __init__(self, mode, moments):
        nn.Module.__init__(self)
        if mode not in ("raw_put","matched_put","matched_permuted"):
            raise ValueError(mode)
        self.mode = mode
        self.cells = nn.ModuleList(MatchedCell(13 if i==0 else 6,6,mode,moments[i],Contract(),
            atoms=4,dt=.25,dtype=torch.float32) for i in range(2))
        self.head = nn.Linear(24,10,dtype=torch.float32)

    def get_extra_state(self):
        return {"port":self.mode,"permutation":list(ORDER),"protocol":"hcsn-uci-occupancy-matching-v1"}

    def set_extra_state(self,state):
        if state != self.get_extra_state():
            raise ValueError("checkpoint semantic mismatch")
