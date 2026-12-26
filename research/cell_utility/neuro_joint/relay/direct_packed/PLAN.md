# Faster dyadic preparation, constant native arithmetic

Keep the [previous native](../direct_native/PLAN.md) arithmetic and
images, root-zero diagonal line updates and all 24 published training
arms. Compare five methods in cyclic order with one preliminary audit
and three measured cold and reused solves each. Include the original
arbitrary integers, the original HIA and C adapters, and a new packed
adapter for each of the two identical images. A cold run always rebuilds
its data, a warm run reuses this same data and recomputes the full same
anchor and all proposals. Retain cumulative byte caps and independently
match all final models, steps, certificates and accounting. Do not read
new target scores.

## Adapter changes

Construct packed little-endian matrices directly from nonzero entries,
using exact dyadic exponents and vectorized layouts in both directions.
Check that indices, bounds and values match the arbitrary integer source
and the prior packed representation on the supported domain. Compute
row magnitude bounds without wrapping. Validate both matrix dimensions
before constructing either layout. The previous adapter only checked
the number of output rows for each orientation, so oversized input to a
transpose could stop at the native length check. Cover zero, 512 and
513 input rows, signed zero, extreme scales, near-overflow products
and forced fallback. Prepare the arbitrary integer backing only on
first use for a rejected operation. No change to the HIA or C ABI.
Always retain original local data needed for initialization and fallback.

## Measurements

Repeat the local build, Core and malformed-frame checks before training.
Bind implementations, images, prior fit identities and this plan.
Record projection, builds, local preparation, anchor and solver times,
native invocation, validation, independent audit, transferred and kept
bytes and fallback counts. Report per-panel medians over repetitions,
including failures to improve on the old native adapters, arbitrary
integers or C. Compare live matrix state in the same Python process
using deep sizes of owned objects, explicitly separating shared input
and excluding temporary work arrays. This is a local arithmetic study,
with no network or privacy claim and no inference about model quality.
