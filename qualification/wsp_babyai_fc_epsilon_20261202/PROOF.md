# Whole-fc scaling with a separate LayerNorm epsilon profile

Status: Root-reviewed, fixed design authorized for one execution after source and Git freeze. The reviewed design is retained unchanged in PROOF.design.md; this implementation document adds the runtime evidence boundary below.

## Why the previous gauge is insufficient

The completed channel59 gauge is an exact real reparameterization of the published WeightCode BabyAI edit and has an exact original-word inverse. It removed 64 overflowing Half parameters and preserved measured F32 behavior. Actual Half inference nevertheless produced infinite fc outputs on eight of the 101 disclosed probes. The source of the remaining failure is therefore an activation conversion, not merely a storage parameter.

## LayerNorm algebra

Write LN_eps(u)=gamma*(u-mean(u))/sqrt(var(u)+eps)+beta. For s>0, mean(u/s)=mean(u)/s and var(u/s)=var(u)/s^2. Therefore LN_{eps/s^2}(u/s)=LN_eps(u) in real arithmetic.

With eps held fixed, the normalized centered term instead changes by r(v)=sqrt((v+eps)/(v+s^2 eps)). This depends on sample variance v. A fixed channel gamma generally cannot compensate it on all inputs. Changing epsilon is thus an explicit new computation profile and is not a pure weight edit in a program whose constants are frozen.

Take s=2^k. Scale every entry of fc.weight and fc.bias by2^-k, preserve the rest of the network, and set the Python epsilon to ldexp(old_eps,-2k). Both F32 scaling and inverse word recovery are checked; real algebra does not by itself establish finite-precision bit equality.

## Select k from a range bound, not task scores

The earlier execution retained actual Half preFC values for all101 probes. Only the fc and subsequent epsilon change, so the new profile has the same mathematical preFC graph; actual probe execution must still match those saved Half words.

For each k in0..7, round the scaled F32 weights and biases to their actual target Half values. Let S=sum_j |z_j W_j|+|b| for a row and output. Every finite Half product is exactly representable as a normal F32 number (or zero), and the largest possible positive4096-term sum is far below F32 overflow.

Compute Shat as the F64 positive dot and bias. With M=8194 and gamma_M(u)=Mu/(1-Mu), gamma_M(2^-53)<2^-39 and 1/(1-gamma_M)<1+2^-38. Thus S is enclosed by the next F64 number above Shat*(1+2^-38). Under the pinned CPU float-accumulation contract, gamma_M(2^-24)<2^-10, so another outward product by1+2^-10 bounds the magnitude of the pre-cast fc output. Both factors are exactly representable; one nextafter toward infinity encloses each multiplication's rounding.

Require every bound to be at most32752, half of65504. Select the smallest k satisfying this predetermined criterion. If none exists within0..7, abstain before constructing a model. Up to eight bound computations count as actual analysis work; they are not model forwards or gradient training, and their cost is recorded. Independently recompute each maximizing positive sum with Fraction.

The theorem is conditional on the audited float-accumulation path, nearest rounding and finite actual Half operands. The installed source points at PyTorch70d99e998b4955e0049d13a98d77ae1b14db1f45. MKLDNN and Half reduced-precision reduction are disabled in this profile. A source audit does not replace actual executable checks or establish a theorem for another backend.

## Epsilon and caches

The CPU Half LayerNorm path converts Python epsilon to float and computes moments and local affine arithmetic in float. Its returned all-Half mean/rstd caches use Half. The original float epsilon is greater than2^-17. For k<=7, the scaled float epsilon remains a normal number greater than2^-31. With nonnegative finite variance, the reciprocal square root is below sqrt(2^31)<46341, safely below65504. Actual finite cache values and output parity are checked in separately counted native_layer_norm calls. No claim is made that all LayerNorm or later head outputs follow this fc bound.

## One candidate, disclosed development only

Run exactly two101-row qualifications on the selected profile, one F32 and one actual Half, comparing against archived baseline logits and stages. Record bit equality, magnitude errors and argmax separately. Half stages, final logits and caches must be finite before rollout. The F32 profile must preserve the101 baseline argmax decisions.

If qualified, run only the selected actual Half profile on the existing128 old and128 new development seeds. Preserve all outcome fields, per-seed changes, first nonfinite examples and complete cost accounting. Do not change k, epsilon, constraints or seed sets after any outcome. The final1024 worlds remain unexecuted. Failure is a result; it is not a reason to silently expand the search.

The inverse restores the original gauge's F32 words and original Python epsilon hex. Quantized Half storage alone cannot reconstruct the original F32 model; a separate exact backup is required.

## Actual implementation evidence boundary

The selected exponent, whole-model backup, exact old/new word patch, restored words and old/new epsilon hex values are sealed before model construction. Both qualification calls are counted separately from the two native_layer_norm cache audits. Captured preFC words must match the archived dtype-specific inputs. Half fc output magnitude is checked against the predetermined 32752 target. Neither the standalone centered F64 variance diagnostic nor returned Half caches exposes the kernel's internal variance; nonnegative finite float variance remains a source-bound premise. Actual cache finiteness and output parity are measured. No mathematical equality is inferred from tolerance. New worlds, gradient steps and final1024 access remain zero.
