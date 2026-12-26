# A narrower first message with a signed derivative bound

Keep the same 320-to-5-to-4-to-1 network, tanh activations, strided
eight shards, root's local projection, three fixed parameter sets,
source replay, threshold rule and cap accounting of the [two-wave
experiment](../reduction/range/decision/refine/budget/floor/PLAN.md).
No parameter changes, feedback, use of class labels for decisions or
additional task selection. Freeze programs before scoring. The exposed
SGD test dialogues do not provide fresh validation.

## Codec and bounds

At each remote sender keep the five-bit shared exponent with the
existing model envelope. Use a signed five-bit integer for each
coordinate and grant one additional bit to each of the two coordinates
with largest global absolute downstream gain (sum of absolute products
of the corresponding second-layer row and output weights, ties by
index). The same fixed ordering applies to every row and remote
endpoint. This makes a four-byte initial message per remote. Preserve
the eight-bit residual payload per coordinate and exact float64
fallback, including endpoint and padding checks. Abstain on insufficient
funds. Reject malformed required data.

After the first tanh, enclose the change in output logit from the center
of the activation box using a componentwise derivative interval through
the second tanh. Combine signed contributions before taking absolute
values, and intersect this bound with ordinary interval propagation.
Prove the resulting real-arithmetic enclosure, explicitly separate
floating-point checks, and audit every initial and uncapped refined box
against the original double-precision reference including ties.

## Comparison

Use the same bit-reversal ordering and two-wave floor policy on
contiguous batches up to 512. Replace the first 35n in the budget
formula by 28n, leaving all remaining fields unchanged. Primary policy
uses the intersection. Compare the identical four-byte message with
ordinary interval propagation. Also show the previous five-byte
message and ordinary bounds at the same 35 bytes per row (including
rejection before transmission if mandatory costs exceed the limit)
and its previous 40-byte result. Report first-stage requests, full
requests after residual refinement, failures, coverage by model and
class, mean and peak bytes, control and status, and guaranteed answers.
Run 32, 35 and 40 bytes per row on the exposed records and on the
same all-tie, repeated, front-burst and back-burst panels as before.
A repeated source row might cease to be ambiguous under the new codec.
Do not relabel that case as a worst-case guarantee.

Require primary real coverage at least 99% per model at the 35-byte
cap, zero containment misses and emitted disagreements, no overspend
or floor violations, and fewer uncapped initial requests than the
four-byte ordinary bound in each model. Report failures without
changing cutoffs. A separate live process benchmark must measure the
transport cost before inferring any speedup.
