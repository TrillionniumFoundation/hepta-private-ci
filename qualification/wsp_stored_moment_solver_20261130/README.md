# Stored-moment weight editing: original WEBench method reproduction

## Result and scope

The fixed primary construction, A05, passed the original hidden error threshold on all five instances of `compress-hidden-law-l4`. A01–A04 passed none; A06 also passed all five, with a larger hidden error than A05 on each instance. The construction consumed only the original public parameter and normalization-statistic arrays. It used no input examples, original-network forward calls, hidden inputs, reference answers, neural backward passes, or neural optimizer updates.

This is a mathematical method reproduction after studying the paper and task. It is not a new blind agent benchmark, a score for all WEBench tasks, an independent replication of the paper's full pass rate, or evidence of trading profit. The covariance solver performs nonlinear numerical optimization of stored-statistic equations. “No neural training” does not mean “no optimization.” The original normalization arrays are data-dependent population statistics already supplied with the model; they are not an assumption that arbitrary bare tensors identify the deployment distribution.

The independent evaluation is recorded separately at [hepta-private-ci d902d461](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d902d4619aae62433dd7c92f06349bc5cc050f4c/qualification/wsp_webench_independent_hidden_eval_20261130). This directory preserves both construction attempts, including the unsuccessful first method. All thirty v2 candidates were sealed before the hidden inputs were opened. There was no candidate revision or selection after that evaluation.

## Original task and authoritative sources

