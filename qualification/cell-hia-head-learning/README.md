# Native supervised head learning, with a frozen confirmation

This experiment makes five head parameters learn through actual HIA calls. The
new candidate is separate from the accepted population and its original
batch-SGD rule. Python computes the sigmoid, transports state, selects fixed
rows and evaluates controls. The score, learning-rate multiplication, parameter
addition and parameter-box projection execute in retained native HIA artifacts.

## Audit and reuse of existing kernels

`cell_biomimetic_kernel/state_q24.hepta` exports scalar eligibility and
homeostasis functions. Eligibility is a bounded trace and does not itself
update a model. The retained `plasticity_q24.hepta` body computes per-coordinate
three-factor deltas, then coordinate clipping and radial L1 rescaling; it does
not add those deltas to weights. Treating either output alone as a learned
parameter would omit a necessary operation.

The composition here uses the old vector body with eligibility equal to the
new **raw supervised score** and modulator `m=Q`. Its original, unchanged
arithmetic produces `RNE(rate * score / Q)`. We feed each resulting delta to
`cell_homeostasis(theta, max(delta,0), max(-delta,0), Q, -8Q, 8Q)`.
The scalar's multiplication by `Q` is exact, so its output is the bounded
parameter `clip(theta + delta, -8Q, 8Q)`. These are five scalar calls per sample,
including the bias. The old vector ABI admits width 5; no width-4 adapter is
implied. Sign selection and buffer marshaling occur on the host.

All original archive members, original/adapted sources, build records and both
shared objects are hash-verified before loading. The source manifest pins the
old compiler at `1f42d962952a9ab76ac9d09be453d074e587b7fb`. The raw-score source,
wrapper, Core and machine artifact are pinned separately. This experiment
**reuses** these previously built artifacts; it does not report a new compiler
execution, selfhost qualification or loaded-memory attestation. The historical
borrowed-byte adapter only changed the export and appended its typed wrapper.

## Exactly which learner is being tested

The parent is the zero goal head from the original fixed `constant_mode`, seed
27011, phase-1 training artifact. We verify the original file hashes and
reproduce all original arrays from the pinned task generator before training.
Only its four cue features and teacher goal labels enter learning. The fifth
feature is a constant bias. No confirmation labels enter training.

Let `Q=2^24`, `x=(cue_0,...,cue_3,1)`, `z=theta dot x`, and
`p=sigmoid(z)`. The head represents the difference between class-1 and class-0
logits. For a supervised label `y`, the log-likelihood gradient is
`(y-p)x`; it is not a gradient with respect to the probability itself. The
negative log-likelihood Hessian is `p(1-p) x x^T`.

The exact native integer recurrence is:

```
p_q = clamp(RNE(Q * host_sigmoid(dot(theta_q/Q, x_q/Q))), 1, Q-1)
s_q[i] = RNE((y*Q - p_q) * x_q[i] / Q)           # native raw score
d_q[i] = RNE((Q/64) * s_q[i] / Q)               # native plasticity
theta_next_q[i] = clip(theta_q[i] + d_q[i], -8Q, 8Q)  # native scalar
```

Every row is visited in its original order, for exactly eight passes, giving
2,048 updates. Parameters start at zero. The learning rate is exactly `1/64`.
All four cue coordinates must be within `[-4,4]`; exceeding the domain refuses
the experiment. Features are rounded to Q24. Supervised labels can disagree
with the model, so probabilities are explicitly clamped to the interior rather
than using the sampled-policy endpoint restriction as a learning heuristic.

Each score coordinate is bounded by `4Q`. Therefore every delta is at most
`Q/16`, and the five-coordinate delta L1 norm is at most `5Q/16`. We configure
the retained vector caps to those exact values: its gradient clipping and
radial rescaling cannot activate on this admitted domain. Parameter projection
onto `[-8,8]^5` remains part of the learner. The prior eligibility history is
not used. A projected historical trace would not equal this current gradient.

The two-logit export assigns rows `(-theta/2, +theta/2)` and the analogous bias.
Confirmation reloads this candidate and verifies its exact logit difference.
This coordinate choice is a new learner; it does not preserve the step size of
the original two-row batch-SGD rule. The report derives a new update-rule digest
from implementation files, configuration and all native identities. No owner
policy is migrated or adopted here.

## Error argument and its limits

