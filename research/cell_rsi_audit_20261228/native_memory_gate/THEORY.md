# Native execution of the frozen learned write gate

This stage moves one learned decision into HIA: the three-coordinate affine write gate already fitted in `memory_hold/TRAINED_MODEL.json`. The existing two-slot native MEMORY kernel performs the selected HOLD/WRITE transition. The host still decodes inputs and addresses, supplies exact Q12 payloads, authorizes explicit episode RESET, and owns readout and identity/lineage. There is no new fit, scientific test population, full encoder, native training or ordinary Agentd integration.

## Exact parameters and arithmetic domain

Let D = 2^23 and S = 2^24. The original F32 parameter bit patterns are 93b84b40, 2dd94bc0, d5963440, e5a2cfbf in little-endian order. Their exact rational values are W/D and B/D with

W = (26702118, -26718810, 23670186), B = -13607653.

No parameter is rounded or refitted. For each q_i in [-S,S], the HIA export computes

T = W_0 q_0 + W_1 q_1 + W_2 q_2 + B S

in signed i64, and returns the unsigned word 1 iff T >= 0, otherwise 0. All six domain comparisons occur before entry into the arithmetic block. An out-of-domain i64 input returns UINT64_MAX without evaluating these products. The HIA function has no cast instruction. Checked multiplication/addition opcode names carry their arithmetic mode and use empty attributes.

By the triangle inequality, every product and every partial sum in the emitted order has absolute value no greater than

S (|W_0| + |W_1| + |W_2| + |B|) = 1521672804892672 < 2^63 - 1.

Consequently no admitted operation overflows. This is a source-level arithmetic proof over the complete declared integer domain. Exact native returns, emitted Core, object, text and ELF are retained, but a general independent machine-code refinement theorem is not claimed.

## Input quantization

A finite raw F32 code x in [-1,1] is decoded to its exact binary rational. The host computes q = round-to-nearest-even(S x), using floor division and a nonnegative remainder. If the remainder is exactly half the denominator, only an odd floor quotient is incremented. Thus -1/2 rounds to 0 and -3/2 to -2. No host floating multiply decides a tie.

For x_q = q/S,

|x_q - x| <= 1/(2S).

The exact real affine score using the frozen F32 coefficients therefore changes by at most

epsilon_q = sum_i |W_i|/(2 D S)
          = 38545557/140737488355328
          < 2.739e-7.

Input words at both endpoints remain in the native legal domain. The coefficient scaling is exact and contributes zero additional error.

## Declared marker boxes and classification

The old generator casts each declared center to F32, adds F64 uniform jitter of nominal radius 1/40, and stores the result in F32. Use the exact cast centers and the conservative radius

r = 1/40 + 2^-23

on each coordinate. This allowance covers the binary64 representation of 0.025, ordinary binary64 jitter/addition rounding and final F32 rounding below unit magnitude. The actual recovered raw input words are separately checked for membership. The three centers correspond to the existing write (0.7,-0.7,0.2), hold (-0.7,0.7,0.2), and query (0,0,-0.8) feature conventions; these centers do not replace the learned weights in the kernel.

For center c, interval arithmetic gives

L(c) = B/D + sum_i (W_i/D)c_i - r sum_i |W_i|/D,
U(c) = B/D + sum_i (W_i/D)c_i + r sum_i |W_i|/D.

The quantized native affine score belongs to [L-epsilon_q,U+epsilon_q]. `PROOF.json` records exact rational endpoints and verifies a positive interval for write and negative intervals for hold/query. The smallest margin exceeds 3. No measured extremum substitutes for this box-wide proof.

For an ordinary IEEE F32 affine evaluation, set u=2^-24 and gamma_6=6u/(1-6u). Three products and three additions, including the bias, admit the conservative absolute error

epsilon_fp = gamma_6 (|B/D| + sum_i |W_i/D| (|c_i|+r))
             + 6*2^-149/(1-6u).

This includes a conservative subnormal rounding allowance; it is not a claim about non-IEEE flushing modes. The exact widened F32 affine intervals retain the same signs. The exact real sigmoid is monotone and has threshold 1/2 at zero. NumPy's specific F32 sigmoid decisions on every saved event are checked independently against archived decisions before freeze and then against actual native returns.

**There is no full-domain equivalence claim to F32 sigmoid >= 0.5.** Near zero, a negative F32 logit can produce a sigmoid rounded to 0.5. The native global contract is the exact quantized affine threshold. The proved boxes and the saved streams have large margins; no universal libm theorem is inferred.

## Actual gate-to-memory feedback

The stage reconstructs only the same already published full profiles and requires their complete input, length and target hashes to match. It snapshots the raw three F32 code words, raw address and exact Q12 payload for the same first four episodes per profile at the same largest gap. Prior/op/next fields from the old 40-byte replay are comparison fields, never native decision inputs.

There are 50,084 snapshot records including 12 explicit RESET records. Every other record invokes the real gate ELF: 50,072 gate calls. Its actual 0/1 return selects HOLD or WRITE for the real MEMORY ELF. All 50,084 memory calls receive the previous actual returned word, including across snapshot chunks. At episode boundaries the explicit RESET must return zero. The completed memory request/return byte streams must match the prior native MEMORY replay hashes.

Kernel-only deterministic range/threshold probes are separately labelled engineering qualification. They do not enlarge or reselect the scientific test population. Native rejection and host ABI rejection are recorded separately.

The old corrupted-marker profile remains a negative control. If a corrupted hold event carries a write-like input, the frozen learned gate writes it; the native memory faithfully preserves that incorrect value. Replaying this failure does not establish general robust memory or RSI.

## Evidence, costs and limits

The complete new source, contracts, exact proof and 48-byte input snapshots are sealed before native compilation/execution. Recovery/preparation costs are reported separately from compiler and native qualification costs. All failed attempts and partial journals are retained. The public package uses lossless compression/splitting for the 512,000-byte blob policy and projects only task/account paths from textual process/build receipts; original and projected hashes are both recorded. Numerical inputs, Core, ELF and request/return journals retain their original bytes.

The earlier synthetic MEM and learned-decision replay manifests are immutable. In particular, the earlier result's `native_gate_prediction=false` stays unchanged. This new stage can establish the narrower learned-gate-plus-memory execution claim only after its recorded qualification succeeds.
