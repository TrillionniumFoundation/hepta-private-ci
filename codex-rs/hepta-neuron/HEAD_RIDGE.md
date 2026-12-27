# Native ridge compilation for fixed Cell representations

`HeadStatisticsV1` already defines exact, unregularized Q48 moments for bounded
unit-weight Q24 observations. `compile_head_ridge_v1` completes the numerical
path from those moments to an immutable `CellHeadV1` action-head candidate.
The supplied head retains its value row, uncertainty row, abstention threshold,
cell identity and generation. Only the action rows and their biases change.
The returned head is a research candidate; publishing a generation and admitting
its actual runtime consumers remain responsibilities of the existing owners.

## Objective and exact aggregation result

Append a constant one to every real feature vector, obtaining `z = [phi, 1]`.
For action-major parameters `W`, one global prior `W0` and finite `lambda > 0`,
the implemented objective is

    sum_s ||y_s - W z_s||^2 + lambda ||W - W0||_F^2.

The bias is regularized. The loss is a sum, not a mean. With

    G = sum_s z_s z_s^T,   H = sum_s y_s z_s^T,

its normal equation is `W (G + lambda I) = H + lambda W0`. Since `G` is positive
semidefinite, `G + lambda I` is positive definite and the real-arithmetic
minimizer is unique. Disjoint shards contribute additive `G` and `H`; adding the
prior once after aggregation gives the same solution as centralized fitting.
Adding a regularizer to each shard instead changes its effective strength.
Averaging local fitted heads generally solves a different problem.

The existing moments contract binds the encoder, feature schema, normalization,
target units, objective, prior, generation and action identities. It rejects
duplicate sample identities and incompatible shards. This compiler requires a
new explicit sum-loss objective identity and the canonical numerical prior
identity; it does not reinterpret existing moments or prior digests. Prior rows
are hashed in action-name order, and their numerical order must match the
destination contract when fitting. Signed zero has one canonical identity.

## Native arithmetic and rejection boundaries

The exact integer moments are converted to binary64 real units. The compiler
scales the normal matrix by its largest diagonal, factors it with Cholesky, and
solves each action's right-hand side by two triangular passes. It does not form
an inverse. Prior multiplication is performed after scaling, which avoids an
unnecessary overflow for large finite regularization strengths.

A nonfinite scale, Cholesky pivot at or below `1e-12` in the scaled matrix, or
scaled normal-equation residual above `1e-11` causes an explicit rejection.
The pivot threshold is a numerical resolution screen, not a reported condition
number. The residual measures the rounded binary64 equations. Exact integer
aggregation does not make the floating-point optimum exact.

Each continuous coefficient must be finite and lie in `[-8, 8]` before rounding
to Q24, with nearest rounding and ties away from zero. An out-of-range optimum
is rejected. There is no clipping and no claim that clipping solves a
box-constrained ridge problem. The candidate's action parameters use the
existing native head format and digest; the other two rows remain byte-identical.

For `d` input features bounded by magnitude eight, each coefficient's Q24
rounding error is at most `1/(2*2^24)`. The absolute action-output difference
from the real affine map of the returned binary64 parameters is therefore at
most

    epsilon_q = (8*d + 1)/(2*2^24) + 1/2^24.

The final term covers the native head's truncation of its exact integer
accumulator. This bound applies to successful evaluations and does not promise
that all features in the box satisfy the head's output range. It does not bound
the statistical prediction error or the linear solver's error. If all queried
action outputs are valid and the continuous best-action margin exceeds
`2*epsilon_q`, quantization cannot reverse that best action.

## Reproduction interface

The example accepts bounded stdin JSON:

    cargo run --release -p codex-hepta-neuron --example head_ridge_fit < input.json

The request supplies the four representation/target digests, generation, feature
width, named actions, `lambda`, action-major `prior_parameters` including each
bias, the complete existing head template, disjoint shards of Q24 rows, and
optional `query_features_q24`. Unknown fields are rejected. There are at most
256 shards, 65,536 total training rows, 64 features, 16 actions, 4,096 queries,
and 16 MiB of input. Prior and objective identities are computed by the native
implementation.

The output contains continuous fitted coefficients, complete Q24 weights/biases,
candidate and source identities, numerical residual and rounding bounds, native
query action scores, and separate aggregation, fit/compile and query timings.
The query driver passes through supplied features; it is not a fresh learned
encoder execution. JSON parsing, process startup, data collection and source
encoding are outside the reported native phase timings.

Tests cover distributed/central equivalence, a local-head averaging counterexample,
nonzero prior and bias semantics, source/template mismatches, unresolved systems,
out-of-range optima, prior action permutations, extreme finite regularization,
a correlated multiaction system, and actual native `CellHeadV1` evaluation with
unchanged value/uncertainty behavior.

This closes a fixed-representation numerical integration step. A cross-user
training service still needs actual trajectory ownership and outcome labels,
representation coverage, task-disjoint evaluation, publication/retention and
rollback, network/resource accounting, and measured benefit from Cell routing.
