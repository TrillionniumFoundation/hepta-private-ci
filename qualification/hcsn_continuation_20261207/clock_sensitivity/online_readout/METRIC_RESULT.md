# Actual TRAIN regularization: the simple isotropic-ridge diagnosis is false

This diagnostic reads the original twelve TRAIN designs (baseline/selected ×
two original seeds × HCSN/tanh/ordinary linear), scales, saved heads and prior
metrics. It performs no refit, encoder step, new candidate, or heldout read.
Source `df420d5`; durable job `1a254d93f3f-e37d-1b599`, exit 0; 0.172450 s
launcher time and overlapping 0.093489 s internal time.

## The actual objective and coordinate change

The response objective is the sum of normalized squared error, a quadratic
penalty with **normal-equation coefficient** lambda=1e-4, and a cross-dt mesh
penalty with coefficient gamma=10. The augmented ridge rows have amplitude
sqrt(lambda)=0.01; lambda is not squared a second time. The design rows are
divided by sqrt(N), and mesh rows by sqrt(N_mesh) before their sqrt(gamma)
multiplier. There is no response intercept or additional centering.

With X the standardized design, D the cross-dt difference, and G the actual
positive definite metric, the coefficient matrix is

    Q = X^T X/N + lambda G + gamma D^T D/N_mesh.

The implemented G is inherited from the earlier 28-dimensional **centered
original-activity** TRAIN covariance plus 1e-4 I, restricted to its first 26
coordinates after constructing real-minus-matched response features. It is not
the identity, and it is not recomputed from the current uncentered response
second moment. This is a real choice of prior; its usefulness is not established
by the fact that it is positive definite.

For an invertible unit change X'=XA, prediction is unchanged when W'=A^-1 W.
The same function-space penalty requires G'=A^T G A, and D'=DA. Keeping G fixed
instead changes the prior. The diagnostic checks this exact congruence with
fixed diagonal A from 0.5 to 2.0. Every row passes prediction, penalty and
effective-degree-of-freedom equivalence. A pure transported whitening therefore
does not create a new statistical candidate.

For ridge alone, after whitening G=L L^T, let s be the singular values of
(X L^-T)/sqrt(N). The effective degrees of freedom per output are
sum(s²/(s²+lambda)). For the actual mesh-penalized estimator the diagnostic uses
the full augmented SVD and computes tr(X Q^-1 X^T/N), avoiding an explicit inverse
or an ill-conditioned normal-equation solve. Degrees of freedom describe the
fixed linear smoother, not task information or generalization quality.

## Observed selected-model values

| Model | Actual G + mesh effective df | Identity-G counterfactual df | Current-response-second-moment G counterfactual df | G-whitened augmented condition | Original executed solver condition |
|---|---:|---:|---:|---:|---:|
| HCSN 860201 | 19.7630 | 10.9088 | 23.2082 | 131.017 | 10,028.61 |
| HCSN 860203 | 20.8840 | 11.4785 | 23.4242 | 132.612 | 9,810.77 |
| Ordinary linear 860201 | 10.9505 | 6.9259 | 11.3334 | 119.344 | 13,686.45 |
| Ordinary linear 860203 | 10.4157 | 6.8454 | 11.4318 | 119.932 | 13,808.72 |
| Tanh 860201 | 22.6959 | 17.4078 | 25.6897 | 228.272 | 946.92 |
| Tanh 860203 | 23.7107 | 18.2116 | 25.8384 | 250.524 | 992.89 |

The last column is read directly from the original completed selected-fit
receipts, with no repeated SVD or fit. Their recorded stationarity errors range
from 1.18e-15 to 2.05e-14. The old solver used the unwhitened augmented matrix;
the preceding column describes the new diagnostic coordinate system and must
not be substituted for the original executed solver's condition.

All twelve full spectra, numerical-rank thresholds, feature-wise raw and
normalized scales/means/RMS, complete G matrices, ridge-only df, mesh-adjusted
df and transport errors are retained in `evidence_metric_v1/RESULTS.json`
(381,891 bytes; SHA-256
`b3713d3ff3a18dd4c56ce58fd985a006de8430af9f518d681409763aeee11ce9`).
The counterfactual columns involve only matrix arithmetic and do not fit or
evaluate new weights.

The implemented HCSN estimator has substantially **more** effective freedom than
ordinary linear, and its whitened augmented condition is comparable. These
observations contradict an explanation based on globally lower HCSN effective
capacity or an unrecognized numerically ill-conditioned isotropic-ridge solve.
They do not prove that every target-relevant low-amplitude HCSN direction is
well weighted: effective df is label-free and cannot locate where target
information lies. A target-aligned TRAIN decomposition or a new controlled
representation/prior experiment would be needed for that narrower hypothesis.

The earlier geometric work already tested transported versus changed-prior
whitening explicitly. Repeating a transported coordinate change as a new useful
model would duplicate the same objective. Any new response-derived metric must
be described as a changed prior, with new frozen evaluation data and retained
costs. The old clock UNKNOWN and all previous HCSN failure outcomes remain.
