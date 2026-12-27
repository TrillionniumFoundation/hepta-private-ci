# Compare a direct posterior update with its exact gradient on the new key stream

Use only the prior direct_cancel_shift8 frozen pilot and paid
commitments. Replay every full, side and order prediction of
the original primary arm, regardless of its score. Capture
the pre-observation state of each query and every nonempty
local settlement and synchronized period increment. Reconstruct
the prior primary probabilities and end states before timing.
Reuse no new labels. Exclude the offline scoring path.

Implement direct and simplex Brier gradient versions in the
pinned HIA native backend and optimized C, plus a copy control.
Use unsigned 64-bit arithmetic with explicit preconditions and
the exact previous Q18 largest-remainder output. A forecast
must use a zero increment and cannot expose an upcoming label.
A settlement call takes a nonempty newly purchased batch and
returns the updated state plus its corresponding pre-update
forecast. Count both calls on local outcomes. Also include all
remote updates at actual arrival, with the prior clock and no
overcounting cumulative snapshots. Time three groups separately,
forecasts, local updates, and incoming nonempty batches.

Check integer identity, invalid ranges, output guards and
the largest supported counts. Keep arithmetic exact. Allow
compilers to optimize the unsimplified gradient freely. Its
algebraic simplification is the direct kernel. Check whether
compiled artifacts agree and report paired wins and medians.
Use the same earlier compiled loop to repeat prepared individual
inputs and compare every output. Rotate five arms through all
five positions then reverse after warmup. Use at least three
independent timing runs. Report cold builds separately from
wall and CPU cost per call, exclude network and service wait.
The measured task is a narrow categorical row operation,
with no general claim about editing deep model weights.
