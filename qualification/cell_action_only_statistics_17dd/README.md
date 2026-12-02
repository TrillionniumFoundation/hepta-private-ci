# Bound ActionOnly statistics and conditional integer certificate

This stage adds bounded, fixed-parent statistics for genuine one-hot **action** labels. It does not add value supervision. It also adds a distinct certificate for the action-only real affine SUM-ridge objective. All fitted results and certificates remain `DENY_ALL`.

The source basis is recovered combined Neuron commit `bb39002e225bc86637c12a30835a6c242e32f1cf`, whose retained source was separately qualified by the root agent. This work's own native result must be read from the receipts in this directory; the prior 315-test result is not evidence for the added code.

## Public boundary

`CellHeadActionOnlyStatisticsV1::from_samples(binding, supervision, head_scope, parent_artifact, samples)` checks the actual canonical parent against `CellActionHeadBindingV1` and uses the same canonical training-context tuple as the existing action learner. The tuple includes ordered candidate IDs through the action binding, source and head scopes, route policy, action semantics, and target recipe. The original learner's domain strings and tuple order are preserved by the private helper extraction.

The new object owns `S` with `(d+1)^2` entries and **exactly** `a*(d+1)` RHS entries. There is no missing-value placeholder and no conversion into the legacy all-channel statistics object. Every sample is checked before moment allocation or retained context copies; bounded artifact/context validation has its own hashing/allocation work before that point.

Merge requires the complete binding, supervision, head scope, parent and objective context to agree. It rejects overlapping row IDs, more than 256 combined rows, incompatible bindings and checked-add overflow before mutating the original object. Different row IDs with the same input are still allowed observations; this is not evidence of independent users or of fresh physical work.

`fit(parent, plan)` returns `CellHeadActionOnlyStatisticsFitV1`, with a separate moments-fit receipt/profile and no conversion to the legacy fit or the per-row ActionOnly wrapper. It adds the original parent's prior once, solves only `a` output rows and copies value, uncertainty and threshold parameters unchanged. Actual inference still computes all `a+2` channels. `evaluate_holdout` scores only actual one-hot action labels and applies the existing row-ID/input split restrictions.

| API | Target rows | Fit/statistics profile |
| --- | ---: | --- |
| Existing per-row ActionOnly | `a` | `cell-head-action-only-onehot-ridge-native-f64-q24-v1` |
| New ActionOnly moments | `a` | `cell-head-action-only-onehot-statistics-i128-f64-q24-v1` |
| Existing all-channel moments | `a+1` | `cell-head-affine-ridge-statistics-i128-f64-q24-v1` |

The new certificate profile is `cell-head-action-only-onehot-residual-i128-u128-gap-v1`. It explicitly includes the canonical context, parent, candidate, statistics digest and exact `ridge_q24` coefficient. A certificate over one target profile cannot be promoted into another profile by matching only the candidate artifact digest.

## Exact mathematical scope

Let `Q = 2^24`, `p = d+1`, `k = a`, raw integer feature rows `z_i` include a bias coordinate `Q`, and raw one-hot labels `y_i` have exactly one entry `Q`. With raw candidate action coefficients `W`, raw parent coefficients `P` and `lambda = L/Q`, the real affine objective is

\[
J_A(W/Q)=\sum_i\|(W/Q)(z_i/Q)-y_i/Q\|^2
          +(L/Q)\|W/Q-P/Q\|_F^2.
\]

The integer sufficient statistics contain only data:

\[
S=\sum_i z_i z_i^T,\qquad T=\sum_i y_i z_i^T.
\]

For disjoint samples in the same declared context and exactly the same feature coordinates, `S` and `T` add associatively and commutatively. Under the existing caps their accumulations are exact in `i128`. The parent prior is not included in shards, so it is added exactly once when fitting. This proves equivalence of the real objective; it does not promise every per-row FP64 accumulation and final Q24 tie will produce identical bits. The native comparison uses an exactly representable small fixture.

Define the raw integer normal residual

\[
R = W S + Q\{L(W-P)-T\}.
\]

With `H = S/Q^2 + (L/Q) I`, strict positive `L` gives `H >= (L/Q) I`. The exact quadratic identity and conservative bound are

\[
J_A(W/Q)-\min J_A
=\operatorname{tr}[(R/Q^3)H^{-1}(R/Q^3)^T]
\le \frac{\|R\|_F^2}{L Q^5}.
\]

This concerns the **final candidate's** raw Q24 parameters, so it does not assume that the FP64 solver found the exact optimum. The old and new certificate wrappers reuse the same checked integer residual/upper-rounding kernel. A closed private objective enum selects `k`; callers cannot select an arbitrary profile string or mask. The old wrapper still uses `a+1` and retains its public structure, namespace, digest layout and count formulas.

The candidate must be the same Cell, ABI, dimensions and adjacent generation. For the new objective every value and uncertainty weight/bias and the abstain threshold must equal the original parent. These checks apply to the actual decoded artifact, including cold-loaded bytes.

