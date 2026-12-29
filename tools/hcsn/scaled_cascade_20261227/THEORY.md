# Layer scaling for a finite, old-state moving cascade

## 1. Inherited cell statement and exact network clock

This module uses the unchanged
[moving contraction derivation](../moving_contraction_20261227/THEORY.md)
and the unchanged `MovingNetwork`. It applies to its stable encoder cell
profile, subject to the inherited continuous and RK4 conditions. It does not
make the original oscillatory profile contractive.

Let a cell-state displacement have norm

\[
\nu(\Delta x,\Delta v,\Delta b)
=\sqrt{(\Delta x,\Delta v)M(\Delta x,\Delta v)^T}
+s|\Delta b|,
\]

where the existing proof supplies \(M\succ0\), \(s>0\), a macrostep factor
\(0\le q<1\), control gains, and a margin/Risk message gain. For layer
\(\ell\), let \(e_\ell[n]\) be the maximum cell displacement norm in that
layer between two runs with the same external input sequence.

The frozen clock reads **all lower-layer states before the macrostep**.
Its finite adjacent-layer feedforward cascade therefore obeys

\[
e_0[n+1]\le q e_0[n],\qquad
e_\ell[n+1]\le q e_\ell[n]+C_\ell e_{\ell-1}[n],\quad \ell\ge1. \tag{1}
\]

The existing `cascade_bound` computes each finite \(C_\ell\ge0\) from the
actual drive and boundary-logit matrices. It uses exact rational row sums
of their binary64 values, the global sigmoid slope bound, and the inherited
cell/message bounds. Biases do not enter an increment between the two runs.
The former sufficient condition \(q+\max C_\ell<1\) concerned the unscaled
maximum norm. Failure of that condition is not proof of instability.

## 2. Finite-cascade contraction without a small coupling budget

Choose \(0<\eta<1-q\), \(w_0=1\), and recursively set

\[
w_\ell=w_{\ell-1}
\begin{cases}
\min(1,\eta/C_\ell),&C_\ell>0,\\
1,&C_\ell=0.
\end{cases} \tag{2}
\]

All weights are strictly positive for a finite number of finite couplings.
With

\[
N_w(\Delta W)=\max_\ell w_\ell e_\ell,\qquad
Q=q+\max_{\ell\ge1}\left(C_\ell w_\ell/w_{\ell-1}\right), \tag{3}
\]

equation (1) gives \(N_w(\Delta W[n+1])\le QN_w(\Delta W[n])\), and
\(Q\le q+\eta<1\). For one layer the maximum coupling term is zero.
Multiplying (1) by \(w_\ell\) and applying the maximum proves the result;
no eigenvector diagonalization or empirical trajectory assumption is needed.
The implementation chooses \(\eta=(1-q)/2\) unless supplied explicitly.
It checks every supplied or constructed weight ratio with `Fraction`,
without a floating acceptance tolerance.

Thus any fixed finite coupling magnitudes admit such a real-arithmetic norm
for this finite feedforward topology, provided the cell premise holds.
This removes the former small row-sum requirement, not the cell's dynamics
or step-size requirements. The weights describe an analysis norm; they do
not rescale the actual network parameters or its forward states.

## 3. The conversion cost is part of the statement

Let \(N_0=\max_\ell e_\ell\),
\(w_{\min}=\min_\ell w_\ell\), \(w_{\max}=\max_\ell w_\ell\), and
\(\kappa_w=w_{\max}/w_{\min}\). Then

\[
w_{\min}N_0\le N_w\le w_{\max}N_0,\qquad
N_0(\Delta W[n])\le\kappa_w Q^nN_0(\Delta W[0]). \tag{4}
\]

For (2), \(\kappa_w=\prod_{\ell\ge1}\max(1,C_\ell/\eta)\).
It can grow extremely rapidly with depth or coupling. There is no uniform
bound on this condition number over network sizes and weights. Equation
(4) permits substantial transient amplification in the original norm;
the new qualification retains an actual nonlinear-cascade example of it.
Choosing a smaller \(\eta\) improves the displayed rate while worsening
this conversion cost. These two quantities must be reported together.

The comparison matrix in (1) is lower triangular with diagonal \(q\).
Its powers can contain factors such as \(\binom{n}{j}q^{n-j}\) times
products of couplings. These are another view of finite-depth transients;
eventual decay does not mean a useful short-horizon bound in the original
coordinates. No training-speed or task-quality conclusion follows.

## 4. Derivatives and the correct dual norm

For a cell cotangent \(g=(g_{xv},g_b)\), the dual norm is

\[
\nu^*(g)=\max\left(\sqrt{g_{xv}^TM^{-1}g_{xv}},|g_b|/s\right).
\]

The dual of the weighted maximum over all cells is

\[
N_w^*(G)=\sum_\ell\frac1{w_\ell}
                   \sum_{c\in\ell}\nu^*(G_{\ell c}). \tag{5}
\]

The cell and message maps are continuously differentiable in their real
state coordinates, including the channel contacts. The global Lipschitz
bound therefore gives, for a fixed input sequence,

\[
N_w^*((D\mathcal F^n)^TG)\le Q^nN_w^*(G),\qquad
N_0^*((D\mathcal F^n)^TG)\le\kappa_w Q^nN_0^*(G). \tag{6}
\]

This is a bound on the initial-state VJP of a terminal-state objective.
It is not the same assertion for parameter gradients, input gradients, or
losses injected at every time; those involve additional gains and sums.
Nor does it prevent vanishing long-horizon state gradients. The qualification
checks the actual saved-step VJP and finite differences, and separately
compares a terminal-state VJP against the dual-norm bound.

## 5. Scope, binding, and numerical limits

The result needs a fixed finite feedforward network, the frozen old-state
clock, and fixed finite parameters during a rollout. A common time-varying
external input is allowed. A feedback loop is outside (1): for example,
the matrix \(\left(\begin{smallmatrix}q&C\\C&q\end{smallmatrix}\right)\)
has eigenvalue \(q+C>1\) when \(C>1-q\), and diagonal scaling cannot remove
that eigenvalue. Infinite-depth cascades need a separate norm-equivalence
argument. Changing weights over time requires uniform coupling bounds and
a single common set of norm weights; recomputing a different norm each step
does not prove contraction of the resulting switching system.

`validate_configuration` binds the norm to the actual network and parameter
signatures and loaded source identities. The wrapper rejects stale weights,
changed clocks, and subclasses with different topology or phase semantics.
These are ordinary consistency checks, not a security boundary against
forged Python objects. Revalidate after a parameter update.

Exact positive rational layer weights can underflow when converted to
binary64. The numerical profile rejects nonpositive/nonfinite converted
weights, reciprocals, or conversion condition numbers. The diagnostic norm
also rejects an entire nonzero row disappearing to zero or a result becoming
nonfinite. Extremely ill-conditioned real-arithmetic instances may therefore
be outside this implementation's numeric profile. The inherited outward
interval fields and exact rational inequalities establish the mathematical
map bounds under their stated assumptions; floating trajectories, derivatives,
and norm evaluations still incur rounding error. No full floating execution
proof is claimed.
