# Autonomous boundary-event continuation and phase operator

This new, isolated study uses the old two-state Call/Risk recovery oscillator
and its previously recorded boundary-crossing cycle. It adds independent
u/B/b periodic-orbit derivatives, correctly timed Poincare derivatives, and
the established normalized adjoint phase operator. It leaves all old modules
and receipts unchanged. Read THEORY.md for exact conditional assumptions and
PROTOCOL.md for the numerical plan written before execution.

`orbit.Orbit(parameters).cycle(guess)` solves a local scalar shooting problem;
`phase(cycle)` obtains phase/period derivatives; `event_times(q, count)` is an
independent physical replay. The caller must interpret local numerical
resolution separately from an existence proof. b is held, and boundary
crossing observes a smooth flow without resetting it.

The nonlinear orbit and its variational equations still require numerical
integration. Closed-form scalar fields do not supply a closed-form period.

The planned qualification uses NumPy, SciPy and mpmath, Python >=3.10, and frozen
`fixed_upper.py`/`phase.py`. Work counters count attempted API operations,
including failures and all prescribed replays; they do not count every scalar
operation or private event-root iteration inside SciPy. No training loss,
dataset score, acceleration, HIA execution, or multimodal advantage is claimed.

Run once after review: `python tools/hcsn/oscillatory_continuation_20261228/qualify.py`.
Results are saved under the new `research/hcsn_continuation_20261228/oscillation/`
directory. An existing destination is rejected. Full result interpretation is
written separately after the fixed run so these source identities remain frozen.
