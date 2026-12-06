# HCSN gated-head to HIA64: posthoc native deployment qualification

This is a new representation/ABI bridge, not a refit, new generalization test,
production enablement, or PoUW claim. All source candidates and fresh data are
from the already published adaptive study. Original candidates are read only.

## Frozen boundary

Use the three published random HCSN templates and all eight frozen graph heads:
24 heads, two published distributions each. The boundary is AFTER the original
FP32 local query-gated design construction. The HIA program does not execute
HCSN state transitions, normalization, or query gating.

For each head/distribution, retain the first eight Q=-1 episodes and first eight
Q=+1 episodes in original order: 768 cases total. No label or numerical error
selects these rows. Recheck selected sink features with the same frozen forward.
Do not use target labels in this deployment input or error qualification.

## Two explicitly different column layouts

First quantize each of the eight FP32 weights with exact nearest/ties-to-even
rounding of Q*w, Q=2^24. Try the original 8 columns plus zeros with the real
public CellHead constructor. Preserve all accepted/rejected head constructions;
seven current heads exceed the original +/-8Q parameter domain. Never clip.

Then declare a new 64-column layout. In original coordinate order, decompose
each quantized signed weight into same-sign integer chunks of magnitude <=8Q
(a zero weight gets one zero chunk). Repeat the corresponding quantized design
coordinate for each chunk, pad the remainder with zero coordinates/weights.
Reject if more than 64 slots are required. Head/encoder digests bind the original
candidate SHA, original eight FP32 weight bits, normalization identity and this
explicit mapping. Do not rewrite the original HIA12 qualification.

For each real FP32 design coordinate x, reject nonfinite or |x|>8. Quantize Q*x
using exact nearest/ties-to-even. Every expanded input and weight obeys the old
native +/-8Q contract. The exact integer identity is:
  sum_slots xq[mapping[slot]] * weight_chunk[slot]
  = sum_original_coordinates xq[j] * original_quantized_weight[j].

The actual public CellHead reference accumulates all products into i128 and
performs ONE toward-zero division by Q after bias addition. The HIA64 seam
computes a bounded raw i64 dot, then performs that same i128 bias addition and
single division. No per-product quantization or removed Cell boundary is used.
For 64 coordinates, every raw partial sum is bounded by 64*(8Q)^2=2^60.
One action row carries the original readout; value/uncertainty rows and biases
are zero. The action score Q24 is the deployed scalar prediction.

## Actual native ABI and unchanged dependencies

Linux x86_64 SysV AMD64 only. The existing raw_dot64 export has 128 i64 scalar
arguments (64 x then 64 w), returns i64. Reuse the existing shared ELF:
 /home/qian-qi/hepta-hia-cell64-integration-native-5362-v1/evidence/raw_dot64.actual.so
30144 bytes, SHA256
5ec03f1eb68d4ce502954b5ffaaf46f0cb412c1aae765290e81f112e04792c56.

Copy these four original source files byte for byte into an owned directory:
dynamic_raw_dot64.rs, cell_head_scope.rs, cell_head_partition.rs,
hia_cell64_seam.rs. They retain the sealed-memfd loader, exact original head
prefix, private action-digest implementation and refusal order.

Compile only a new small standalone driver with the previously pinned rustc
1.96.0 and neuron/types rlibs. No Cargo command, dependency installation,
workspace build, shared target edit or owner-file edit. Record exact compiler
argv, source/input hashes, primary/dependency hashes and actual binary hash.
Existing rlib metadata is not a source-to-binary provenance proof.

The runner copies the already-hashed shared bytes to a fully sealed memfd and
passes that descriptor to the actual existing loader. Each case calls BOTH the
real public CellHeadV1::evaluate from the pinned Neuron rlib and the original
private HIA64 seam with the existing shared native symbol. Compare complete
output identities/digests/scalars, not only an oracle-produced number.

## Refusal controls

In addition to 24 direct-layout constructor results and 768 expanded cases:
1. Raw native operand just beyond 8Q is rejected before a native call.
2. Valid bounded operands whose scalar output exceeds 8Q are rejected by both
   public reference and HIA seam (one native row).
3. Negative uncertainty is rejected by both after three native rows.
4. Wrong encoder binding is rejected by both before any native row.

Expected native row calls: 768*3 + 1 + 3 = 2308.
Every real case has one public evaluate, one HIA evaluate, and three native rows.
Controls and direct-layout rejects are reported separately.

## Error qualification

Let x,w be the exact dyadic values represented by the archived FP32 design and
weights, xq/Q and wq/Q their exact quantized values, and p32 the archived original
FP32 prediction. Use Python Fraction for the following quantities, independently
of the native implementation.

The restored native output is yhat=trunc0(sum xq*wq / Q)/Q. Its error relative to
the original FP32 prediction is bounded by:
 sum_j (|x_j|*|dw_j| + |w_j|*|dx_j| + |dx_j*dw_j|)
 + |trunc0(N/Q)/Q - N/Q^2|
 + |sum_j x_j*w_j - p32|,
where N=sum xq*wq. Every term and the actual error are retained as exact
numerator/denominator pairs. Integer chunk splitting adds ZERO error.
Report observed errors, bounds and every refusal; do not tune the layout using
observed prediction errors.

## Execution budget and publication

Single CPU affinity for the owned build/run job; no GPU/API. Compile wall<=20s,
native run wall<=20s, outer wall<=60s and CPU<=50s. Bound output and input sizes.
Original owner directories are read only. All ordinary failures preserve
available stdout/stderr/config and do not trigger automatic retry. Unknown
launch state must be reconciled with the original durable job ID.

Seal and publish source/protocol/input identities before native execution.
Retain the actual command outcomes, process terminal, raw stdout and independent
exact replay. These finite posthoc observations do not authenticate the original
HCSN model execution in the native owner; they bind a previously verified FP32
artifact to this new local column layout and bounded native head.

