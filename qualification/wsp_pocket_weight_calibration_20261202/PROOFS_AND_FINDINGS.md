# pocket4: actual LoRA changes and the calibration bottleneck

## Result and scope

The latest chronological resident candidate is a real 2,379-element F32 LoRA
artifact, not the 4,324-element Hepta Neuron prototype. Its six tensors belong
to a Laya price scorer and an ACT/ESCALATE head. This investigation reads the
complete candidate and parent containers and a pinned subset of their actual
base tensors. It does not run the model, train another candidate, change an
active pointer, or establish future trading value.

The important finding is a mismatch between an apparent training improvement
and the change that survives the existing output pipeline. On the same 32
unique saved training predictions, normalized raw multiclass Brier improves by
0.000699882495530435. Applying each checkpoint's already frozen, same-budget
centered calibrator reduces that difference to 0.0000002021803000573641. Both
raw argmax predictions and both calibrated argmax predictions remain unchanged
between parent and child. These are retrospective training measurements.

The child's calibrated Brier, NLL and hit count exactly match the values
stored in its candidate manifest when recomputed in Python float64 from the
original saved raw receipts. This does not establish GPU forward parity. The
raw training receipt from the original training loop used a different numeric
reduction; we retain its distinction from the normalized saved-prediction
calculation rather than relabeling their small differences as model errors.

Of the total squared probability update, 42.4444181% is a change of mean. Of
the remaining centered update, 94.7441974% is along the parent's existing
centered direction. The transverse part is only 3.0250077% of the total update
energy. The parent and child centered directions differ by approximately
0.0528984 degrees. The energy decomposition and projection identities are
verified with exact rational arithmetic; the reported angle uses float64.

Mean shifts are removed by centering. A positive radial scaling alone is
removed by re-fitting an interior scalar coefficient. The finite actual
update also has a transverse component, so the energy percentages are not an
additive causal attribution of realized Brier gain. They identify directions
that the calibrator cannot use on their own, and explain why raw-loss or
factor-norm progress is an inadequate target for a weight-edit planner.

## Provenance

| Object | Bytes | SHA-256 |
| --- | ---: | --- |
| Latest adapter | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| Frozen parent adapter | 9,572 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| Full base safetensors | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| Deployed centered calibrator source | 10,137 | `623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96` |
| Deployed price baseline/value source | 22,193 | `e6b3938326db59804fe794034c6e632c823c91788c16c51710538c8bb687d06e` |

The 32 parent/child receipts are joined by unique row identity and additionally
require equal price-input identity and profile. Their labels were already used
for training and scalar calibration. All have a 300-second horizon; their
recorded anchor range is about 6.64 hours. Nonoverlapping target intervals are
not a statistical-independence certificate. No hypothesis-test significance,
confidence interval, independent holdout, or future-profit claim is made.

`PARAMETER_AUDIT.json` binds the exact factor inspection to original binary
words. `CALIBRATION_GEOMETRY.json` contains safe aggregate results;
`CALIBRATION_GEOMETRY.private.json` retains the exact rational quantities.
The generic scripts take the original private evidence as input. They do not
embed the private weights or row records in public source.

## 1. The deployed scalar solve is already a closed-form optimization

Let there be n observations and K classes. Let p_i be the normalized raw
probability vector, y_i its one-hot label, μ = (1/n) Σ p_i, and π a fixed
strictly positive prior. Define r_i = p_i − μ. The deployed family is

    q_i(λ) = π + λ r_i.

For a future raw probability p, this is a + λp, where a = π − λμ. Requiring
a ≥ 0 and 0 ≤ λ ≤ 1 ensures a valid probability vector for every p in the
simplex. A sufficient bound, and the one implemented in the deployed source,
is

    0 ≤ λ ≤ λ_max = min(1, min_{k: μ_k > π_k} π_k / μ_k).

Let r be the concatenation of all r_i and e the concatenation of y_i − π.
Set N = <r,e> and D = <r,r>. The mean Brier loss is

    L(λ) = L(0) − 2λN/n + λ²D/n.

