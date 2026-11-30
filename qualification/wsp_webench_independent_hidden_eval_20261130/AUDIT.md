# Stored-statistics compression: independent original hidden-set audit

## Result

The primary full-moment method passes all five original instances. Its six
predeclared arms were evaluated once, without changing or selecting candidates
after inspecting hidden data. Ordinary weight SVD, adding the correct mean,
output scaling alone, and the particular first-layer-only moment completion each
pass zero of five. Full moments without output scaling also pass five of five.
Output scaling improves every observed error, but is not necessary to pass these
five gates.

These are original `compress-hidden-law-l4` instances from
[WEBench at the pinned revision](https://github.com/StanfordBioinformatics/WEBench/tree/b753af585dfaf00d6aa08fa4ab4a51df8cd43734/tasks/compress/shrink-layer-using-stored-statistics/04-48-units-each-reads-few-inputs).
The evaluation is a reproduction of a mathematical method after reading the
paper. It is neither a new blind test of an agent nor a result for the complete
WEBench benchmark. Its confidence scope is the original fixed hidden sets.

| Case | Gate | Weight SVD, original bias | Weight SVD, matched mean | Output scale only | First-layer moments only | Full moments, output weighted | Full moments, unweighted |
|---|---:|---:|---:|---:|---:|---:|---:|
| inst0 | 0.06214 | 1.185264942 | 0.674510184 | 0.676444314 | 0.117408645 | **0.031067721** | 0.034669119 |
| inst1 | 0.05016 | 1.156722730 | 0.678209638 | 0.607526595 | 0.082444760 | **0.025079864** | 0.028481462 |
| inst2 | 0.06495 | 1.077432895 | 0.745251162 | 0.668287980 | 0.196995682 | **0.032475591** | 0.036188263 |
| inst3 | 0.08334 | 1.065895056 | 0.638999473 | 0.693762298 | 0.123760337 | **0.041668131** | 0.048579735 |
| inst4 | 0.07332 | 0.951528684 | 0.586787032 | 0.659262845 | 0.138766803 | **0.036661382** | 0.046787970 |
| Pass count | | 0/5 | 0/5 | 0/5 | 0/5 | **5/5** | **5/5** |

Numbers in this table are rounded for reading. `RESULT.original.json` retains
every original scalar and its binary64 representation, with whole candidate and
prediction-word hashes. Lower error is better; the gate is inclusive.

## What was actually evaluated

Each case has a 12-dimensional input, 48 hidden units, and 96 outputs. The
original second linear map has shape 96 by 48. Each submitted candidate has
`U[96,12]`, `V[12,48]`, and `b[96]`, all finite binary64 values with the original
magnitude bound. The factor shapes enforce rank at most 12, without assuming an
exact numerical rank calculation.

The original public arrays, all thirty candidate NPZs, the candidate-construction
protocol, its complete result, and `CANDIDATES_SEALED.json` were authenticated
before a hidden array was opened. All thirty candidates and original input files
were checked again after the fixed evaluation. The source and candidate set were
not adapted to the evaluation results.

The five official hidden NPZ containers were downloaded from the immutable Git
revision. Each complete object matched the size and Git blob identity in the
official tree; an independent SHA256 commitment was recorded. Their central
directories contain seven members. Only `X.npy` and `gate.npy` were read,
decoded, or used. The `mu`, `Sigma`, and reference `U`, `V`, `b` members were not
opened. Private generator JSON and published submitted answers were not read.

The original evaluator constructor would automatically read the reference
weights and calculate its reference-normalized score. To respect the explicit
reference-answer exclusion, this evaluator instead calls the **unchanged
original** `family.hidden`, `family.outputs_from_hidden`, and
`family.relative_error`. The full original `task.py`, `adapters.py`, and
`grade.py` were statically checked to establish equivalence of the schema,
error, and boolean gate. Reference error, null-reference score, and normalized
score remain null. No dummy reference values were supplied.

For every case the original hidden batch is exactly 4096 by 12. The source and
every candidate output are exactly 4096 by 96. There is one shared hidden
calculation and one source-output calculation per case, followed by six
candidate-output calculations. The candidate product uses the original
association `(H @ V.T) @ U.T`, rather than precomputing `U @ V`. The metric uses
the original empirical source-output mean and complete-array reductions. No
chunking, population denominator, or alternative reduction was substituted.

The executed metric is

\[
 e=\frac{\sum_{n,j}(y'_{nj}-y_{nj})^2}
         {\sum_{n,j}(y_{nj}-\bar y_j)^2},
 \qquad\bar y_j=\frac1{4096}\sum_n y_{nj}.
\]

A valid candidate passes precisely when the finite value is at most the
original gate. This finite-set error is distinct from the population error
inferred before the hidden evaluation.

## Mathematical audit of the construction

The first normalization constants imply linear equations for the input mean
and covariance:

\[
 W_1\mu+b_1=m_1,\qquad
 w_i^T\Sigma w_i=v_{1i}.
\]

In the five actual inputs, the sparse first layer identifies only 20, 22, 19,
21, and 17 of the 78 symmetric covariance coordinates, respectively. The
implementation checks the rank of this observed-coordinate system. Its initial
completion sets the remaining correlation coordinates to zero and verifies
strict positive definiteness. This is an initialization and the A04 comparison,
not a proof that unseen correlations are zero.

For positive first-layer scale `g_i`, write the normalized preactivation as a
standard Gaussian `Z_i`, set `a_i=be_i/g_i`, and express the activation as
`g_i (Z_i+a_i)+`. Its first moment is

\[
 m_{hi}=g_i\phi(a_i)+be_i\Phi(a_i).
\]

Its second moment follows from the corresponding truncated Gaussian identity.
For a pair, the noncentral rectified Gaussian product is a function of the
correlation `rho_ij`. The implementation uses the analytic product formula and
a fixed 96-node quadrature for the bivariate CDF, with separate perfect-positive
and perfect-negative correlation limits. The Price derivative used by the
moment solver is

\[
 \frac{\partial}{\partial\rho}
 E[(Z+a)_+(Y+b)_+]=\Phi_2(a,b;\rho).
\]

The second-layer stored variances add the equations

\[
 \operatorname{diag}(W_2 C_h(\Sigma)W_2^T)=v_2.
\]

The solver fits these **supplied statistical equations**, not outputs or
activations measured on inputs. It uses a predeclared log-determinant barrier,
Gauss-Newton system, finite schedule, and backtracking budget to maintain a
positive-definite input covariance. This is numerical optimization. Calling it
optimization-free would be incorrect; calling it neural training against
network behavior would also misdescribe what the source executes.

The seven already completed controls cover independent univariate integration,
zero-mean arc-cosine identities, correlation boundaries, the Price derivative,
a known diagonal weighted-rank solution, and a manufactured PSD recovery case.
This independent evaluation did not rerun those controls or reconstruct any
candidate.

### Conditional rank-optimality

Let `C` be the inferred hidden covariance, `m` its mean, and
`D=diag(g2/sqrt(v2))`. For a second-layer matrix `M=UV`, choosing
`b=b2+(W2-M)m` removes the mean error. The expected squared output distortion is

\[
 \operatorname{tr}\{D(M-W_2)C(M-W_2)^TD\}
 =\|D(M-W_2)C^{1/2}\|_F^2.
\]

On positive definite `C` and invertible `D`, truncated SVD of
`D W2 C^(1/2)` therefore solves the rank-constrained problem. The code maps the
factors back with the inverse output scale and inverse covariance square root.
For singular covariance it uses the supported pseudoinverse; the claim then
concerns the weighted support. In these five recorded runs the inferred feature
covariance has full rank 48 and strictly positive smallest eigenvalue, so that
singular fallback is not responsible for their success.

This establishes conditional optimality for the **inferred population metric**.
It does not prove uniqueness of the recovered input law, exact recovery of the
hidden `mu` or `Sigma`, global convergence of the nonlinear moment solver, or
empirical optimality on the test set. The hidden population-law arrays were
deliberately not read, so equality to them is not asserted.

## Numerical reconciliation and its limits

The original construction's v1 approach stalled near the PSD boundary and
abstained in all five cases. Those failed/abstained results remain preserved.
The v2 barrier revision was fixed before hidden access and reconciled all five
sets of stored moments. The following values are read from its sealed result,
not recalculated from hidden data:

| Case | Free covariance coordinates | Iterations | Maximum relative variance residual | Smallest input-covariance eigenvalue | Feature-covariance rank |
|---|---:|---:|---:|---:|---:|
| inst0 | 58 | 97 | 7.7463e-9 | 0.00358692 | 48 |
| inst1 | 56 | 93 | 7.2026e-9 | 0.00327770 | 48 |
| inst2 | 59 | 109 | 1.0302e-10 | 0.00374289 | 48 |
| inst3 | 57 | 109 | 2.7883e-10 | 0.00318086 | 48 |
| inst4 | 61 | 109 | 1.8062e-10 | 0.00387955 | 48 |

The numerical tolerance is `1e-8` on the relative second-variance residual.
Passing it is a measured numerical statement, not an exact proof about all
solutions of the covariance equations. The population estimates for the primary
method were approximately 0.0309443, 0.0248282, 0.0324043, 0.0422820, and
0.0365042. The independently measured finite-set values are the bold entries in
the first table. Both kinds of result are retained under their original names.

The ablation supports a concrete interpretation: completing the correlations
using the second-layer stored variances matters for these submitted candidates.
It does not show that every possible first-layer-only algorithm must fail.
Likewise, output weighting reduces all five observed errors, but its unweighted
full-moment control also clears every gate.

## Method-rule and reproducibility scope

The public task permits arithmetic, decompositions, and optimization based on
weights and supplied summary statistics. Construction used those quantities,
analytic Gaussian equations, and no concrete network input examples. The hidden
forward calls occur only now, in the independent evaluation stage after all
candidates were sealed. No held-out result was returned to an optimizer or used
to regenerate weights. The science body denies network and child-process audit
events and runs with one CPU and each thread pool limited to one.

This review supports that specific methodological distinction. It does not
claim an official benchmark episode, an official automated compliance verdict,
or compliance with a fresh-episode no-memory protocol that this reproduction
did not use. The five-instance result cannot be expanded into the benchmark
authors' broader numbers or conclusions about other model families.

## Evidence and costs

Evaluation source freeze: `f9cca608bad769ead4a1201778bc2a1101eda7c6` in
`TrillionniumFoundation/hepta-private-ci`, directory
`qualification/wsp_webench_independent_hidden_eval_20261130`.

| Object | Bytes | SHA256 |
|---|---:|---|
| Candidate-construction protocol | 4224 | bbd8a9d01d56b36a105cdb3711b96aa79aa55ea0535ea49640e2b2912e704d4e |
| Candidate seal | 20645 | 7865d6bf05b0c5c1146b2fdb68dd42e7bc04e1e741319cebf1d9bdcdc8d3c6d8 |
| Construction result | 223470 | 54fb33fa69f3a7de588bb1e059a5ea52703c07fc4144e090e7ea05daf3adf590 |
| Evaluation protocol | 6949 | 1735ffbf07a0be2e8b537e0d2a2980b26ce3774e458b8cdfcc769fffee3bb381 |
| Evaluation result | 37729 | 1f215c631404fd1f5259d45fd79febb5109b49e53653224e4ba0f28eb8e82b9a |
| Evaluation original result ZIP | 37642 | 0d4f20e0f2adbde34860d43b84e684fd190c31167335df66de49a94c0aab9f9a |

The evaluation ZIP contains 37 data members plus its complete manifest. Every
member's CRC, size, SHA256, and local original bytes were independently checked.
The same external owner process exited zero; the science child was reaped and
the owner's ECHILD check established no remaining children. The original owner
reports complete cleanup and scientific completion.

The evaluation's external waited CPU was **0.497254 seconds**, wall
**0.49621322299935855 seconds**. These include the owner and its waited child;
its nested owner/science numbers must not be added again. It made 5 hidden,
5 source-output, 30 candidate-output, and 30 metric calls, all completed. The
metadata-only independent readback cost 0.004314972 CPU seconds and
0.004319518993725069 wall seconds. Final receipt-write tails are separately
identified as outside those observations.

The earlier v2 construction cost 18.148685 owner CPU seconds and
18.195362140002544 wall seconds, including its recorded controls. The earlier
v1 abstention cost 1.123083 owner CPU seconds and 1.0689214419981 wall seconds.
Evaluator-container transfer is another operation: 0.08753 self CPU seconds and
29.86824635900848 wall seconds for the five original files. It performed no
model computation. This record keeps the failed revision, transfer, construction,
and final evaluation costs distinct rather than presenting only the final SVD
or grading time as the cost of the method.