- Paper: [Generalization, Explainability and Limitation of Weight-Space Programming, arXiv:2611.37841](https://arxiv.org/abs/2611.37841).
- Author repository: [StanfordBioinformatics/WEBench, b753af58](https://github.com/StanfordBioinformatics/WEBench/tree/b753af585dfaf00d6aa08fa4ab4a51df8cd43734).
- Task family: `tasks/compress/shrink-layer-using-stored-statistics/04-48-units-each-reads-few-inputs`.

The source network has 12 Gaussian inputs, 48 normalized and rectified hidden units, and 96 normalized linear outputs. The supplied first and second normalization moments are population quantities. The edit replaces the second-layer matrix by rank-12 factors and an adjusted bias. Each official hidden set contains 4,096 inputs. Its Boolean success condition is the original normalized output error no larger than its fixed gate.

Only our own source, commitments, and aggregate observations are published here. The upstream repository had no license file at retrieval, so upstream code, parameter arrays, hidden inputs, and answers are not vendored into this public repository.

## Recovering distribution information from stored moments

Write the first preactivation as z = W1 x + b1, with x distributed as N(mu, Sigma). The supplied first-layer moments imply

    W1 mu + b1 = m1,
    diag(W1 Sigma W1^T) = v1.

For a symmetric 12 by 12 covariance there are 78 independent coordinates. In these five sparse-W1 instances, the variance equations identify 17–22 coordinates; 56–61 remain free. A least-squares solution must have full rank on the observed coordinates and satisfy the supplied equations numerically. The initial zero completion must be positive definite. These conditions are checked, not assumed from task naming.

Let Z_i be the standardized Gaussian first preactivation and write the rectified hidden variable as

    h_i = g1_i (Z_i + alpha_i)_+,  alpha_i = be1_i / g1_i.

The implementation requires the supplied g1_i to be positive. Its mean and second moment have analytic univariate Gaussian forms. Pairwise hidden covariances are determined by the standardized input correlations

    rho_ij = (W1 Sigma W1^T)_ij / sqrt(v1_i v1_j).

The noncentral bivariate rectified-Gaussian moment is evaluated from the bivariate normal CDF. We implement the Plackett integral after the substitution rho = sin(theta), using a fixed 96-point Gauss–Legendre rule. The rho = +1 and rho = -1 limits have separate analytic formulas. This is quadrature of a distribution identity; it does not synthesize input examples or query a network on quadrature points. The actual implementation is finite precision and is not advertised as a formally certified integration bound.

The second-layer statistics constrain the remaining covariance coordinates through

    diag(W2 Cov(h) W2^T) = v2.

The derivative of a rectified pair expectation with respect to its Gaussian correlation is the corresponding joint activation probability, multiplied by g1_i g1_j. Thus the stored-statistic residual has an analytic Jacobian. No derivative of a neural loss on an example is needed.

## Why v1 failed, and the fixed v2 change

The first attempt used an unconstrained Gauss–Newton direction followed by backtracking to keep Sigma positive definite. All five original instances reached `ABSTAIN_NO_FEASIBLE_DESCENT`. Each primary A05 and A06 candidate was withheld. The source, owner result, partial covariance trajectories, and twenty emitted nonprimary baselines are preserved. No hidden evaluation was used to diagnose or revise this method.

The retained tiny step sizes, minimum eigenvalues near the positive-definite boundary, and large remaining moment residual support the inference that shrinking the unconstrained direction was inadequate. V2 changes both the direction geometry and coordinate scaling: it scales free covariance coordinates by their diagonal standard deviations and uses the log-determinant barrier objective

    1/2 ||r(Sigma)||_2^2 - tau log det(Sigma).

Its curvature adds the exact barrier Hessian to the Gauss–Newton matrix. The fixed tau schedule is 1e-1, 1e-2, ..., 1e-8, 1e-10, 1e-12; each stage permits at most 12 iterations, with at most 26 backtracking attempts per direction. Every admitted iterate must retain a minimum covariance eigenvalue greater than 1e-10. A primary candidate is emitted only if the maximum relative supplied-moment residual is at most 1e-8.

All five v2 instances met this fixed criterion, in 97, 93, 109, 109, and 109 iterations. This establishes numerical consistency for the recovered covariance. It does not prove that the Gaussian input law is globally uniquely identified, nor that the nonlinear solver found a globally unique root. No such claim is needed for the independently observed hidden error.

## Deriving the direct rank-12 edit

Let C = Cov(h), m = E[h], and D = diag(g2 / sqrt(v2)). The original output is an affine function of W2 h + b2. For a replacement matrix M of rank at most 12, choose

    b_new = b2 + (W2 - M) m.

This cancels the mean output error. The remaining population squared error is

    E ||D ((M - W2) h + b_new - b2)||^2
      = ||D (M - W2) C^(1/2)||_F^2.

When C is positive definite and D invertible, the Eckart–Young low-rank solution is obtained from the leading 12 singular directions of D W2 C^(1/2), then transformed back by D^(-1) and C^(-1/2). For singular C, the statement concerns its supported subspace and a compatible extension. This is the mathematical population optimum for that supplied or inferred covariance and edit family.

The actual code symmetrizes C, rejects substantial negative eigenvalues, clips tiny negatives, and truncates inverse-root eigenvalues below a fixed threshold. Floating SVD, moment reconstruction error, and these numerical rules are part of the implementation. We therefore distinguish the ideal low-rank theorem from an exact optimality certificate for the emitted finite-precision tensors. The original hidden evaluation is the empirical quality check.

## Fixed ablations

| Arm | Feature distribution used | Output normalization | Bias |
| --- | --- | --- | --- |
| A01 | Identity metric | Ignored | Original |
| A02 | Identity metric | Ignored | Matched analytic mean |
| A03 | Identity metric | Included | Matched analytic mean |
| A04 | First-layer moments, zero-completed input covariance | Included | Matched analytic mean |
| A05, fixed primary | Reconciled first- and second-layer moments | Included | Matched analytic mean |
| A06 | Reconciled first- and second-layer moments | Ignored in SVD | Matched analytic mean |

A01–A04 all failed all five hidden gates. A05 and A06 both passed all five. A05 beat A06 on all five error values, but output normalization is therefore not necessary for crossing these particular gates. The full supplied moment system is the component distinguished by this ablation; the result does not isolate every internal barrier-solver choice causally.

| Instance | Original gate | A05 hidden error | A05 success |
| --- | ---: | ---: | --- |
| 0 | 0.06214 | 0.031067720646850257 | Yes |
| 1 | 0.05016 | 0.025079864271123953 | Yes |
| 2 | 0.06495 | 0.03247559117900314 | Yes |
| 3 | 0.08334 | 0.041668131180493825 | Yes |
| 4 | 0.07332 | 0.03666138215474042 | Yes |

These are the original error and Boolean pass condition. The independent evaluator used the unmodified original hidden/output/error functions but deliberately did not instantiate the reference-answer-loading constructor. It decoded only X and gate from the opaque original hidden containers. Reference-normalized scores remain null; reference U, V, b and the original hidden mu and Sigma were not decoded.

## Computation and failed-work accounting

V1's complete owner reported 1.123083 CPU seconds and 1.068921442 wall seconds. V2's complete owner reported 18.148685 CPU seconds and 18.19536214 wall seconds, including construction of all thirty candidates and the seven in-entry numerical controls. These legacy wall receipts start at owner main entry; their final receipt-write and interpreter-exit tail is not silently included. The independent hidden evaluator's external wait measured 0.497254 CPU seconds and 0.496213223 wall seconds through process exit. Nested science and owner costs must not be added as independent totals.

A preliminary v2 control-call output was lost; its outcome and complete cost are unknown. The later explicitly recorded repeat passed seven controls, and these same seven controls also ran inside the actual v2 entry. The lost call is not assigned zero cost or retrospectively labeled successful. This directory's scientific claims rest on the retained actual owner and independent hidden records.

The comparison contains six direct algebraic constructions, not an equal-budget neural-training arm for WEBench. The successful revision changes both covariance-coordinate scaling and the barrier solver, so the current observations do not isolate their separate effects. Traditional training comparisons belong to the separately recorded Hepta studies. A 5/5 pass result on this family alone cannot establish that direct editing universally dominates training in quality or total cost.

## What transfers to Hepta Neuron

The reusable principle is to derive the effect of an edit in the task's mathematical metric, including normalization, covariance, reachable states, and downstream costs. Weight distance alone is often the wrong metric. Here the right metric is D and C; for Hepta NDU the relevant quantity is the value difference weighted by occupancy under the edited policy, with continuation and reset costs included.

This reproduction does not transfer a Gaussian feature-law assumption into Hepta's state distribution. It motivates preserving analytic structure in an edit proposal, explicitly distinguishing statistical identification from a formal guarantee, and accepting a candidate only after its actual end-to-end objective is checked. The Hepta native subsystem can retain these proof obligations as typed, conditional certificates rather than treating a planner's explanation as validation.
