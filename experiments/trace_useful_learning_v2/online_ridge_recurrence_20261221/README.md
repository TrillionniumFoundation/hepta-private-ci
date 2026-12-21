# Fixed-anchor online ridge updates and source removal

Date: 2026-12-21 (America/New_York).

## Result and implementation scope

A fixed-coordinate linear readout can incorporate a row, or remove an actually
present row, without solving the entire dense normal equation again in exact
arithmetic. The objective anchor and regularizer must stay fixed. Replacing the
anchor by the most recently trained head changes the objective.

This directory contains an exact-rational diagnostic and an independent batch
Gauss-Jordan reference. It does not change the source-row adapter's production
eligibility rules. At Hepta commit
[66283da](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/66283da88b553b9426bd3ac6548ca23694993ed4),
the source adapter still admits a data-independent zero generation-1 parent and
one generation-2 fitted head. A learned parent cannot be made eligible merely by
calling it a new prior or deleting its old source metadata.

The formulas are standard recursive least squares / rank-one inverse updates,
associated with
[Sherman and Morrison (1950), Annals of Mathematical Statistics 21(1), 124–127](https://doi.org/10.1214/aoms/1177729893).
The proof below is given explicitly. These are not new whole-model training
theorems.

## 1. Fix the actual objective

For each currently present row instance i, let x_i be a d-dimensional feature
column and y_i an m-dimensional target column. The weights and anchor have shape
m by d. Use a fixed lambda > 0 and fixed W_0:

$$
L_D(W)=\sum_{i\in D}\|Wx_i-y_i\|_2^2
       +\lambda\|W-W_0\|_F^2.
$$

D is a multiset of identified row instances. Equal numerical rows can be
different instances, and multiplicity affects the objective. Numerical
duplication does not create an independent statistical evaluation sample.

Define

$$
A_D=\lambda I+\sum_{i\in D}x_ix_i^\top,\qquad
C_D=\lambda W_0+\sum_{i\in D}y_ix_i^\top,\qquad
P_D=A_D^{-1}.
$$

Since A_D is positive definite, the normal equation WA_D=C_D has the unique
solution W_D=C_DP_D. All updates below assume the same feature ordering,
normalization, target coordinates, lambda, and W_0. A new encoder generally
requires re-encoding/rebuilding the rows; its new moments cannot be recovered
from arbitrary old moments alone.

This objective uses an unnormalized row sum. Averaging the row loss while
keeping a fixed regularizer coefficient instead makes the equivalent summed
regularizer depend on the row count; that is a different update problem.

The operational predecessor artifact and the objective anchor have different
jobs. The predecessor records the current publication lineage; the anchor
specifies the optimization problem. They must not be conflated in a future
multi-generation source adapter.

## 2. Add one row using the pre-update state

Let x,y be the new row, v=Px, and d_+=1+x^T P x. All right-hand-side quantities
use the same old P and W. Then

$$
P_+=P-\frac{vv^\top}{d_+},\qquad
W_+=W+\frac{(y-Wx)v^\top}{d_+}.
$$

Here d_+ >= 1 because P is positive definite. Multiplying the proposed P_+ by
A+xx^T gives the identity. Substituting C_+=C+yx^T into C_+P_+ and collecting
the rank-one terms gives the displayed weight update.

This is an algebraic replacement for the dense solve within this particular
linear objective. It does not produce the nonlinear representation or targets.

## 3. Remove one row that is actually present

For a row instance in D, define d_-=1-x^T P x. With the same pre-update convention,

$$
P_-=P+\frac{vv^\top}{d_-},\qquad
W_-=W-\frac{(y-Wx)v^\top}{d_-}.
$$

To prove the denominator is positive, let
B=A-xx^T=lambda I+sum_{remaining} x_i x_i^T, which is positive definite.
Writing t_0=x^T B^{-1}x >= 0 and applying the addition identity gives

$$
x^\top P x=\frac{t_0}{1+t_0},\qquad
d_-=\frac{1}{1+t_0}>0.
$$

Since B >= lambda I,

$$
\frac{\lambda}{\lambda+\|x\|_2^2}\le d_-\le1.
$$

Multiplication verifies that the proposed P_- is B^{-1}; expanding
(C-yx^T)P_- gives the weight update. Removing a source containing several rows
is a sequence of such deletions. An implementation must publish the group
change atomically if partial withdrawal is not a meaningful state.

The denominator test does not establish membership or permission. Subtracting
a row that never existed can also leave a positive-definite matrix. A real
source owner must establish the exact contribution to remove and the current
withdrawal state. The diagnostic only keeps a local ID-to-row map; its IDs are
not authenticated provenance.

## 4. Three concrete failure modes

### 4.1 Moving the anchor changes the learning problem

For lambda=1, W_0=0 and two rows with x=y=1:

| Calculation | Exact scalar weight |
| --- | --- |
| First row with the original anchor | 1/2 |
| Both rows with the original anchor | 2/3 |
| Only the second row, with the first fitted head as anchor | 3/4 |
| Both rows, with the first fitted head as anchor | 5/6 |

Both moving-anchor variants solve different objectives. Neither is an exact
continuation of the fixed-anchor cumulative fit.

### 4.2 A head alone does not identify its sufficient statistics

With lambda=1 and W_0=0, a history with A=2,C=1 and a different history with
A=4,C=2 both publish W=1/2. For example, the first has one row (x,y)=(1,1);
the second has three rows (1,1),(1,1),(1,0). After adding (1,0), their exact
new heads are 1/3 and 2/5. Persisting W alone cannot recover the correct
continuation. A provenance-preserving rebuild or sufficient-statistic state
is necessary.

### 4.3 Q24 inverse storage can erase a valid deletion denominator

Let S=2^24, lambda=1/S, x=8, and let the current data contain this single row.
In scalar coordinates,

$$
A=64+1/S,\quad P=\frac{S}{64S+1},\quad
d_-=\frac{1}{64S+1}=\frac{1}{1073741825}>0.
$$

Nearest Q24 rounding of P gives exactly 1/64. Therefore computing d_- from that
rounded inverse gives zero. Even computing the exact d_- first and subsequently
rounding d_- itself to Q24 gives zero. The exact deletion is well-defined and
returns P_remaining=S.

This is a numerical example for an inverse-storage design. The diagnostic does
not identify a reproduced failure in the existing native ridge fitter, which
has not been replaced by this inverse recurrence.

Clamping the denominator, silently increasing lambda, or treating the deletion
as a no-op changes the objective. A low-precision recurrence needs error control
and a fallback to retained/reconstructible sufficient statistics plus a stable
solve. In exact arithmetic the formulas are identities; that statement does
not transfer automatically to finite-precision storage.

## 5. What must be retained for useful online learning

For a fixed basis, G=sum xx^T and H=sum yx^T permit reconstruction of A and C
without changing the objective. Row-level or source-level contributions are
also needed for the granularity of deletion that the system promises.

The exact-rational diagnostic stores complete rows. Its memory use therefore
includes the row map in addition to P and W. A production design that stores
only grouped moments changes the available deletion granularity and needs its
own ownership and persistence contract.

For one row, dense recurrence arithmetic takes O(d^2+md) operations and stores
O(d^2+md) numerical state, excluding provenance/row storage. A generic dense
refactorization takes O(d^3) plus solves, but a fair practical comparison must
also consider square-root updates, batched solves, existing optimized routines,
conditioning, feature extraction, owner checks, persistence, and network work.
No training-time comparison is measured in this directory.

A source removal must also account for inherited contributions in learned
anchors, other artifacts, cached states, and descendant models. Editing this
one readout or deleting a metadata reference does not remove those other
dependencies. The current production adapter's conservative eligibility rule
remains in force until a separate owner-approved rebuild/lineage policy exists.

## 6. Executed diagnostic

Run from this directory:

~~~sh
python3 check_online_ridge.py --output results.json
python3 -O check_online_ridge.py --verify results.json
~~~

The recurrence implementation and batch oracle use different computations:
the implementation applies rank-one formulas; the oracle reconstructs A,C from
the present row multiset and solves with exact Gauss-Jordan elimination.

| Check | Actual result |
| --- | --- |
| Fixtures | 3 |
| Orders per fixture | 3 |
| States checked against independent batch solve | 126 |
| Row additions / removals | 63 / 63 |
| Atomic source-group deletions | 9 |
| Invalid operations rejected without state change | 36 |
| Left inverse, right inverse, normal-equation residuals | Exactly zero at all 126 checked states |
| Normal execution | Exit 0 |
| Optimized Python replay of saved results | Exit 0 |
| Optimized Python verification after a stored weight was changed to zero | Rejected, exit 1 |

The fixtures include nonzero rational anchors, multiple outputs, dependent
features, repeated numerical inputs with distinct row IDs, mixed signs, and
a return to the empty-data anchor. Finite fixtures support implementation
correctness on those cases; the general exact-arithmetic statement is supplied
by the algebra above.

All checks use explicit exceptions rather than Python assert statements, so
optimization does not remove the verification. The mutation is deliberately
incorrect saved evidence, not a modified production model. Its expected
failure log is retained.

The run receipt records elapsed diagnostic-checking time for traceability.
Those times are not training measurements, native performance results, or
evidence of BP speedup.

## 7. Files and review

- online_ridge.py: local exact-rational recurrence and row bookkeeping.
- check_online_ridge.py: independent batch reference, finite cases, replay.
- results.json: complete rational state records and counterexamples.
- run-receipt.json and three logs: actual commands and exit statuses.
- MATHEMATICAL_REVIEW_20261221.md: independent static review of the formulas,
  denominator bound, and counterexamples; not a review of the Python code.
- MANIFEST.json: file identities for this diagnostic.

This work closes a precise algebraic and finite-diagnostic question about a
fixed linear objective. Native multi-generation ownership, source-approved
rebuilds, low-precision solver design, real teacher trajectories, quality
qualification, and full-model training remain separate implementation and
experimental requirements.
