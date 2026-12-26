# Minimal relay state for the paid trigger

Use the exact [inherited readout](../direct_flight_inherit/README.md),
including pseudo-counts (3,1), the amount proxy 15, charge 11 and
one-response protocol. Each deployment can leave the learner
unchanged or contribute one purchased conditional outcome.
The direct update and the normalized BP recurrence must produce
the same decision. Start with margin 1, increment by 4 after a
success and decrement by 11 after a failure. Nonpositive states
never buy again. No real access controls are involved.

## State and coding

With a known public rollout cap H and completed deployment count j,
construct the smallest deterministic relay preserving all future
purchase decisions for the remaining H−j deployments. Exact
forecast inheritance is a different comparator. Compare an
independent threshold construction with backward partition
refinement and brute-force short sequences. Include one-bit
stop-on-first-failure. Show what changes under unbounded future
duration with only j known. Retain an explicit witness when
reusing a finite-horizon state beyond its intended cap changes
the advice. Explain the difference between a self-sufficient
relay and a centrally provided recommendation.

Use the already measured one-byte simulated opening appendix
and exact echo to carry a public spending bit and state together.
Check the entire sender and recipient range including both
possible spending bits, leftover codes, truncation, round-trip
echo, frozen histories and mismatched public stage assumptions.
Charge both directions and additional widths. No hidden length
field is assumed when both endpoints can independently derive
the width from their common configuration. Keep the prior bill
and activation schedule, supplied amount and price fixed.
Distinguish unknown history length from unknown future length.

## Evaluation

Test horizons 1, 2, 4, 8, 16, 32, 64 and 128. Locate the first
horizon whose exact decision states require an additional byte
when bundled with the spending bit, and compare full state and
unbounded future. Use direct code checks or a certified search
up to 512, reporting unresolved cases at the cap. Compute aggregate
communication for scheduler turnover on each transition with a
fixed root. Check sender and receiver independently, from every
reachable state under both answer types and no action. Apply the
ledger consequences to the prior simulated paid activations.
Amounts and post hoc monetary savings cannot drive the codec.
No forecasts, calibration or updated predictions may be inferred
from an action-only state.
