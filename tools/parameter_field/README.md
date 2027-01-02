# Known-feature observable readout inverse

This directly solvable parameter-field subproblem takes a fixed hidden-feature
matrix and complete normalized finite log probabilities. It returns a float64
readout, numerical rank, condition number, remaining parameter dimensions and
measured residual. It supports research and diagnostics; an unknown backbone
and behavior on unobserved inputs require additional work.

## Interface

    from tools.parameter_field.observable_readout import solve_observable_readout
    result = solve_observable_readout(hidden, complete_log_probabilities,
                                     prior=initial_readout)

Shapes are hidden [n,d], probabilities [n,V] and prior/field [V,d]. A constant
feature represents a bias. The field is result.field and metadata is
result.diagnostics. Negative-infinite one-hot log probabilities are rejected:
a finite softmax cannot give exact probability one to one of multiple outcomes.
Greedy tokens and a top-k table are not a complete probability matrix.

The default requires the centered-log-probability residual to satisfy
atol + rtol * absolute target. Otherwise ObservationMismatchError is raised.
require_consistent=False explicitly requests a projected least-squares fit
and keeps its measured residual. Numerical acceptance is not a quality claim.

## Formula and proof

Let C=I-11^T/V, D=log(P)C, H=U Sigma V^T, and W0 be the supplied prior
(zero by default). Retain singular directions 1,...,r according to rcond.
Set R=D-H(CW0)^T. The update is

    Delta W = R^T U_r Sigma_r^(-1) V_r^T,
    W = W0 + Delta W.

R is row-centered. Delta W has zero output-row mean and lies in the retained
feature row space. The prior's unobserved-feature and common-row components
remain unchanged. The implementation removes numerical row-mean drift.

Decompose any allowed update in the orthogonal singular coordinates and the
common-row/centered output coordinates. Unobserved and common-row components
cannot reduce the residual, so minimum norm sets them to zero. The retained
least-squares normal equations give coefficient R^T u_j/sigma_j. This proves
the unique minimum-norm least-squares update. With all nonzero directions
retained and consistent equations it is the unique closest exact readout to
W0. The original generating weights may be another feasible array.

The chosen numerical model has (V-1)r observable and Vd-(V-1)r remaining
parameter dimensions. Even at r=d, d common-row gauge dimensions remain.
For fixed H, centered observation noise E amplifies by at most
||E||_F/sigma_r on the retained space. Noise in H is a separate error source.

## Computation and qualification

For n>=d a dense thin SVD costs order n*d*d; output products cost order n*V*d.
Storage includes n*V observations and V*d weights. Complete probabilities and
known feature coordinates provide substantially more information than output
tokens. This NumPy float64 reference requires separate dtype/model/Worker
validation before any native export.

Tests use independent rational projectors, a closest-prior Pythagorean
identity, inconsistent/zero/truncated systems, least-squares stationarity,
gauge behavior and input preservation. Invalid, complex, one-hot and
unrepresentable inputs fail explicitly. A fixed compatibility run compares
with the previously qualified inverse on 256 saved hidden rows and full
native score observations, without reading generating weights, labels,
holdout or executing a model.

R17's held-out quality failure remains unchanged. Numerical inversion,
population quality, efficient decentralized training and activation are
distinct properties.

## Joint hard-target edits

For fixed features and several requested target margins, use the bounded
[joint margin solver](JOINT_MARGIN_READOUT_ZH.md). It minimizes the combined
weight displacement while preserving a supplied feature subspace. The solver
reports numerical convergence and actual stored-weight gates separately;
full model execution and retention evaluation remain explicit caller tasks.

## Affine energy under feature transport

For a quadratic editing cost in old feature coordinates, use
[affine metric transport](METRIC_TRANSPORT_ZH.md). The API preserves the
penalty factor, its right-hand side and the orthogonal residual when applying
a known coordinate map. It supports rectangular maps and priors outside the
map's range, and reports numerical rank and stationarity. The accompanying
perturbation bound requires externally established full-panel drift bounds.

## Random terminal observations

For repeated binary outputs from the declared phase HCSN family, use
[endpoint counts and phase contraction](ENDPOINT_COUNTS.md). The APIs merge
compatible observation counts and return rational outer parameter regions
with a fixed-budget coverage statement. Sampling cost, unique F32 recovery
and task acceptance remain separately measured quantities.

## From parameter regions to future loss

For the declared C4 phase family, [population risk bounds](PHASE_RISK_BOUND.md)
convert a jointly covered parameter region into a conditional bound on future
expected excess log loss. The bound uses a common initial distribution and an
exogenous observation schedule; it does not certify per-history error, tail
risk, finite filter arithmetic, or production acceptance.


## Direct minimax F32 selection

`kl_minimax_f32.py` chooses actual storage values minimizing the maximum endpoint KL inside an exact parameter interval. The ordered-F32 search uses rational sign and objective bounds, with explicit unresolved states. See `KL_MINIMAX_F32.md` for the proof and predictive-risk scope; `test_kl_minimax_f32.py` checks six independent regression cases.
