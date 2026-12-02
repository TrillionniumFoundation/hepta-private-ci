# Combined Cell learning: native qualification and exact recovery

This directory retains the actual combined Neuron qualification. The package
ran **315 tests: 315 passed, zero skipped**. The full package command took
13.401 seconds; nextest reported 12.129 seconds. The focused objective-profile
composition control passed first, in a separate 19.067-second command including
incremental compilation. Build and test concurrency were both limited to two.

## Source identity

The tested baseline was `976a066054d7ced46319d8a3d60373b250a46859`, with 23
explicitly overlaid Neuron source files. The original local integration label
was `6f5e7d6c2149451d147a312d556ad78a18027d45`. A transient workspace reset
removed the local checkout and its unpublished Git objects after the native
run. That old label is provenance, not a claim that the old commit was published.

The new recovery commit copies the retained source bytes. It does not recreate
the original commit identity or claim a new test execution. This large source
commit is a mechanical recovery of the previously staged, combined source.
The original stage boundaries were the typed dense action-head port, live
unknown-dispatch fence, preflight rejection, proposal attempt costs, independent
head learner, ActionOnly fitter and retention, fixed-feature statistics,
integer residual certificate, activation identity encoder, and the composition
control. Each survives as separate source modules.

The complete native source inventory contained **10,491 materialized files**.
Its SHA256 is:

`242f4a25be0afa1810bf4edebb2c60060e1fd4d271b9bcf32a41c59a7d2fac5c`

The original input archive SHA256 was:

`0804369b24f24ac2a36c64845b98a33ad1ce5f7a25aee42d21d3e681ad9087e6`

The original complete qualification archive is retained on the operator machine
at `/home/qian-qi/cell-learning-integration-qualified-17dd-v2.tar.gz`, 1,162,667
bytes, SHA256:

`e919cbf6c9bbae5649bce0b9a0d3291a979143019ea8a1e532d33503c2369f32`

The smaller [recovery source pack](recovery-source-pack.tar.gz) is independently
hashed by [RECOVERY_MANIFEST.json](RECOVERY_MANIFEST.json). It contains every
overlaid final source file, the exact test logs and command receipts, and the
selected original and final source hashes. The full inventories remain in the
original qualification archive; the reduced pack does not pretend to contain
the full checkout.

## Native commands and final source review

The authoritative successful durable job was
`1a2373ec6f0-e37d-62b`. Its complete command receipt is
[original-evidence/receipt.json](original-evidence/receipt.json).

```text
just fmt
just test -p codex-hepta-neuron --offline --test-threads 2 -E test(profile_composition)
just test -p codex-hepta-neuron --offline --test-threads 2
just fix -p codex-hepta-neuron --offline
just fmt
```

The full materialized source inventory stayed unchanged during both test
commands. Final fix and format completed in 22.400 and 2.086 seconds respectively.
There was **one post-test change**, only in
`cell_head_profile_composition_tests.rs`: Clippy replaced the no-longer-needed
`training.clone()` with moving `training`. No production source changed.

This is an ownership/allocation simplification in the test fixture. The original
vector had no subsequent use, and the same owned samples are modified and passed
to the same APIs. Replacing that single expression in the recovered final file
with the original expression reproduced the exact pre-fix source SHA256.
[tested-composition-source.rs](tested-composition-source.rs) preserves those
verified original tested bytes. The original and final selected inventories
are retained separately. Tests were not rerun after the required final fix/fmt.

The fix log also reports the existing `runtime_bound_tests.rs` type-complexity
warning and an unused workspace `imbl` patch warning. This record does not label
the run warning-free.

The first preparation job, `1a2373b8b43-e37d-605`, failed with exit 128 while a
shared clone traversed an unavailable promisor object. It did not start a build
or test. Its authoritative terminal result was observed before a new preparation
used a local Git worktree of the exact baseline. The original failure receipt
and stderr are retained in `original-evidence/original-preparation-failure/`.
This was not a replay of an execution whose outcome remained unknown.

## What the combined control proves

The explicit ActionOnly API accepts exactly one one-hot action and never
synthesizes a value label. It freezes value and uncertainty parameters plus the
abstention threshold, while actual evaluation and retention still compute all
readout channels. The separate fixed-feature statistics and certificate APIs
in this checkpoint retain their original action-plus-value objectives.

The new composition control executes those real APIs together:

1. Action-only labels are rejected by the legacy all-channel statistics
   constructor.
2. On an exactly representable symmetric fixture, an ActionOnly fit and an
   explicit, different all-channel dataset with zero value targets produce the
   same numerical artifact bytes. Their training and plan commitments differ.
3. The same cold artifact can be passed to the legacy certificate API. That
   certificate remains the legacy profile, includes `a + 1` trained outputs,
   and binds the actual statistics, parent, candidate and ridge coefficient.
4. Changing the explicit value labels changes the statistics commitment and the
   residual bound for the same artifact. A zero bound becomes a positive bound.
   Both results keep `DENY_ALL` authority.

Artifact bytes therefore do not authenticate the objective, teacher or label
source. The fitted wrapper alone is not a universal certificate firewall.
Consumers must bind the intended objective and the actual data/route context.

The five activation-identity controls also executed natively in this combined
package. They exercise nonzero fractional/boundary coordinates, true request
and generation checks, real cold artifact validation, and dense output bounds.
This encoder performs state copy/hash plus the dense readout. It is not a
pretrained foundation-model encoder and does not claim such a forward pass.

## Boundaries still open at this checkpoint

- ActionOnly statistics and an ActionOnly-specific certificate are a later
  source stage, not implemented by this checkpoint's legacy numerical APIs.
- Teacher trajectory provenance, user capture/persistence grants and enrollment
  are outside this package qualification.
- Unique event identities and a fixed feature ABI do not prove independent users,
  independent observations, unseen-task quality or useful-work reward eligibility.
- The real-affine residual certificate is conditional on its stated statistics
  and objective. Native Q24 truncation loss requires its separate bridge.
- The live indeterminate-dispatch fence does not prove cold backend quiescence.
- This package result does not qualify Agentd, Chain, a distributed foundation
  model, or a wall-time advantage over complete backpropagation training.

These boundaries stay explicit while later stages are implemented. No broad
benchmark, GPU training campaign or scheduled hourly task was launched for
this qualification or its recovery.
