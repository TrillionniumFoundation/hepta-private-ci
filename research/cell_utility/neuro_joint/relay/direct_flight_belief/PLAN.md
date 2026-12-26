# What can be learned in four reply windows?

Use the already published [availability](../direct_flight_availability/README.md)
receipt rows only. Preserve all three policies and the two roles.
The primary comparison is matched. The old placement is held apart.
There are sixteen previously inspected shuffles per group. This is
a finite replay under modeled losses. No new task or blind claim.

## Observations and prices

The deployment begins with empty history. Before a reply both
parties see its current length R, the final price length L and
the public time t. Use two histories, the full prefix (t,L,R) and
the time-blind prefix (L,R). After asking, both see a reliable
one-byte status at the next barrier. The gross feedback variant
also receives two bytes carrying the actual gross saving, zero
on failure. Abstention exposes no status or saving. Future length,
deployment ID, seed, buyer roster and latent reliability are hidden.
A table can be shared ahead of time. Count reachable entries and
unseen histories. Do not assume free table delivery in a production
claim. Charge each attempt the full R bytes, one status, eight for
the write and the optional two extra bytes. Measure gains relative
to the identical common broadcast service.

## Prespecified hidden distributions

Consider independent status at known success rates 0, 1/4, 1/2,
3/4 and 1. Also sample one of the following deployment effects.

* Persistent outage or uptime with equal probability throughout.
* Reliability drawn once uniformly from the same five rates and
  then conditionally independent status.
* Shared load sensitivity. Flip one fair hidden bit and keep it for
  all windows. Under one sign a reply succeeds exactly when the
  latent gross saving is at least twelve, under the other exactly
  when it is below twelve. This deliberate stress links historical
  failures to schedule composition. Each marginal still equals
  one half. No agent receives the hidden bit or the current saving.

Compare the exact best causal policy for the empirical distribution
to myopic receipt conditioning, ignoring receipts, a fixed filter
requiring two quotes, and per-window hindsight. Pay for extra gross
feedback and repeat the optimum. Sum with exact rational weights.
Test on small cases by exhaustive deterministic policy enumeration.
Confirm that known independent status alone cannot improve an
optimum in expectation. Test whether paying for information can
justify an immediately losing action in a constructed example and
in the replay.

## External consistency checks on previously observed data

Train on all 16 for the empirical upper comparison. Also refit
leaving each shuffled deployment out and replay on that deployment
only. Evaluate the old placement with the full fitted tree. Use
identical modeled laws for training and evaluation, then swap
persistent and load-sensitive hidden laws to expose model error.
No current availability enters a decision. An unrecognized history
declines, forecasting 1/2. Record its occurrence and separate missing
public prefixes from unavailable feedback branches. For every
decision, including skips, score status forecasts after the fact
using the scalar squared probability error, and compare to a fixed
marginal and to an updating success count with one success and one
failure prior. Use identical histories to compare predictions.
Report changes in decisions, attempts, bytes, fees, failures, net
gain and sums of squared errors. Keep the old placement out of the
shuffled averages. These losses are synthetic and the tiny schedule
collection limits inference.
