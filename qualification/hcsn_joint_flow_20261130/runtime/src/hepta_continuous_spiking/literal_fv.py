# Relative package imports adapted for redistribution.
"""Three financial-channel variants of the pinned two-layer-capable FV network."""
from dataclasses import asdict
from typing import NamedTuple

import torch
from torch import Tensor

from .network import PopulationState
from .pricing import Contract, Prices
from .torch_fv import FiniteVolumeHeptaNetwork

from .put_pricing import endpoint_put_table


class RiskState(NamedTuple):
    active: Tensor
    refractory: Tensor
    log_boundary: Tensor
    equity: Tensor
    risk_value: Tensor


class CreditState(RiskState):
    __slots__ = ()


class AmericanPutState(RiskState):
    __slots__ = ()


class ZeroRiskState(RiskState):
    __slots__ = ()


_STATE_BY_CHANNEL = {'credit_loss': CreditState, 'american_put': AmericanPutState, 'off': ZeroRiskState}


class FinancialChannelFVNetwork(FiniteVolumeHeptaNetwork):
    """Reuse the original recurrent step and finite-volume transport.

    The second local quote is selected at construction; the only interlayer
    signal remains the current log equilibrium wall. A whole checkpoint and
    a streaming state carry the financial meaning of their second quote.
    """
    def __init__(self, input_size, width, outputs, *, layers=2, risk_channel='credit_loss',
                 law=None, **cell_kwargs):
        if risk_channel not in _STATE_BY_CHANNEL:
            raise ValueError(f"risk_channel must be one of {tuple(_STATE_BY_CHANNEL)}")
        law = law or Contract()
        super().__init__(input_size, width, outputs, layers=layers, law=law, **cell_kwargs)
        self.risk_channel = risk_channel
        self._state_type = _STATE_BY_CHANNEL[risk_channel]
        self._spec = dict(format_version=1, risk_channel=risk_channel, law=asdict(law),
                          layers=layers, input_size=input_size, width=width, outputs=outputs,
                          atoms=len(self.cells[0].grid), dt=self.cells[0].dt,
                          reset=self.cells[0].reset_margin)
        with torch.no_grad():
            for cell in self.cells:
                if risk_channel == 'american_put':
                    table = endpoint_put_table(law, cell.grid.detach().cpu().numpy(), Prices)
                    cell.loss_quotes.copy_(cell.loss_quotes.new_tensor(table))
                elif risk_channel == 'off':
                    cell.loss_quotes.zero_()
        self.register_load_state_dict_pre_hook(self._validate_checkpoint)

    def get_extra_state(self):
        return {**self._spec, 'law': dict(self._spec['law'])}

    def set_extra_state(self, saved):
        if saved != self._spec:
            raise ValueError('Financial channel, contract or geometry differs')

    def _validate_checkpoint(self, module, state_dict, prefix, local_metadata,
                             strict, missing_keys, unexpected_keys, error_msgs):
        self.set_extra_state(state_dict.get(prefix+'_extra_state'))
        # The reference stores its law-derived quote tables as persistent
        # buffers. Refuse a mislabelled risk table before loading any weights.
        for i, cell in enumerate(self.cells):
            key = f'{prefix}cells.{i}.loss_quotes'
            received = state_dict.get(key)
            if received is None or received.shape != cell.loss_quotes.shape:
                raise ValueError(f'Missing or incorrectly shaped risk quotes at {key}')
            if received.dtype == cell.loss_quotes.dtype:
                if not torch.equal(received.detach().cpu(), cell.loss_quotes.detach().cpu()):
                    raise ValueError(f'Quote table does not match financial channel at {key}')
            elif not torch.allclose(received.detach().cpu().double(), cell.loss_quotes.detach().cpu().double(),
                                    rtol=8*torch.finfo(torch.float32).eps, atol=1e-10):
                raise ValueError(f'Quote table does not match financial channel at {key}')

    @torch.no_grad()
    def copy_trainable_from(self, source):
        """Transfer learned parameters between arms while preserving every contract buffer."""
        mine = dict(self.named_parameters())
        theirs = dict(source.named_parameters())
        if mine.keys()!=theirs.keys() or any(mine[k].shape!=theirs[k].shape for k in mine):
            raise ValueError('Trainable parameter names and shapes must match')
        for k, value in mine.items():
            value.copy_(theirs[k])
        return self

    def forward(self, frames, state=None):
        if state is not None:
            if not all(type(row) is self._state_type for row in state):
                raise TypeError('Streaming state belongs to a different financial channel')
            state = tuple(PopulationState(*row) for row in state)
        logits, rows = super().forward(frames, state)
        return logits, tuple(self._state_type(*row) for row in rows)
