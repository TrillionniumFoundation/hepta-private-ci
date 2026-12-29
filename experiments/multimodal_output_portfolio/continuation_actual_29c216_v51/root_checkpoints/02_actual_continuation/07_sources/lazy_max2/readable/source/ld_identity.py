"""Exact named StateWords identity operands; no cast/copy/array flattening.

qvi_batch.State.arrays() yields bare ndarrays, whereas the actual selected
learned_mass_readout.StateWords.arrays() yields (name, ndarray) pairs. This
entry takes only the latter concrete state type and reads its four fields.
All scalar state words remain F64; the original typed graph keeps aliases.
"""
import learned_mass_readout as readout
from natural400_common import checked
from ld_io import need

STATE_FIELDS = ('boundary', 'active', 'age', 'escape')
STATE_SHAPES = ((1, 8), (1, 8, 40), (1, 8, 8), (1, 8))


def state_items(state):
    need(type(state) is readout.StateWords, 'Actual original selected full400 StateWords ABI')
    state.validate()
    items = tuple((name, getattr(state, name)) for name in STATE_FIELDS)
    for (name, array), shape in zip(items, STATE_SHAPES):
        checked(array, shape, 'Original selected state field: ' + name)
    # `getattr` preserves the original ndarray object. The name/shape/byte
    # identity goes to the unchanged F64 seal; alias topology stays in Store.
    return items
