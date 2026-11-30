"""Finite-volume continuous spiking with He–Xiong equity and a common-wall put."""
from .literal_fv import FinancialChannelFVNetwork
from .pricing import Contract
from .readout import InfeasibleReadoutEdit, edited_readout, final_features


class HeptaContinuousSpikingNetwork(FinancialChannelFVNetwork):
    """The pinned finite-volume network, defaulting to the perpetual American put."""

    def __init__(self, input_size, width, outputs, *, layers=2, risk_channel="american_put",
                 law=None, **cell_kwargs):
        super().__init__(input_size, width, outputs, layers=layers, risk_channel=risk_channel,
                         law=law, **cell_kwargs)


__all__ = ["Contract", "HeptaContinuousSpikingNetwork", "InfeasibleReadoutEdit",
           "edited_readout", "final_features"]
