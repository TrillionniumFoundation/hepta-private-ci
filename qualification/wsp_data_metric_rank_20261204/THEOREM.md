# Rank-constrained compilation in the data metric

FWSP v3 (2 December 2026), Table 3 and Appendix A, explicitly describes
truncating its unconstrained ridge update by ordinary SVD as a post-hoc
Frobenius approximation. It does not claim that this solves the original
weighted rank-constrained objective. The construction below is a standard
reduced-rank ridge result, not a newly invented learning algorithm. See
Mukherjee and Zhu (2011), *Reduced Rank Ridge Regression and Its Kernel
Extensions*, DOI 10.1002/sam.10138.

## Fixed-feature objective and proof

Use row-oriented features. Center the training features and target residuals
to obtain X and R, with n rows; the intercept is unpenalized. For lambda>0,
the declared objective for the parameter modification D is

    f(D) = ||X D - R||_F^2/(2 n) + lambda ||D||_F^2/2,
    rank(D) <= r.

Here R can be the centered one-hot target for a replacement head, or the
centered target-minus-parent prediction for an actual additive head edit.
Neither case changes the upstream encoder. Put

    A = X^T X/n + lambda I,       B = X^T R/n,
    D_0 = A^{-1} B.

A is positive definite. Completing the square gives

    f(D) = constant + ||A^{1/2} D - A^{-1/2} B||_F^2/2.

Multiplication by the invertible A^{1/2} preserves matrix rank. The
Eckart–Young theorem therefore gives a global solution

    D_r = A^{-1/2} [A^{-1/2} B]_r,

where [.]_r is a best rank-r SVD truncation. Its objective gap relative to
the unconstrained solution is exactly half the sum of the discarded squared
singular values of A^{-1/2} B. Singular-value ties may give several equally
optimal matrices; uniqueness is not claimed.

The numerical implementation uses A=L L^T and C=L^{-1} B. It computes

    D_r = L^{-T} [C]_r.

This is the same proof with the invertible isometry coordinate L^T D.
An independent route diagonalizes B^T A^{-1} B=C^T C and right-projects
D_0 onto its leading r-dimensional eigenspace. Numerical agreement, direct
training objectives, rank residuals and the discarded-spectrum identity
are checked; these floating checks are not an outward-rounded certificate.

For nonnegative sample weights or several fixed sources, replace A and B
by their corresponding weighted sufficient statistics plus lambda I. The
same proof applies. For an exact linear retention constraint K D=0, let Z
have orthonormal columns spanning ker(K). Substitute D=Z T and use
A_Z=Z^T A Z and B_Z=Z^T B. If the nullspace is empty, only D=0 is feasible.
This retention extension is a derivation only in this qualification; the
actual feature experiment below does not invent or evaluate a retention set.
K D=0 is only a coefficient constraint. Preserving complete retained logits
with a changing intercept also requires K D + 1 delta_b^T=0, or an equivalent
augmented-coordinate constraint. The coefficient nullspace alone does not
preserve an independently edited intercept.

## Exact counterexample to ordinary weight truncation

Take A=diag(100,1), B=diag(100,2), so D_0=diag(1,2), and let r=1.
Ordinary Frobenius SVD retains diag(0,2). Its excess original objective is
50. The data-metric solution retains diag(1,0), with excess objective 2.
Both have exactly rank one. Thus ordinary weight truncation loses 48 in
this declared quadratic objective despite being closer to D_0 in ordinary
weight distance. This can be a ridge objective: choose lambda=1/2 and
X^T X/n=diag(199/2,1/2), with a compatible residual cross moment B.

## Actual experiment fixed before new outcomes

Use all 36 native frozen representations in the existing 12-encoder,
three-seed MHEALTH qualification. Reuse its 1,845 training rows, 275
validation rows and 550 previously inspected test rows. No claim of a new
blind test is made. The prior validation-selected ridge lambda is fixed
separately for every representation; no lambda search is performed here.
For each representation compare both compiler methods at ranks 1,2,4,8,11
under two declared objectives:

1. `replacement`: centered one-hot targets and zero-centered coefficient
   penalty, reproducing the previous unconstrained ridge head.
2. `edit_original`: residuals of the originally archived head, with the
   penalty on the coefficient change. The original head is read from its
   pinned parameter arrays, not refitted or chosen from these outcomes.

Every intercept change is the training residual mean minus the feature
mean times D. The fitted parameters, full head, low-rank factors, input
hashes and all 720 candidates are sealed before this experiment opens test
features or labels. There is no rank or method selection. The later test
phase reloads the sealed actual arrays and reports every candidate along
with its original and unconstrained references.

Report training squared error, regularized objective, objective excess,
validation/test accuracy, macro F1, NLL and Brier score, plus wall time and
all numerical residuals. Better training objective need not imply better
classification, calibration, validation performance or test performance.
No significance claim across dependent seeds, representations or repeated
test observations is justified by a simple pooled count.

## Limits of the compiler result

The formula is globally optimal only for this fixed-feature quadratic
problem and declared rank budget. An end-to-end nonlinear loss, updated
encoder features, upstream LoRA followed by GELU, trading utility, NDU
costs, or a stochastic state law requires a different model of the edit.
In particular, the pocket4 four-row rank-two adapter is not this linear
readout objective. Its nonlinear rank budget must not inherit this proof.
There are no encoder calls, backward passes or iterative gradient updates
in the compiler. Direct linear algebra still consumes compute and labeled
training information. The validation/test affine applications are measured
and are not described as zero evaluation cost.

Sources:

- https://arxiv.org/html/2611.34612v3
- https://doi.org/10.1002/sam.10138
- https://hdl.handle.net/2027.42/88011
