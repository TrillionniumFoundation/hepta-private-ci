# Exact positive channel gauge before the BabyAI LayerNorm

The pinned architecture is conv2 -> FiLM2 -> ReLU -> channel,x,y flatten -> fc -> LayerNorm(eps=1e-5) -> ReLU -> head. The conv2 output has one consumer and no residual/shared branch.

For channel c, write z_c = ReLU(C_c(z1)*(1+gamma_c(h))+beta_c(h)).
For positive s=2^k, scale the conv2 output row and bias and the FiLM2 beta row and bias by s. Keep gamma unchanged. Then, in exact real arithmetic, z'_c = s*z_c. Divide every fc coefficient consuming that channel's64 spatial coordinates by s. Consequently every fc pre-LayerNorm coordinate, including unchanged fc.bias, is identical. LayerNorm's mean, variance, epsilon and affine parameters therefore receive identical real inputs; all subsequent outputs are identical.

This does not scale fc output rows or compensate through LayerNorm. Per-neuron output scaling is blocked by normalization coupling, and even a common scalar changes the epsilon term unless epsilon is changed too. No epsilon change is admitted in this experiment.

## Deterministic selected gauge

The only overflowing channel in the already published checkpoint is c=59. The smallest integer k>=0 satisfying max_abs(fc[:,3776:3840])*2^-k<=65504 is4. Incoming scaled tensors also fit the finite half range, so the lower and upper feasibility requirements intersect. The chosen exponent depends only on stored weights; no labels, seeds or forward outcomes select it.

Exactly16387 F32 words change:16384 fc words,2 conv2 coefficients,1 beta bias. The other attempted zero regions remain identical. The full20-tensor inverse must restore dtype, shape and every F32 word, including signed zeros; no original checkpoint file is overwritten.

## Floating-point scope

An exact-real identity is established algebraically. Powers of two can additionally commute with a fixed floating-point arithmetic graph only when intermediate operations stay within the needed representable/rounding regime. F32 parameter round-trip equality alone does not prove that every possible input's activations obey that regime. This experiment separately records:
- original NumPy reference: arithmetic F64, final logits F32;
- actual official Torch CPU model in F32;
- actual official Torch CPU model in F16;
- F16 storage values decoded to F32 computation.

The F32 observational gate uses literal uint32 word equality. A separately declared diagnostic tolerance, |candidate-original|<=1e-5+1e-6*|original|, is reported independently and is not a global forward-error theorem.

Finite F16 parameters do not imply finite F16 activations or accumulators. The published compiler deliberately uses a large fc coefficient to saturate a LayerNorm unit. A gauge preserving pre-LN real values also preserves that potentially excessive dynamic range. Therefore trueF16 may fail even though all weights fit. Pre-fc, pre-LN and post-LN observations, and every final logit, are recorded; nonfinite values cannot be converted silently to actions.

The selected fc block has828 nonzero half-subnormal weights after conversion versus56 before; no additional nonzero F32 value rounds to zero in this block. Remaining rounding precision and platform underflow handling are experimental limitations, not repaired by the real-valued gauge identity.

## Fixed diagnostics and preservation

Use exactly101 already public evidence rows, then the existing seeds4100000..4100127 for old and new missions. No new seed draw or final1024 world is accessed. Existing source/seed/environment identities and paired mission fields are bound. Eligibility for development execution is fixed in advance: parameters, probe critical stages and probe logits must be finite; later nonfinite output halts that cell and records a failed/incomplete outcome.

For a paired reference/gauge evaluator, both policies execute on every observed input. If all their argmax actions agree, the entire second policy trajectory equals the executed trajectory by deterministic induction. Actual environment executions and policy-forward counts remain distinct. If argmax differs, a separate replay of that same frozen mission/seed set is allowed for descriptive quality measurement; the exponent never changes.

No gradients, optimizer steps, model-API calls, recompilation of the original WSP program, or edits to the frozen main-study checkpoints are used.
