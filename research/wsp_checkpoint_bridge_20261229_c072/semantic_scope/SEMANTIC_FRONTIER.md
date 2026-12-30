# Runtime weight-edit semantics beyond per-row mass conservation

This note concerns mathematical scope and synthetic controls, not a discovered
defect in an actual checkpoint. The Runtime source submitted at
`e8ca503341bbd4224ba6e02b748084c570d1fad9` remains unchanged.

## 1. Three-event conservation does not identify reset value

Let the three first-exit outputs at horizon H be

\[
p_u=\Pr(\tau\le H,J=u),\quad
p_l=\Pr(\tau\le H,J=l),\quad
S=\Pr(\tau>H).
\]

They partition probability, but omit the conditional hit time and the state
after reset. A reset continuation generally needs an expectation of the form

\[
\mathbb E\left[
  1_{\{\tau\le H\}}\,V_{\mathrm{reset}}(s',H-\tau,J)
\right],
\]

possibly with discounting and path-dependent costs. The three marginal
probabilities alone do not determine this expectation.

A concrete counterexample sets H=1, upper-hit probability 1/2, no lower hits,
and survivor probability 1/2. If a hit yields one unit of reward per unit of
remaining horizon, conditional hit time 1/4 gives expected value 3/8, while hit
time 3/4 gives 1/8. Both models expose the identical triple `(0.5, 0, 0.5)` and
pass the retained native HIA mass check with zero tolerance.

This is an identifiability statement **conditional on the downstream interface
seeing only those marginals**. A separate correctly conditioned Continuation Q
head could already carry the missing expectation. Before localizing weights,
trace whether hitting-time/remaining-horizon/reset-state information reaches
that head. If the information is absent from its interface, changing the
three marginal outputs cannot recover it in general. Candidate remedies are
a joint time/event law, sufficient conditional value statistics, or a direct
Continuation Q that has the required conditioning—not arbitrary extra retraining.

## 2. A per-horizon partition does not enforce temporal consistency

For the same initial condition and absorbing first exit, the upper-first and
lower-first cumulative probabilities are nondecreasing in horizon, while S is
nonincreasing. The native kernel accepts both `(0.5, 0.25, 0.25)` and
`(0.25, 0.125, 0.625)`. Used in that order at increasing horizons, these rows
violate all three monotonicity requirements even though each is a valid
probability partition.

This does not imply that the per-row mass kernel is wrong. It establishes the
need for a separate temporal contract and a probe population bound to shared
initial states and ordered horizons. A collection of unrelated rows cannot
support that inference.

## 3. Exact affine conservation has a simple parameter condition

Suppose a three-output affine head is p(h)=Wh+b, and let e=(1,1,1)^T. For all
h in the full input vector space, mass conservation is equivalent to

\[
e^T W=0,\qquad e^T b=1.
\]

The forward implication follows by evaluating at zero and every coordinate
basis vector; the reverse follows by substitution. A parameter edit preserves
this identity exactly in real arithmetic when

\[
e^T\Delta W=0,\qquad e^T\Delta b=0.
\]

For a proposed update Z, its nearest Frobenius-norm update satisfying the first
condition is

\[
\Delta W=\left(I-\frac{ee^T}{3}\right)Z.
\]

The matrix is the orthogonal projection onto the subspace perpendicular to e;
the removed and retained components are orthogonal column by column. This is
a closed-form structural edit, not a claim of optimal NDU or probability
calibration. Floating execution still needs the declared arithmetic checks.

The statement changes when only a lower-dimensional reachable affine subspace
is relevant: constraints need hold on that subspace, and its offset must be
included. A finite set of rows establishes the full affine identity only when
the augmented feature matrix spans the required affine domain and the checks
are exact. Ordinary tolerant sample checks alone are not such a proof.

## 4. Conservation and protected samples do not ensure probability bounds

Take a constant parent head with b=(1/4,1/4,1/2), W=0 and edit

\[
\Delta W=\begin{pmatrix}1&0\\-1&0\\0&0\end{pmatrix}.
\]

Every column sum remains zero. Predictions are unchanged on protected features
(0,0) and (0,1), so a genuine protected nullspace test passes. At h=(1,0), the
candidate gives `(1.25,-0.75,0.5)`: mass is still one, but two probability bounds
fail. The HIA kernel rejects that row when it is actually evaluated. The missing
coverage is not repaired by declaring the protected projector exact.

For a known hidden-state box l<=h<=u, affine probability bounds can instead be
certified by

\[
b_i+\sum_j\min(W_{ij}l_j,W_{ij}u_j)\ge0,
\quad
b_i+\sum_j\max(W_{ij}l_j,W_{ij}u_j)\le1.
\]

These are exact extrema for an independent coordinate box. They may be
conservative for a smaller reachable set. If h is unrestricted over the whole
vector space, globally bounded affine probabilities require W=0: any nonzero
row is unbounded along an appropriate direction. Consequently the actual
probability link and reachable activation domain must be part of a weight-edit
contract. A softmax already enforces mass structurally, so applying this affine
constraint to its raw logits would be a semantic mistake.

## 5. A mass-preserving edit can reduce value

For event values `(1,-1,0)`, swapping `(0.5,0.25,0.25)` to
`(0.25,0.5,0.25)` changes expected value from +1/4 to -1/4. Both pass the native
mass check. Event identity, calibration and value conditioning therefore need
independent tests.

One useful conditional bound is available. If p and q are both normalized and
event values v lie in [v_min,v_max], then

\[
|(q-p)^T v|\le\tfrac12\|q-p\|_1\,(v_{\max}-v_{\min}).
\]

Subtract the midpoint of the value interval, use e^T(q-p)=0, then apply the
triangle inequality. This links a probability edit budget to one-step value
drift for a fixed value vector. It does not control errors in v, missing reset
conditioning, policy changes, or repeated nonlinear composition.

## Reproduction and implications

`runtime_wsp_delivery/semantic_scope_controls.py` executes these synthetic rows
against the retained actual HIA artifact, checks its SHA-256, and writes
`semantic_controls.json`. It records `checkpoint_quality_claimed=false` and
`weight_artifact_edit_executed=false`. Exact dyadic numbers keep these particular
examples independent of tolerance tuning.

Use these controls when planning the next full-system experiment: separate
event-law correctness, temporal/reset information, protected-domain coverage,
probability validity and NDU improvement. A successful local arithmetic check
cannot replace any of those contracts. No additional ROG build or model edit
was started for this analysis.
