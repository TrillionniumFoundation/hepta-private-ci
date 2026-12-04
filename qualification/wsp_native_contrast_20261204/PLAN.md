# Frozen native-head class-contrast materialization

Prospective plan: 4 December 2026. Historical task/test outcomes have
already been inspected. This is an exploratory equivalence qualification,
not a fresh blind quality comparison. No candidate is chosen using new
outcomes, and no new head is fitted.

## Fixed inputs and scope

Use every one of the 36 native representations (12 encoders, seeds 65003,
65017, 65029) and three already-sealed heads each: v1-selected ridge,
v1-selected shrinkage LDA, and v2-primary continued CE with the original
v1-selected lambda. Do not substitute the v2 secondary selection.

Reuse cached native features for 1845 fit, 275 validation and 550 test rows.
Do not read any label arrays. Bind exact input/report/selection-seal SHA256
and each actual NPZ/NPY payload. The original test-score archives provide
an exact-byte check of the reloaded source full64 affine application.
There are 108 heads and 324 head/split endpoints. Do not pick an encoder,
seed, method, reference class or dtype after observing outcomes.

## Compiler and fixed arithmetic paths

Fix class 11 as reference in zero-based indexing. For W in R^(d x 12)
and b in R^12, compile C=W[:,:11]-W[:,11:12] and beta=b[:11]-b[11].
Then the affine head [I11,0] returns all logits relative to class 11.
Its probabilities and argmax equal those of the original head in real
arithmetic. Embed C into 32 columns by appending 21 exact zero columns,
and embed the same readout in a 32x12 matrix with only 11 diagonal ones.

Serialize and reload all actual compiled tensors before evaluating:

1. Original full64 affine source head.
2. F64 contrast11, with two actual dense matrix products.
3. F64 contrast32, with two actual dense matrix products.
4. Original full32: cast cached X, W and b to F32, then apply.
5. F32 contrast11: compile C/beta in F64, then cast to F32.
6. The corresponding F32 contrast32.
7. F32 contrast11: cast W/b to F32, then subtract in F32.
8. The corresponding F32 contrast32.

Both source and candidate stable softmax use their actual score dtype:
subtract the row maximum, exponentiate, and normalize. F32 casting of a
cached feature is not a recomputed F32 recurrent encoder trajectory.

Per endpoint compare two F64 contrasts with full64; full32 with full64;
and each of four F32 contrasts with both full32 and full64: 11 comparisons,
3564 total. No compensating parameter, alternate reference or dtype path
may be introduced in response to failures in this run.

## Exact observed-trace margin check and fixed gates

Interpret every finite F64/F32 score as its exact binary rational, using
integer units of 2^-1074. Center baseline/candidate scores on class 11 in
those integers. Let E be the largest absolute centered-logit discrepancy
on one row and m be the baseline top1 minus top2 score. The sufficient
condition m>2E proves that this observed row's argmax is unchanged.
Rows failing this sufficient test are inconclusive, not automatically
observed classification failures. Ties are reported separately.

Report exact rational maxima/minima and row counts, observed argmax
differences, and the maximum row-normalized error E/max(1,max|baseline
centered logit|). Compare that ratio to its threshold using exact integer
cross products. Also report observed absolute probability discrepancies;
these are diagnostics of materialized softmax arrays, not interval proofs
of transcendental exponentiation.

The fixed qualification gate for each comparison is zero observed argmax
differences, row-normalized centered-logit error <=1e-10 for F64 vs F64
or <=1e-4 for any F32 path, and observed absolute probability error no
larger than the same tolerance. Do not relax thresholds after execution.
Passing this finite cache check is not a universal future-input floating
point guarantee or production admission. Absolute common logit values
are deliberately removed; do not infer equivalence of absolute Q/NDU.

## Evidence and independent replay

Retain all 108 compiled model NPZ archives on ROG. For every head/split/
path, retain C-order bytes SHA256, dtype and shape for actual scores and
probabilities (2592 tensors each; 5184 tensor manifests total). Do not
download the full feature/score arrays into the shared executor. Record
the first 128 affected rows per failed comparison, with explicit counts
and truncation flags. A separate read-only replayer will reconstruct all
fixed paths and match the score/probability hashes and independently
recalculate the exact dyadic comparison statistics.

The result must record source SHA, input pins, model/source-array payload
manifests, runtime versions, actual wall/CPU cost, label/encoder/fit/backward
call counts, and every failing endpoint. Hashes bind evidence; they do not
replace its arithmetic checks.

## Resource and interpretation limits

One CPU/BLAS thread, nice 19, CPU quota 100%, memory cap 2 GiB; 180 seconds
internal worker cap and 210 seconds supervisor cap. A synthetic arithmetic
test/timing may run first without any research arrays. No GPU allocation
or new encoder run is needed. Stop and report an exhausted cap rather
than quietly expanding it. Independent replay has its own same cap and
does not fit/select/modify any artifact from the first run.

The dense projection still computes native d-dimensional features and
embeds essentially the original head's task-dependent learned parameters.
It is not label-free random32, an equally parameter-budgeted encoder, a
smaller recurrent state, a reduction in upstream computation, or a new
learning algorithm. Known mathematical prior work is in PRIOR_WORK.md.