The implementation keeps the old conservative caps: `n <= 256`, `p <= 65`, `k <= 17` (the new case actually has `k <= 16`), features/parameters bounded by `8Q`, and `1 <= L <= 1,000,000 Q`. The old residual bound remains conservative. Each magnitude is rounded **up** after a binary shift to at most 58 significant bits; at most 1,105 squared terms fit strictly below `2^127`. The squared sum is divided by `L` with upward integer rounding. The result is a canonical `u128` mantissa times a power of two, using no new BigInt dependency and no floating-point certificate. The existing exact binary threshold comparator is unchanged.

Native output uses integer truncation. This certificate does not directly bound that different objective, nor does it establish task success, truthful teachers, source authorization, independent generalization, retention on unseen features, or useful-work rewards.

## Independent exact controls

`fraction_oracle.py` uses Python `Fraction` and the diagonal quadratic objective, independently of Rust's integer-residual implementation. It checks:

- Two actions, two features plus bias, two rows and `lambda = 2` give the exact action optimum and zero action gap.
- The same cold artifact can also optimize a separate, explicitly specified synthetic full-target dataset. Changing only that full dataset's value targets gives **true full-objective gap 1 and residual upper bound 2**, while the action-only gap stays zero.
- Perturbing one action coefficient by one raw Q24 tick gives **true affine gap `2^-46` and certified upper bound `2^-45`**. The nonzero bound tests the numeric path rather than only exact-zero handling.

The Rust controls also exercise real owner-produced projection batches, per-row versus merged fits, cold readout, full frozen-channel behavior on paired equal features, different shard orders, invalid one-hot labels, duplicate rows, overflow and row-budget rejection. Another control constructs a new *valid* action binding with reversed candidate IDs over the same actual head; it cannot merge with the original context. A changed target recipe is also rejected without mutation.

These synthetic, predetermined controls are neither an independent held-out task study nor adaptive online model selection.

## Costs and unresolved lifecycle boundaries

Moment construction and merging happen before fit and are outside the fit receipt's timer/solver budget. Context validation and input preflight also cost time. The certificate records its own elapsed time, residual-product count and square count; these are not whole-system FLOPs or a claim that certification is free. On the two-action, three-coordinate certificate fixture there are 30 residual products and 6 bound squares; the corresponding full-channel objective has 45 and 9.

The strict parent/context constraints intentionally remain. This stage does not permit statistics to be silently rebound after a head update, relabel an old batch to a new generation, or equate feature revision with physical worker generation. Different agent/run/principal scopes cannot merge under this profile. Cross-user pooling needs a separate authenticated row-admission and semantic-family design; deleting scope checks would not provide it.

It adds no distributed transport, serialized statistics admission, teacher-label issuer, durable training ledger, automatic adoption, adaptive holdout policy, Sybil defense or reward allocation. Canonical context binds declarations and arithmetic; it does not authenticate those declarations.

## Native evidence

The bounded runner is `run_native_gate.py`. It creates an independent worktree from `976a066`, overlays the complete source diff, uses the released Neuron target with two build jobs, runs pretest formatting, and records full materialized source inventories before/after test and after fix/format. It preserves original logs on any failure. The intended package gate is `just test -p codex-hepta-neuron --offline --test-threads 2`, followed by scoped fix and format, without a second test after those final steps.

The single native job `1a23759d949-e37d-7d3` completed successfully: **320 passed, 0 skipped**, with all five added controls executed. Nextest execution was 16.238 seconds; the full test command was 32.619 seconds. Scoped fix and final formatting returned zero and changed no source bytes. No second native test was run.

The before-test, after-test, after-fix and after-format inventories are byte-identical, SHA256 `578b13d6d600af0a7973733ab41c22531dd99fa5d18e0a2f8fa5451dc007c462`. They contain 10,496 materialized git-index files and explicitly list 1,029 sparse omissions. Independent `file_info` reads for all four original files are preserved in `read_verification.json`. The complete source overlay patch against `976a066`, using the native repository's nine-digit Git object abbreviations, is SHA256 `f689ac5ccd31fe62843fc52ba0d0844e2864bfe9a4aa083827f6812743d6a884` and matches the recovered local source exactly (`git diff --abbrev=9 --binary 976a066 -- codex-rs/hepta-neuron`).

`inventory_base.json.gz` plus `inventory_deltas.json` reconstruct all five original inventory byte streams, including the pre-format input. `verify_evidence.py` verifies those original hashes, every phase log, the sole 320-test result, and each recovered source file against the original native inventory. This is lossless storage, not a replacement for the original receipts.

The evidence retrieval workflow had a separate process-state error: auxiliary export job `1a2375e0938-e37d-829` remained **unknown**, and the operator incorrectly submitted a second export under a new key. This did not rerun the native qualification. The subsequent successful export does not resolve, cancel or prove non-execution of the first helper. Both submissions and the observed error are retained in `export_process_records.json`. After this correction, retrieval used version-pinned `file_info`/`binary_read`, with every chunk and the complete archive SHA256 checked. No further unknown helper was redispatched.
