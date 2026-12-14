# NDU controlled output generation: bounded references

Research status: mathematical and executable reference implementations. These
files are not a production generator or an efficacy claim for a foundation model.
The audited starting snapshot is
`b49ecb2b7b88c95a855572b815bc514ac8413ca2`.

The motivating question is whether a shared multimodal encoder can initialize a
joint output process whose refinement, stopping, and resource allocation are
controlled by recursive Neural Differential Utility. The model must distinguish
allocation of computation time from linear mixing of stochastic returns. Only
the latter has the usual quadratic Merton covariance term without further
assumptions.

## Finite generation control

`finite_control.py` supplies a complete finite Markov model and solves its
Bellman recursion. State includes all declared quality coordinates, remaining
physical budget, and a bounded urgency variable. Each legal refinement preserves
the cost of terminal decoding. The registered utility combines terminal joint
quality and urgency-priced refinement cost using nested entropic certainty
equivalents. Decoding is a hard physical cost; this profile does not charge a
separate utility penalty for decoding.

The solver maximizes over every legal action including STOP. Its guarantee is
conditional on the supplied transition model, state sufficiency, fixed objective,
and finite budget; it is not a guarantee about a learned neural critic. Floating
arithmetic is used, including the explicitly documented small-risk limit.

From the repository root, run:

```sh
python -m unittest discover -s experiments/multimodal_output_portfolio/control -p 'test_*.py' -v
python experiments/multimodal_output_portfolio/control/finite_benchmark.py
```

The benchmark writes `finite_results.json` in the working directory. It compares
the optimal policy with one-step greedy control, a declared fixed schedule, all
5,461 lists of length at most six, and all 24 fixed priority orders with completion
feedback. The list enumeration does **not** cover every possible precommitted
schedule: skipping a completed modality consumes no physical work. The 24
priority policies are also a restricted class and do not include arbitrary
value-based stopping. Comparisons share a hard budget ceiling; the output reports
actual expected and maximum consumption separately.

The tests include independent closed-form and exact-rational policy-enumeration
answers, delayed joint-completion value, recursive utility properties, and
pathwise budget preservation. Synthetic modality slots are not text, audio,
images, or video models.

## Divisible static portfolio reference

`portfolio_qp.py` solves a separate, deliberately bounded model: one to four
compatible divisible candidates, an idle remainder, a strictly positive definite
covariance matrix, box/simplex constraints, and at most two linear resource
bounds. Positive-risk solutions carry an exact feasible KKT certificate; the
zero-risk path enumerates all polytope vertices. Float inputs are converted to
the rational represented by their decimal string. Certificates concern those
converted coefficients.

This reference does not cover indivisible outputs, fixed setup costs, singular
covariance, cardinality constraints, computation-time SDEs, or nonlinear NDU.
It demonstrates where a constrained Merton reduction is valid and makes a
partial affordable allocation possible when rejecting a full-cap allocation
would lose feasible value.

## Evidence and scope

The surrounding repository already contains budget/receipt owners for modality
refinement and continuation values. Supplying feasible externally computed
values is different from implementing a numerical Bellman solver. The references
here close that limited mathematical implementation gap. Neural training,
calibration, real execution accounting, and integration must be qualified
separately.
