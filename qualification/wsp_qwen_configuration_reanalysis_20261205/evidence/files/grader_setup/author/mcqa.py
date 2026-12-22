"""A4A shim, NOT from the authors. mathqa.py imports loop_signals from their unreleased weightenv package; only
mathqa's loop diagnostics use it, never extract() or is_correct(), which are all the check calls."""


def loop_signals(text):
    raise NotImplementedError("the authors' mcqa.loop_signals is not released")
