# Native sparse exact gradients across HIA, C and arbitrary integers

Run the 24 public root-zero arms of the [diagonal line solver](../direct_line/PLAN.md)
at penalty 4 with its original mandatory integer acceptance check and
byte cap C'. Keep the same tasks, 8-bit packets and stopping schedule.
No held-out fitting or new target scores. Require every intermediate
local residual and gradient contribution to equal the old arbitrary
integer arithmetic and each final model, objective sequence, decision,
certificate and frame receipt to reproduce its locked predecessor.

## Arithmetic contract

Build one HIA program for a signed 64-bit sparse matrix times a signed
two-word vector, returning signed 128-bit row sums. Use two's-complement
word arithmetic and checked host bounds to recover signed results. A
local component runs both A times x and A transpose times the residual.
Prepare row and transpose layouts at each owner. Verify matrix entries
fit signed 64 bits, dense arguments fit signed 128 bits and the largest
absolute row sum times largest argument magnitude is strictly below
2^127. If a range or extent test fails route that operation to the
previous arbitrary-precision implementation, counting fallbacks. Labels
and lifting to the common dyadic denominator remain exact in the host.
No approximate arithmetic is admissible.

Use the same offset, sparse, argument and output buffers with a small
independent C implementation using unsigned 128-bit words. Include
negative values, high-word products, cancellation, singular and zero
rows, largest supported extents, forced fallback and malformed buffers
in tests. Require unchanged outputs on rejected shapes and indices.
Check small cases independently in the HIA Core interpreter.

## Build and timing

Follow the installed HIA toolchain identity and isolated build checks in
[rn64](../../../hia_online/rn64/reuse/README.md). Rebuild each native
implementation twice, bind source and compiler tags, Core and image
identities, then freeze before replaying public training arms. Use
temporary local build paths and no installed environment changes.
Call the native functions in the same process after build.

For each arm run all three variants in cyclic order, with one warm-up
and three measured passes. Separate compiler, synthetic tests, common
projection, integer preparation, native packing, invocation, result
conversion, local model fitting, search, independent checks and full
training cost. Count fallback operations, packet bytes and retained
matrix state. Verify equality out of timing. Charge preparation anew
for cold comparisons. Report repeated-update amortization separately
and do not project local throughput onto networked training. Include
failed speed comparisons as well as reduced times.
