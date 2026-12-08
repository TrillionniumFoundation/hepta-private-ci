# Statistical hidden-weight compilation: exact statements and limits

This note concerns the separate frozen exploratory program in
`STATISTICAL_WSP_PROTOCOL.md`. It changes neither that program nor the four-arm
paired experiment. Its claims below follow from the actual receiver computation
`drive = keys @ W`; they are algebraic deductions, not empirical results or
claims of a newly discovered transport algorithm.

The related algorithmic precedents are the authors' original
[CORAL paper, AAAI 2016](https://arxiv.org/abs/1511.05547), which aligns
second-order domain statistics without target labels, and the
[POT project's documented Gaussian linear transport](https://pythonot.github.io/gen_modules/ot.da.html),
which gives the same positive transport formula with an optional bias.
The current experiment uses uncentered moments and no bias to respect the
actual receiver's parameterization; it is not a reproduction of either
reference. Its empirical contribution, if any, is the auditable compilation
and retention-constrained application to the existing Hepta hidden weights.

## 1. What can be compiled without adding a bias

Let each key be a row vector k in R^d and W have shape d×m. The frozen receiver
applies a deterministic recurrent function F to all drives k_t W, including
its fixed initial state, feedback, lookup table, normalization and head.
For a fixed d×d linear program T, define W'=TW. Then for every key sequence,

    F((k_t W')_t) = F(((k_t T) W)_t).

The equality holds before any nonlinear operation, so it is exact for the
whole recurrent trajectory, even where the table or clipping is not
differentiable. It does not use a first-order Taylor expansion or assume that
the old and new states remain in the same grid cell.

For an affine program kT+b, a bias-free W' would instead need

    k(W'-TW) = bW     for every admissible k.

If admissible keys include all of R^d, evaluating at k=0 requires bW=0;
then W'=TW is sufficient. On a finite support K, an exceptional solution may
exist if the necessary constant vector lies in the column space of K. The
exploratory program records a constant-feature residual but does not use such
a finite-support exception to introduce an intercept.

This distinction is material: centering a distribution and then recoloring it
usually produces an affine map. It cannot simply be folded into this W.
The frozen method therefore uses *uncentered second moments*, not a hidden
mean-subtraction step followed by an undocumented bias change.

## 2. The chosen positive transport and what it does not identify

For the pooled key vectors define C_old=E[k_old^T k_old] and C_new analogously.
With the prespecified positive regularizer, A=C_new+eps I and B=C_old+eps I.
Both are symmetric positive definite for nondegenerate finite inputs. Set

    T = A^(-1/2) (A^(1/2) B A^(1/2))^(1/2) A^(-1/2).

T is symmetric positive definite. Direct multiplication gives T^T A T=B.
For uniqueness among symmetric positive definite T, set S=A^(1/2)TA^(1/2).
The equation becomes S²=A^(1/2)BA^(1/2); a positive definite matrix has a
unique positive definite square root, hence this T is unique in that class.

The equality concerns regularized moments. Even at alpha=1 the unregularized
residual is generally nonzero:

    T^T C_new T - C_old = eps (I - T^T T).

The retention step uses T_alpha=I+alpha(T-I), which introduces an additional
intentional discrepancy. Both raw-moment and regularized residuals are saved.
The program does not claim exact raw-moment matching after shrinkage.

Marginal moments also fail to determine semantic alignment. A general
covariance-matching map has an orthogonal degree of freedom. For centered
positive covariances Sigma_new and Sigma_old it can be written

    T = Sigma_new^(-1/2) Q Sigma_old^(1/2),   Q^T Q=I.

Covariance alone does not identify which rotation preserves digit meanings.
If one additionally demands mean matching mu_new T=mu_old without a bias,
a necessary and sufficient condition for some orthogonal Q is

    mu_new Sigma_new^(-1) mu_new^T
      = mu_old Sigma_old^(-1) mu_old^T.

Indeed, whitening both means reduces the equation to a rotation between two
vectors, possible exactly when their Euclidean lengths agree. Arbitrary
mean-and-covariance changes therefore cannot always be corrected by a purely
linear W edit. The frozen positive second-moment map is a specific inductive
choice, not a solution to every domain shift.

## 3. Exact finite-panel retention and the stronger condition that fails

Let f_i and g_i be the deterministic parent and candidate argmax predictions
on the same N old calibration records. For any unknown labels y_i,

    |1[g_i=y_i] - 1[f_i=y_i]| <= 1[g_i != f_i].

The triangle inequality after averaging yields

    |accuracy(g,y) - accuracy(f,y)| <= mean_i 1[g_i != f_i].

Thus the frozen <=1% prediction-disagreement gate is an exact <=1 percentage
point accuracy-change bound on *that same finite panel*, irrespective of
what its labels happen to be. Selecting alpha requires no ground-truth label.
The descending geometric grid chooses the largest feasible tested strength;
there is no assertion that disagreement is monotone between tested strengths.

This does not certify an unobserved population. T and alpha both depend on
the same observed feature panel, so a naive independent-sample concentration
bound for an already fixed classifier would be unjustified. A future
population-retention claim would need independent retention data or a valid
bound accounting for this adaptation. The present experiment makes neither.

An alternative demand, exact preservation of every old preactivation, would
require K_old DeltaW=0. If K_old has full column rank, its left inverse gives
DeltaW=0. Nonzero editing must therefore use a weaker preservation condition,
such as the finite-panel output bound used here. This fact does not prohibit
useful nonzero edits; it states which exact constraint would forbid them.

## 4. Why this program is distinct from derivative optimization

The candidate is computed from unlabeled input second moments, symmetric
eigendecompositions, multiplication into the existing W, and a single global
strength check against old predicted classes. No output objective is
differentiated, no finite difference is taken, and no class-label target is
used in a linear solve. Development labels are read once only after all three
parents' candidates have been sealed.

Those information restrictions fit the statistical and label-free
output-bound operation class described in the primary
[WeightCode protocol](https://arxiv.org/html/2611.25476v2). This is an inspired
experiment, not a replication of WeightCode. Conversely, the separate exact
JVP editor computes derivatives to optimize a label-derived objective and
must be described as no-reverse-pass derivative optimization.

The compilation identity is available to any architecture with the same
linear entry map. If the experiment succeeds, its success alone will not
show that the financial free-boundary recurrence has a unique weight-
programming advantage. A mechanism claim would require matched alternative
receivers and the same information/compute protocol.

## 5. Information and cost boundaries

Two domains can have identical P(k) and different, even permuted, P(y|k).
Any program using only P(k) and the same old parent receives identical inputs
in those two worlds and produces the same W'. It cannot in general know
which semantic labeling is intended. This is an information limitation of
the particular unlabeled program, not an impossibility claim about language
models programming weights from a semantic specification. Such a language
model can supply learned prior knowledge; that knowledge and the cost of
constructing and checking its program remain part of the explanation.

Here the old parent already contains trained digit readout information. The
method attempts to reuse it under a restricted feature-distribution shift.
Updating all 144 numerical entries is not equivalent to learning 144 free
parameters independently, and it is not from-scratch multimodal pretraining.

For N pooled keys of width d, accumulating moments costs O(Nd²), spectral
operations O(d³), and composing a d×m W costs O(d²m). The matrix storage is
O(d²+dm), besides the cached keys. Original input encoding, one parent output
evaluation and at most fourteen candidate recurrent output evaluations can
dominate at d=12. These are all included in the compile receipt; development
evaluation is recorded separately. Source restoration, prior parent training
and initial research/program-construction cost are excluded inputs and must
remain visible when interpreting any measured time.

At large hidden widths, the dense covariance/eigensolve cost does not
disappear merely because the final weight write is closed form. Low-rank,
block or structured approximations would constitute a different algorithm
with different alignment and preservation properties. They are not silently
assumed in the frozen experiment.
