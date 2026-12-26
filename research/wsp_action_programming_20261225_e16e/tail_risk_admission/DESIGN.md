# Simultaneous population tail-risk gate: design

This document specifies a possible future gate. Every existing fresh2 outcome is already exposed. Those data may select thresholds and inform planning, but they do not gain a new post-selection confidence claim. No future experiment is authorized or launched by this design.

## Target and conditional observations

For a fixed cohort and law, let a fresh world be W and let L_pi be the loss under frozen policy pi, including its conditional trajectory randomness. The global loss support is [-1,3]. Define

\[
f_\pi(W,\eta)=\eta+20\,\mathbb E[(L_\pi-\eta)_+\mid W],\qquad
F_\pi(\eta)=\mathbb E_W f_\pi(W,\eta),\qquad
C_\pi=\min_{\eta\in[-1,3]}F_\pi(\eta).
\]

The full conditional PMF supplies one bounded observation per world, not many independent observations per PMF atom. C_pi is the CVaR95 of the population mixture over worlds and trajectories. It is generally different from the mean of the individual worlds' CVaRs.

For each candidate/law/cohort, choose eta_c from the exposed pilot and freeze it before any future observations. Conditioned on that pilot, eta_c and the policies are fixed. There is no need for a candidate-eta union bound when only this one frozen threshold is used for that candidate/law/cohort.

## Parent-grid direction and penalty

For any eta2 >= eta1 and any loss, the hinge increment lies in [-(eta2-eta1),0]. Thus

\[
-19(\eta_2-\eta_1)\le F_\pi(\eta_2)-F_\pi(\eta_1)\le\eta_2-\eta_1.
\]

Let eta_star minimize the parent's F and round it upward to the next grid point. Because the grid contains both endpoints and has spacing h,

\[
C_p\le\min_{\eta\in G_h}F_p(\eta)\le C_p+h.
\]

Also C_c <= F_c(eta_c). The signs therefore give the desired lower bound

\[
C_p-C_c\ \ge\ \min_{\eta\in G_h}\mathbb E_W\!\left[f_p(W,\eta)-f_c(W,\eta_c)\right]-h.
\]

The candidate's fixed threshold supplies an upper bound on candidate risk; the parent needs a lower bound. Replacing the parent's grid minimum by one fixed parent threshold reverses the useful inequality and is invalid.

For example, take deterministic parent loss0 and candidate loss1/2. True parent-minus-candidate risk is -1/2. Choosing parent eta1 and candidate eta1/2 yields a fixed-threshold difference +1/2, falsely suggesting improvement. Larger samples cannot repair this mathematical error.

### Sharpness distinction

The coefficient1 is sharp for the upward-rounded point alone: deterministic loss just above a grid point makes the upward rounding error approach h. For the *minimum over the full grid*, the two slope bounds give the stronger universal error 19h/20. If d is the minimizer's distance from the left grid point, the two adjacent excesses are bounded by19d and h-d; their minimum is at most19h/20. Deterministic loss at left+h/20 attains equality. The main prospective calculation deliberately retains the predeclared h correction.

## One simultaneous confidence event

[Maurer and Pontil, Theorem11](https://arxiv.org/pdf/0907.3740) bounds the average expectation of independent [0,1] observations using their sample variance. Reflecting and rescaling yields, for independent observations X_i in a fixed interval of width B,

\[
\frac1n\sum_i\mathbb E X_i\ge
\bar X-\sqrt{\frac{2s^2\ell}{n}}-\frac{7B\ell}{3(n-1)},\qquad
s^2=\frac1{n-1}\sum_i(X_i-\bar X)^2,
\]

with failure at most delta when ell >= log(2/delta). The observations need not have identical distributions. Different coordinates and overlapping cohorts may be dependent; the union bound does not require independence between them.

Primary-source locator: [HTML version, Theorem11](https://arxiv.org/html/0907.3740v1), lines219–235; statement at222–224 and the nonidentical-distribution remark at231. The exact short excerpt is “a vector of independent random variables”. Thus the fixed balanced pooled design is not being relabeled iid. Its sample variance also includes between-stratum mean heterogeneity, which can make the bound conservative.

For a risk coordinate X_eta=f_parent(W,eta)-f_candidate(W,eta_c), the valid deterministic interval is

\[
\eta-\eta_c-20(3-\eta_c)\le X_\eta\le\eta-\eta_c+20(3-\eta),
\]

so its width is B_eta=20(6-eta-eta_c), at most160. Pairing policies on the same world may reduce sample variance; it does not justify replacing this support width by the pilot's observed range. Mean improvement has width8, and calls reduction has width12.

Both grids, h=1/256 and h=1/1024, are fixed in advance. Their union has4,097 distinct points because the coarse grid is nested in the fine one. The joint family has

\[
M=3\cdot2\cdot2\cdot2\,(4097+2)=98,376
\]

coordinates: all cohorts, candidates, laws, parents, risk grid points and mean/calls. Use alpha=1/20, delta=alpha/M and ell=76/5. An exact positive exponential-series check verifies exp(ell)>2M/alpha. Counting shared coordinates once is valid because the same frozen candidate threshold is used on both grids. A coarse-only protocol would have24,648 coordinates, but this design budgets both grids.

Write ell_eta for each coordinate's empirical-Bernstein lower bound. On the joint event, the valid risk bound is

\[
L_{risk,h}=\min_{\eta\in G_h}\ell_\eta-h.
\]

Both grid bounds are valid on the same event, so their maximum is also valid. Mean and calls bounds already belong to that event. Consequently

\[
\Delta J=\Delta mean+\tfrac14\Delta CVaR+\tfrac1{100}\Delta calls
\ge L_{mean}+\tfrac14L_{risk}+\tfrac1{100}L_{calls}.
\]

No extra confidence allocation is required for this positive linear combination. A joint admission requires the three non-regression bounds to be nonnegative and the J lower bound to be strictly positive.

## Sampling and prospective interpretation

A fixed even total N gives N/2 independent IID-domain draws and N/2 independent OOD-domain draws. Within each stratum the target is its fixed population. The pooled target is the equal mixture; Theorem11 covers the independent but nonidentically distributed pooled observations. Cohort bounds use their own sample sizes, not N for every cohort.

Any historical exclusion set must be frozen before new sampling. Repeated draws may reject membership in that fixed set while preserving the conditional distribution. Adaptive within-batch deduplication, outcome-dependent stopping, or adding samples until a gate passes does not satisfy this fixed-N design without a separate valid argument.

The pilot computation fixes candidate thresholds, estimates the paired coordinate moments, then asks which even total N would satisfy the inequalities *if those assumed effects and variances persisted*. It also considers half and quarter risk/mean/calls effects, preserving candidate-threshold slack and the grid penalty. Future estimates are random, so this is neither achieved confidence nor a power guarantee.

If a grid's penalty meets or exceeds its pilot minimum coordinate margin, that grid cannot qualify under the stated pilot model at any finite N. The result must say so. Only the two predeclared grids are evaluated; no outcome-driven refinement is allowed. The original96-comparison primary family is unchanged.