Therefore λ* = clip(N/D, 0, λ_max) when D > 0. If D = 0, the prior is the
whole family and λ = 0 is sufficient. This is the existing deployed method,
not a newly discovered repair. Its float64 implementation also handles
constant labels, constant predictions and simplex roundoff explicitly.

For the actual saved predictions, both optima are interior:

| Quantity | Parent | Child |
| --- | ---: | ---: |
| N | 0.04321785846013477 | 0.04313058341377534 |
| D | 1.0935396478427921 | 1.085017551295734 |
| λ* | 0.03952107136251524 | 0.03975104675704882 |
| λ_max | 0.09012180778832085 | 0.09029649466914887 |
| Gain over the same prior | 0.00005337550213556466 | 0.00005357768243561805 |

Values in this table come from the exact-real refit of the stored binary
numbers, then converted to float64 for display. Their last bits need not equal
NumPy's float64 reduction in the original calibration implementation.

At an interior optimum,

    L(0) − L(λ*) = N²/(nD),
    q − π = r <r,e>/<r,r>.

Thus the usable calibrated signal is the projection of label residuals onto
the centered prediction direction. Merely changing the magnitude of that
direction cannot improve this interior objective. This statement is a
finite-population scalar-calibration optimum, not a global neural-network or
NDU optimum.

## 2. Exact invariances and the useful update subspace

Suppose another set of valid raw probabilities has the form

    p'_i = ν + c(p_i − μ),  c > 0.

Its mean is ν and its centered residual is r' = cr. Then N' = cN and
D' = c²D, so an interior optimum satisfies λ'* = λ*/c. Consequently

    π + λ'* r' = π + λ* r.

The calibrated predictions are exactly identical in real arithmetic. The
claim requires both solutions to remain interior and the transformed raw
vectors to remain in the simplex. It makes no claim about inputs absent from
the finite record. If the same affine relation held for every possible input,
the equality would extend to those inputs as well; that premise has not been
established for the actual network.

For an arbitrary actual update δp, decompose it as

    δp_i = δμ + δr_i,
    δr = αr + t,   α = <δr,r>/<r,r>,   <t,r> = 0.

The centered and mean components are orthogonal, as are αr and t:

    ||δp||² = n||δμ||² + ||αr||² + ||t||².

All these identities hold exactly in the retained rational certificate. In
this case α ≈ −0.003904610827208181. Most of the centered change is a small
contraction of the existing direction. The complete actual update is
r_child = (1 + α)r_parent + t. Because 1 + α > 0, its calibrated result depends
on the direction r_parent + t/(1 + α), with the same interior qualification.
This gives a precise interpretation of the small angle without assuming
that every coordinate has a separately identifiable causal contribution.

For local planning, differentiate the interior objective on the space of
column-centered residuals. If C removes the mean across samples for each
class, then

    ∇_p L* = −(2λ*/n) C(e − λ*r).

It is orthogonal to the parent radial direction, and centering annihilates
constant shifts. This analytic derivative is a diagnostic of the objective;
this investigation does not use it to perform a training step. An eventual
closed-form readout solve must also respect each row's probability-simplex
tangent, the admitted weight coordinates, numeric rounding, and downstream
policy value. The stored probability records alone do not provide the hidden
activation matrix needed to infer an implementable readout edit.

## 3. The calibration cannot generally be folded into one affine logit map

This result prevents an overly broad proposed shortcut. It does not exclude
editing earlier nonlinear circuits or adding a nonlinear calibration head.

**Proposition.** Let K ≥ 2, λ > 0 and a_k > 0 for every k, with Σa_k = 1 − λ.
There are no finite A and b for which, for every z in R^K,

    softmax(Az + b) = a + λ softmax(z).

**Proof.** Fix a coordinate j and let z = t e_j with t → +∞. The right side
converges to a + λe_j, which has strictly positive mass in every coordinate.
If column j of A has unequal entries, softmax(t A_:j + b) converges to a vector
with zero mass outside its maximum entries. That contradicts strict
positivity. Every column of A must therefore be constant across rows, so
A = 1c^T. Adding Az then changes every logit by the same scalar, and
softmax(Az+b) = softmax(b) is constant. The right side varies with z because
λ > 0, another contradiction. QED.

