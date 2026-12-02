# Constructive gradient-free learning: proof and exact controls

This independent stage starts from audit commit
`544b4cee4a0535888ec81c994dcf8dbb4d79d29e`. It changes no production Rust,
does not invoke Cargo or a GPU, and does not create a teacher-data issuer or
learning authority. It supplies a positive mathematical construction alongside
explicit impossibility and implementation boundaries.

## The constructive result

For iid authorized distinct events, a fixed finite-dimensional representation,
fixed one-hot label semantics, and deterministic dyadic bins, maintain integer
per-bin counts N and class sums S. With one zero-centered SUM-ridge prior and
no separate trainable bias, the exact fit is S/(N+1). The accompanying proof
derives expected excess squared risk <= A_ell + 2^(d ell)/(n+1), where A_ell is
the fixed-partition approximation error. Taking ell=floor(log2(n)/(2d)) for
n>=1 gives consistency relative to the fixed representation without BP.

This is an existence result with explicit assumptions, not a claim of a new
research discovery, production integration, universally fast convergence,
feature learning, foundation-model emergence, or useful-work certification.
[PROOF.md](PROOF.md) supplies each step, including empty bins and n=0.

## Actual finite controls

Run:

```text
python3 qualification/constructive_learning_17dd/controls.py --output /tmp/constructive-controls.json
```

The single recorded run in [CONTROLS.json](CONTROLS.json) passed all five
groups in **267,028,381 ns** of the control-function wall-clock window and
265,802,904 ns of process CPU time, with Python 3.12.16. Timing excludes
imports and receipt serialization; it is not an end-to-end training benchmark.

| Control | Actual coverage |
| --- | --- |
| Binomial boundary identity | n=0..16; p=0,1/7,1/2,1; 68 cases |
| Conditional one-hot risk | r=0..16; q=0,1/3,1/2,1; 68 cases |
| Weighted cell contribution | 272 exact cases |
| Classification inequality | 1,224 exact pointwise comparisons, including rounded scores |
| Unique ridge minimizer identity | 612 completed-square checks against independently evaluated objectives |
| Population decomposition | 1,023 fully enumerated datasets under 15 sample-size/partition configurations |
| Level schedule | 8,192 integer-only checks; n=0 is separate |
| Merge and refusal | 24 disjoint-shard orders; overlap/level/label-order rejection |
| Failure witnesses | duplicate prior, averaged fits, missing child information, fixed-Q error, trainable bias, and two observationally identical utility worlds |

The arithmetic uses standard-library integers and `Fraction`; risk comparisons
do not use floating point. These controls check finite identities and witnesses.
They do not experimentally establish the universal theorem, which requires the
separate proof and its sampling assumptions. They are not counted as Rust tests.

## Corrections and limits that matter to integration

- Variance is the trace of the one-hot covariance. The p=0 identity is weighted;
  an empty bin does not have expectation E[1/(N+1)]=0.
- The half-grid quantization bound applies to nearest rounding. Floor/truncation
  needs the one-grid bound. Fixed Q24 is not exact universal regression or
  classification consistency; both have explicit positive-error witnesses.
- Only data counts/sums merge. Each shard's ridge prior must not be merged.
  Coarse moments cannot recover child bins without the underlying information.
- Distinct event IDs and valid permission do not establish iid sampling or
  environmental truth. Always-a0 logs cannot identify a1 utility: identical
  logs are compatible with target improvements -1/2 and +1/2.
- Existing Hepta affine ridge trains a global bias and is bounded to 256 rows
  and 64 non-bias features. It is a different objective and lifecycle from this
  hypothetical growing-bin learner. Genuine private batches, full context,
  fixed-parent/feature-generation checks and DENY_ALL remain unchanged.

[SOURCE_CONTEXT.json](SOURCE_CONTEXT.json) pins eight actual source files
across the audit base and the separately published ActionOnly prototype, plus
the primary histogram-regression literature context. Their snapshots are not
silently treated as one production tree. No old native qualification is reused.
