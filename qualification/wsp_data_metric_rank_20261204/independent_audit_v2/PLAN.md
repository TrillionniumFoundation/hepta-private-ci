# Independent audit of the sealed rank compiler qualification

Audit plan fixed on 4 December 2026 before opening its result arrays.
This audits the existing 720 candidates and 108 references. It does not
select a model, refit an encoder, modify a candidate, create a replacement
model, add a hyperparameter or claim a new blind test.

Read only the pinned original plan, fit report, candidate seal, test report,
source files and their NPZ/NPY dependencies on ROG. Import neither the
producer compiler nor its shared helper. Recompute from actual serialized
W/b and left/right factors, binding all 36 archived original heads and all
36 previous validation-selected ridge heads, including their actual lambda.

For both fixed objectives independently form centered sufficient statistics
A=Xc^T Xc/n+lambda I and B=Xc^T Rc/n. Solve A D0=B directly and diagonalize
the 12x12 right-output Gram B^T D0. Reconstruct the right-subspace optimum
for its objective value, not for a unique coefficient matrix when singular
values tie. Check all 72 full normal equations, 720 declared objectives,
coefficient-change penalties, unpenalized bias centering, materialized rank
tails, completed-square identities and data-metric spectral tails. For the
ordinary weight-SVD comparator check its rank and Frobenius optimal tail.
Check 360 objective noninferiority pairs. Spectral reconstructions here are
independent arithmetic verification, not newly retained candidate models.

Independently re-evaluate all 828 training, 828 validation and 828 test
metric rows. Use a separately written confusion-matrix implementation and
SciPy logsumexp for NLL/probabilities/Brier. Recalculate scores by einsum and
compare against the reloaded saved test-score arrays and predictions. Verify
all 360 paired-classification counts and 276 three-seed summary rows. Check
all 36 train/validation/test ID disjointness relations and every file/payload
SHA, shape and dtype. Reject missing/duplicate representations or candidates.

Numerical gates are fixed at normalized error <=1e-8 for algebraic checks
and <=1e-10 for metrics/score agreement, with zero class/count disagreement.
The gates are ordinary floating numerical checks, not outward interval
certificates or proof of full nonlinear model optimality. Differences in
the low-rank coefficients under tied singular values are diagnostic only;
objective/spectrum and rank are the mathematical checks.

Budget: one ROG CPU/BLAS thread, 100% quota, nice19, 2GiB memory,
45 seconds internal wall and 60 seconds supervisor wall. No GPU/cloud
allocation, no private pocket data and no new encoder work. The audit writes
only its own plan/source/result directory. It preserves failed checks and
does not expand tolerances or rerun the producer after looking at outcomes.

## Metadata-only correction, version 2

The first audit (job 1a2406d0e51-e37d-8c46) stopped before reading any
NPY/NPZ at a dictionary-equality assertion: the declared input pin contains
path/SHA while the producer seal also contains bytes. This version checks
all declared pin fields and separately re-reads the complete sealed pin,
including its bytes, before proceeding. The first source, plan and failure
remain preserved. Algorithms, all scientific gates and the candidate set
are unchanged. This is a new audit identity, not a replay of the producer.