The actual interior coefficients have strictly positive intercepts, so the
proposition applies to their ideal real-arithmetic maps. It rules out an
exact global compilation into a fixed bias, temperature, or general affine
transformation of the existing logits. It does not rule out a fit on a finite
set, an approximation, a richer nonlinear representation, or a change of
architecture. Those alternatives need their own validation and cost budget.

## 4. Inspect effective weights, not just LoRA factors

The deployed source has no alpha/rank multiplier: the relevant effective
adapter is BA. The price scorer's first adapter is rank 2, while the second
and the action adapter are rank 1. The action adapter uses only the first 64
columns of a 256-column base head. Missing parent action A is not treated as
an observed zero matrix: the justified parent effective action contribution
is zero because its B is initialized to zero.

| Effective parent-to-child update | Coordinates | Exact matrix rank | Frobenius norm | Maximum magnitude |
| --- | ---: | ---: | ---: | ---: |
| scorer.1 | 3,072 | 4 | 0.006038992989792294 | 0.00037004758266832817 |
| scorer.3 | 768 | 1 | 0.0019524193524842236 | 0.0002603453037336237 |
| act_head.2, selected columns | 128 | 1 | 0.0013765276374831568 | 0.000294114677581829 |

A difference of two rank-r matrices can have rank as large as 2r. Thus it is
incorrect to call the entire first scorer update rank 2 merely because each
checkpoint stores rank-2 factors. Its exact rank is 4, although the smallest
singular value is tiny. A separate float64 SVD reports singular values about
0.006013, 0.0005249, 0.0001948 and 0.00000007062. These are numerical
descriptions, not interval-certified spectral bounds.

LoRA factors also have a gauge freedom: BA = (BG)(G^-1 A) for any invertible
G in exact real arithmetic. Factor distance can change while the represented
matrix does not. An edit budget should therefore bind the exact effective
matrix change, the actual stored-word change, and the execution profile
separately. Gauge equality in real arithmetic does not guarantee equality of
staged F32 operations or BF16 storage.

The action B rows are exact sign opposites. Their effective rows remain so in
real arithmetic. For fixed input features x, fixed temperature T and a zero-B
parent, the logistic derivative bound gives

    |Δp_ACT| ≤ (||d||_∞ / (2T)) ||x_first64||_1,
    |Δp_ACT| ≤ (||d||_2 / (2T)) ||x_first64||_2,

where d is either effective adapter row. The measured coefficients are about
5.4690e-8 and 1.8099e-7, respectively, at the recorded T = 2688.9150390625.
There is no admitted activation bound, so these are conditional inequalities,
not measured small changes in the actual model's probabilities. In particular,
a large temperature alone does not prove that Adam's updates are small;
adaptive moment normalization changes the effect of rescaling a loss.

## 5. What this closes and what remains

The actual weight inventory, factor interpretation, changed effective
coordinates, binary decoding, scalar calibration mechanics and complete
saved-prediction decomposition are now reproducible. No model compute was
required for these conclusions. A failed initial endianness interpretation
was caught before any report or model execution and retained as a failure
prefix; the final analysis checks all 4,692 parent/child words against the
original complete safetensors bytes.

The next useful quality experiment must bind the hidden features, the complete
output calibration rule, and a genuinely separate causal evaluation
population. It should compare a fixed-budget direct readout edit with training
under the same data and information access. Refitting calibration must either
be permitted equally for all arms or frozen equally. A weight edit that only
changes an already quotiented direction should be rejected before expensive
full-model evaluation.

The existing source also evaluates price value against uniform, prior and
linear-softmax references on the same observed future windows. That gate is
distinct from these training diagnostics, and neither establishes execution
profitability. Stale market input, unavailable broker catch-up evidence and
unbound execution ownership cannot be repaired by an unsupported claim about
weights. This work leaves those live controls intact while continuing the
isolated research program.
