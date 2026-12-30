# Exact protected subspaces still need validation after quantization

This is a synthetic arithmetic counterexample, not a result on a real Hepta
checkpoint. It does not change the Runtime commit currently running in CI.
The executable control and raw results are
`runtime_wsp_delivery/quantized_preservation_control.py` and
`runtime_wsp_delivery/quantized_preservation_control.json`.

## Counterexample

The parent row is W=(1,-4), and the protected feature is k=(1,1). Choose the
exact dyadic proposal Delta=(a,-a). Then k Delta^T=0 exactly, without a numerical
nullspace solver. Both parent weights are exactly representable in F32, F16 and
BF16. The amplitudes below produce different rounding at the two coordinates.

| Stored dtype | a | Stored change | Protected output drift |
| --- | --- | --- | --- |
| F32 | 3*2^-24 | (2^-22,0) | 2^-22 = 0.0000002384185791015625 |
| F16 | 3*2^-12 | (2^-10,0) | 2^-10 = 0.0009765625 |
| BF16 | 3*2^-9 | (2^-7,0) | 2^-7 = 0.0078125 |

The raw output includes a sequential F32 reference forward before and after,
so the F32 example does not rely on reporting an invisible real-arithmetic
weight residual. The F16/BF16 rows are upcast to that same F32 reference forward;
they do not qualify any GPU kernel or native Runtime F16/BF16 inference route.
The conversions use Python struct for F32/F16 and explicit finite-value
round-to-nearest-even BF16 bit rounding. No native Runtime model, HIA weight
editor or actual checkpoint is executed by this control.

## Conditional error bound

Let the actual stored parent W already be representable, and let Q be the
candidate storage conversion. Write

\[
\widetilde W=Q(W+\Delta W),\qquad
E=\widetilde W-(W+\Delta W).
\]

The applied edit is Delta W + E. Even if K_bg Delta W^T=0, its linear protected
drift is K_bg E^T. Therefore

\[
\|K_{\rm bg}(\widetilde W-W)^T\|_F
\le \|K_{\rm bg}\|_2\,\|E\|_F.
\]

This bound concerns exact multiplication of the stored numbers. Inference
rounding contributes its own error terms and must be included when comparing
actual executors. The example is deliberately tiny: its drift is not an
estimate of the average or worst-case behavior of a full model.

## Consequences for the WSP protocol

An editor should bind the checkpoint dtype and byte encoding before planning,
quantize the proposed candidate, and recompute the actual edit from final bytes.
Norm budgets and protected-output checks then apply to that actual edit. Full
model or policy validation must use the target executor and dtype, with the
declared numerical tolerance. A real nullspace removes one mathematical source
of leakage; it does not remove storage conversion or execution error.

The Runtime's existing exact-byte artifacts and F32 norm/forward guard provide
useful pieces of this protocol. Its F32 linear forward does not establish an
F16/BF16 full-model route. Applying an ideal F64 projector and citing its zero
residual would therefore be insufficient evidence of protected behavior in a
stored lower-precision checkpoint.
