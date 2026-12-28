# Frozen-head preservation constraints for the next independent experiment

This note derives a concrete constraint for a future protocol. It does not
change the original Pythia-14M candidates, selection, thresholds, or failed
retention result, and no new quality experiment is reported here.

## Objects and scope

Assume a finite vocabulary with at least two classes; h, z, Delta and all
error budgets are finite real quantities, epsilon >= 0 and tau > 0. A
single-class vocabulary has no winner constraint. Nonfinite inputs or
intermediates are rejected rather than assigned an acceptance result.

Let a frozen feature row be h, parent logits be z, and the parent have a
unique top class c. For every competitor j define m_j = z_c - z_j > 0.
Write the planned head update as Delta, with columns delta_j. A nonwritable
column is represented by zero, so competitors outside the writable set
remain part of the constraint. This also applies when c itself is
nonwritable: delta_c is then zero. The competitor index always excludes c.

Write the actual logit perturbation as h Delta + eta. Here eta includes
h E from weight installation and, if actual forward arithmetic is covered,
its additional logit error. Suppose |eta_j| <= epsilon for every coordinate.
If z is a rounded parent forward, eta must account for the difference
between candidate and parent forward errors, not just the candidate error.
For example, with the same exact h, eta = h E + e_candidate - e_parent.
This bound must come from the actual numerical application or an admitted
error model; an unrounded floating-point estimate alone is not a rigorous
bound. If only h E is measured, the claim is limited to that model.

## Linear sufficient condition for preserving the winner

Choose a positive margin tau. Impose, for every competitor j,

```
h @ (delta_j - delta_c) <= m_j - 2*epsilon - tau.
```

After installation, the new c-versus-j margin equals

```
m_j - h @ (delta_j - delta_c) + eta_c - eta_j.
```

The constraint makes this at least tau, because the last two terms together
are at least -2*epsilon. Thus the parent winner remains unique on that row.
Applying this independently to all rows in a predetermined protection panel
preserves its winners. These are affine constraints on Delta, so adding them
to the fixed-feature regularized full-vocabulary CE objective retains its
convexity. A linear edit subspace vec(Delta)=Bv retains affine constraints
in v, using the same vectorization convention throughout.

For the optimization constraints to be affine, epsilon and tau must be
fixed row-wise budgets valid throughout the admitted update domain. A
candidate-dependent installation-error estimate can be used for a later
postcheck, but cannot silently become a constant budget for a different
update. The convexity statement concerns the ideal real fixed-feature
objective; applying an actual FP32 rounding map to the optimization variable
does not inherit this convexity proof.

This is a sufficient condition, with explicit feasibility limits. If a row
has a tie, its strict-positive parent-margin assumption fails and the tie
policy needs a separate contract. If epsilon or tau exceeds an available
margin, even the zero update may not satisfy this conservative condition.
The original experiment allowed a small nonzero count of changes; preserving
every protected winner is a stricter new design choice, not its old rule.

## A simpler but more conservative norm condition

For a unique-winner row, let m be its minimum competitor margin. Since
||delta_j-delta_c||_2 <= sqrt(2)*||Delta||_F, a sufficient radius is

```
sqrt(2) * ||h||_2 * ||Delta||_F <= m - 2*epsilon - tau.
```

For several rows with nonzero h, every right-hand side must first be
nonnegative; then take the minimum of their admissible radii. A negative
right-hand side makes this sufficient radius system infeasible and must
not be clipped to zero or silently ignored. Rows with h=0 require a direct
check of 0 <= m-2*epsilon-tau, without division by ||h||. This does not imply that the less conservative affine system is infeasible:
an editable winning column can sometimes increase a small margin. With
vec(Delta)=Bv, ||Delta||_F=||Bv||_2; replacing this by ||v||_2 additionally
requires orthonormal columns of B. This condition can
be much more restrictive than the individual halfspaces; its actual
edit-quality tradeoff must be measured. An arbitrarily tight radius cannot
be advertised as maintaining the same adaptation benefit.

## Distributional preservation is a separate condition

For a fixed hidden row and total real logit update v=h Delta+eta, the log-sum-exp
Hessian is diag(p)-p p.T and is bounded above by I/2. Its Taylor integral
therefore bounds both directions of softmax KL by ||v||_2^2/4. For a required
per-row KL level kappa, ||h Delta+eta||_2 <= 2*sqrt(kappa) is sufficient.
The absolute NLL change for any fixed target is at most sqrt(2)*||v||_2.
The KL claim follows by applying the log-sum-exp Taylor remainder once in
each direction; the NLL claim follows from ||softmax(z)-e_target||_2 <=
sqrt(2). These statements concern the entire vocabulary, including
nonwritable classes.

Top-1 retention, KL, NLL and task success measure different properties.
The proposed protocol should preserve their distinct thresholds rather than
replace one with another after seeing a result.

## Floating-point acceptance scope

An implementation needs a lower bound on each real parent margin and an
upper bound on each left-hand side, or must label the output a floating-point
diagnostic. A rounded subtraction or matrix product is not automatically a
certified margin. Check finite, nonnegative epsilon and kappa, finite positive
tau, stable norms/log-sum-exp, and the numerical inequality slack. Strict
positivity lost to underflow cannot be reported as a unique-winner guarantee.

## Required independent evaluation

The protection panel, permitted error model, any positive margins, parameter
space, baseline, selection rule, and full-cost accounting must be fixed
before a new evaluation. Reusing the old exposed final panel as a training
constraint would not supply a new held-out result. Generalization requires
separate held-out observations.

These statements are exact for fixed features and the stated head model.
Changing the backbone changes h and introduces additional logit terms;
those require their own measured or proved bounds. This note does not claim
full-network preservation, a new general editing theorem, a new solver, or
an improvement in training time.
