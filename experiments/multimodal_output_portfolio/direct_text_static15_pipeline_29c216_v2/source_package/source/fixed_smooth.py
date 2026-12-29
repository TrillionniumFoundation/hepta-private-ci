"""Original fixed-static15 forward with only its retention-call seam metered."""
import direct_live
from modal_recording import cost

_ACTIVE = False


def forward(base, owner, rows, fees, terminal, *, recorder, store):
    global _ACTIVE
    if _ACTIVE or recorder.rows:
        raise RuntimeError('One exclusive original smooth forward')
    previous = direct_live.call
    _ACTIVE = True

    def retained_call(retain, label, fn, *args, **kwargs):
        # Same original fn, args and kwargs; no numerical return alteration.
        return recorder.call(label, cost(), fn, *args, **kwargs)

    direct_live.call = retained_call
    try:
        tape = direct_live.forward(base, owner, rows, fees, terminal,
                                   retain=store.snapshot, label='fixed_smooth')
        store.snapshot('fixed.complete_original_smooth_forward_return', tape)
        if (len(recorder.rows) != 3 or recorder.failed
                or not all(row['return_retained'] for row in recorder.rows)):
            raise ValueError('Exactly two original terminal providers and one context CE')
        return tape
    finally:
        direct_live.call = previous
        _ACTIVE = False
