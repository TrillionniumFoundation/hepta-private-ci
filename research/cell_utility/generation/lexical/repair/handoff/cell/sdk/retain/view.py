"""Six originally authorized finite replies, scoped to the current local simulation."""
from dataclasses import replace

from .......data import require
from ..... import simulator as sim
from .....queries.audit import reply
from .....queries.policy import OBS
from ..adapter import EXTRA


def permission(mode, *, receipt, active, retained, stable):
    if not receipt or not active:
        return "stop"
    return mode if retained and stable else "six"


def advance(view, slot):
    """Only the first action of a completed, synchronous mock request is supported."""
    require(slot in (*range(8), EXTRA) and view.abroad and not view.speed, "first action")
    if slot == EXTRA:
        return replace(view, preference=True)
    if slot == 7:
        # A pending reset does not change the visible setting until restart.
        return view
    i = (0, 1, 2, 3, 4, 6, 7)[slot]
    bits = list(view.bits)
    # Toggle actions invert the known bit. Reseat and explicit permission grants
    # set the corresponding positive bit. A mode change leaves the lowest mode.
    if slot in (0, 2, 4):
        bits[i] = not bits[i]
    else:
        bits[i] = slot != 3
    return replace(view, bits=tuple(bits))


def refresh(user, view, slot):
    """Read exactly one group. Network preference and roaming belong to one reply."""
    group = (0, 0, 0, 1, 2, 4, 4, 3, None, 0)[slot]
    require(group is not None, "restart cannot be first")
    bits = list(view.bits)
    preference = view.preference
    if group == 0:
        text = user._call(sim.READS[0])
        def field(label, yes, no):
            line, = [s for s in text.splitlines() if s.startswith(label+": ")]
            return sim.boolean(line.split(": ", 1)[1], yes, no)
        answers = (field("Airplane Mode", "ON", "OFF"),
                   field("SIM Card Status", "active", "missing"),
                   field("Mobile Data Enabled", "Yes", "No"))
        preference = field("Data Roaming Enabled", "Yes", "No")
    else:
        answers = reply(user, group)
    for i, value in zip(OBS[group], answers, strict=True):
        bits[i] = value
    return replace(view, preference=preference, bits=tuple(bits))