The following argument concerns Euclidean norm and the parameter **box**.
It does not assume that the earlier radial L1 trace retraction is nonexpansive.
For each admitted augmented feature vector, `||x||_2^2 <= 65`, so its logistic
loss gradient has Lipschitz constant at most `65/4`. The Jacobian of an ideal
unprojected update is `I - eta*p(1-p)*x*x^T`. Its eigenvalues are 1 in directions
orthogonal to `x`, and `1-eta*p(1-p)||x||^2` along `x`. With `eta=1/64`, their
absolute values are at most 1. The parameter-box projection is 1-Lipschitz in
Euclidean norm, so each ideal per-example map is nonexpansive. It need not be
contractive, and this argument does not prove objective convergence.

Let `epsilon_h` bound the host sigmoid/dot discrepancy from the real sigmoid at
the current represented parameters and features. Interior clamping gives
`|p_q/Q-p| <= 1/Q + epsilon_h`; the endpoint allowance is `1/Q`, not half that.
Each score rounding contributes at most `1/(2Q)` per coordinate, and delta
rounding contributes the same. Exact scalar addition and box clipping introduce
no additional error relative to the already quantized delta. One map differs
from the ideal represented-feature map by at most

```
B_step = eta * ((1/Q + epsilon_h)*sqrt(65) + sqrt(5)/(2Q))
         + sqrt(5)/(2Q).
```

Starting from the same zero head, nonexpansiveness bounds the accumulated error
after `T` updates by `T*B_step`. This is finite accumulated error, not decay.
For comparison to the original unquantized inputs, the four rounded coordinates
have total Euclidean error at most `1/Q`; the bias is exact. Within the parameter
box, `||theta|| <= 8*sqrt(5)`. The extra per-step perturbation is bounded by

```
B_feature = eta/Q * (1 + 8*sqrt(5)*sqrt(65)/4).
```

Thus the corresponding ideal original-input bound is `T*(B_step+B_feature)`.
The code logs every actual probability and its grid error, checks every native
integer transition against an independent `Fraction` oracle, and compares host
sigmoids against an 80-digit decimal calculation at every native state. It also
tracks an independent 80-digit represented-feature training trajectory. The
declared `epsilon_h=1e-12` is checked numerically against these calculations;
this is not an interval proof of libm or the decimal exponential. Comparisons
to the binary64 controls remain recorded numerical checks of the analytic
real-arithmetic argument, with a separate `1e-10` reference allowance.

## Frozen protocol and separate confirmation process

`PROTOCOL.json` fixes all conditions, gates, sample counts and phases. Formal
training first verifies that every source/protocol byte matches a Git commit.
It writes candidate artifacts and a `FREEZE.json` containing their hashes before
the separate confirmation command generates any phase-151 sample. The generator
uses independent phase streams conditional on the same fixed synthetic world.
The panel has 4,096 rows. Phase 150 is reserved for development and is marked
separately; it cannot be relabeled as formal confirmation.

Two one-sided inferential statements share `alpha=.05`: native accuracy and the
paired improvement over the unchanged zero parent. The accuracy Hoeffding radius
is `sqrt(log(40)/(2N))`; the paired `[-1,1]` improvement radius is
`sqrt(2*log(40)/N)`. The fixed empirical and confidence thresholds and float-path
agreement tolerances are all in the protocol. Failure is retained; another seed,
phase, learning rate or number of passes cannot substitute for this condition.
This panel establishes only the declared synthetic goal-learning result.

Run training and confirmation as two processes, using fresh output:

```
python -B qualification/cell-hia-head-learning/run.py train \
  --input-root /absolute/constant_mode-27011 \
  --score-root /absolute/hia-local-credit-run-01 --output /absolute/new-run
python -B qualification/cell-hia-head-learning/run.py confirm \
  --input-root /absolute/constant_mode-27011 \
  --score-root /absolute/hia-local-credit-run-01 --output /absolute/new-run
```

For development only, pass `--development` to both commands. All reports, raw
native steps, original input copies, candidate files and failures are retained.
The smaller development panel still reports the formal confidence gates; with
512 rows its accuracy lower-bound gate cannot pass even at perfect accuracy.
No global credit assignment, recurrent parameter learning, entire HIA agent
runtime, distributed writer authority, architecture advantage or RSI is claimed.
