# Ordinary affine response: exact state reduction, exposed-data DEV

The completed fresh dual-response study is immutable at
93455577f213e53586090eb5263b99b47df67e12. Its HCSN utility failed and ordinary
linear passed all four self-utility groups. Those data are now exposed.
This study introduces no head fit, state-parameter fit, new task, or fresh
qualification. It strengthens the ordinary implementation using a derived exact
identity; it cannot improve its mathematical prediction class.

## Derivation

For the existing ordinary linear backend, let L(y) be its linear state proposal
including recurrent feedback and the fixed one-half self term. Let E(x) be its
linear input contribution and c the bias/threshold contribution. D and D_h are
the existing diagonal full/half relaxation factors. Each step is

    y_h = (I-D_h)y + D_h[L(y)+E(x)+c]
    y_next = (I-D)y + D[L(y_h)+E(x)+c].

Two trajectories share the same initial state, parameters, clock, markers and
read-only query channel. Their only input difference is the already marker-gated
payload. Set d=y_real-y_reference, delta_x=x_real-x_reference, initially d=0.
Linearity gives exactly

    d_h = (I-D_h)d + D_h[L(d)+E(delta_x)]
    d_next = (I-D)d + D[L(d_h)+E(delta_x)].

Consequently the same linear_step function can evolve one response state with
zero initial state, zero bias, zero threshold, and only already gated payload
inputs. Recurrence normalization, gain, features, theta=1 and both meshes remain
identical. Do NOT clear markers before gating payload. Clear their additive
fast-input contribution only after applying the existing validity gate.
Slow response features are real held values and zero age differences.
The response head is (delta_feature/scale) @ W[:-1] * output_scale; no intercept
or TRAIN center is reapplied. These cancel in the original two-trajectory rule.

This argument uses affine linearity. It does not apply to nonlinear HCSN or tanh
by renaming their states. Finite-precision equivalence is checked separately.
The single-state implementation deliberately retains the original same-size
zero eligibility and its arithmetic. Savings must therefore not be attributed
to giving only this control an eligibility-free implementation.

## Fixed verification and measured cost

Use all original fresh arrays from population 900137 and paired seed 900139,
both model seeds, both existing priors, six times and two meshes. Reference
original files and source hashes without modifying any. New operator API accepts
only observed inputs and frozen parameters; targets enter only later reporting.

For each seed/regime execute ABBA: A is a newly run real-plus-matched ordinary
linear pair; B is the new single response trajectory. Each has two repetitions.
There are 16 actual old checkpoint encoders and 8 new ones. Compare each repeated
A feature with its original raw archived features bitwise; B repetitions must
be bitwise identical. Compare B against A's feature difference and frozen-head
response within 1e-10 absolute. Do not refit a head to achieve equivalence.
MSE differences are descriptive, not a new accuracy success claim.

Report original dual and new single wall times, all executed encoding overhead,
actual state/tangent dimensions, checkpoint/cache bytes and whole-process cost.
Two timing pairs are descriptive, not a confidence interval. The new online
ordinary state has 224 fast floats rather than 448; this implementation retains
224 tangent workspace floats. Slow values/ages remain under the same public
contract even though pure ages cancel in the prediction rule. Store original
measurements and errors, not just a claimed twofold saving. A failed identity
aborts the equivalence claim without changing the original fresh results.
