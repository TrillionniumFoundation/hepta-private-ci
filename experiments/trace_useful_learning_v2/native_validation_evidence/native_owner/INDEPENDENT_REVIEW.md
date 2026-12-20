# Independent source and evidence review

Review date: 2026-12-19 America/New_York (2026-12-20 UTC).
This review re-read the retained evidence and current implementation. It did not
rerun tests, modify production code, change runtime policy, or activate a model.

## Recomputed identities and observed results

All 162 entries in `final_source_sha256.json` matched the working-tree bytes.
Both source-manifest file hashes and every evidence hash listed in
`validation.json` matched. Comparing the frozen and final manifests found only
`codex-rs/hepta-intelligence/src/cell_ridge_artifact_tests.rs` changed after the
test freeze; no listed production source changed. The scope is the explicit
162-file manifest, not an assertion that every transitive workspace dependency
was separately audited. The locked Cargo graph is among the recorded inputs.

The locally retained parity executable independently hashes to
`c894702ff920dafba90d476a19f93029a7b7098e16a379994ff24b7cda593960`, matching the
desktop control and transfer manifest. JUnit inventories were counted directly:

| Evidence | Testcases | Failures | Errors | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Initial cloud run | 435 | 1 | 0 | 0 |
| Final cloud subset | 434 | 0 | 0 | 0 |
| Final cloud parity alone | 1 | 1 | 0 | 0 |

The two cloud parity attempts retain the 60-second timeout. The desktop record
contains exactly one successful test in 19.51134639326483 seconds, an
authoritative successful process state with exit code 0, complete durable output,
and all 1,495 examples for each of the two models. This supports **434 cloud
passes plus one same-binary desktop pass**, with the cloud timeout retained.

## Parent identity and inherited sources

`CellRidgeArtifactV1::from_learner` revalidates the full parent V2 manifest and
binds its generation, parameter kind, actual prior-head digest, and encoded size.
Publication then compares that V2 commitment with the actual owner registry's
`support_digest`. A canonical but different provenance claim cannot replace the
registered parent commitment.

The child source list is exactly the sorted, deduplicated union of the parent's
declared datasets and the current numerical snapshot. The compatibility digest
also binds this union. `publish_cell_ridge_artifact_v1`, cold loading, and each
`with_head` call check the current withdrawal owner. The real-owner test covers
both a dataset-independent parent and a derived parent with an ancestor source;
withdrawing that ancestor blocks cold loading and an existing consumer while
preserving the exact historical publication acknowledgement.

The historical acknowledgement does not select or install the head. The
read-only callback may return numerical values or copy candidate parameters;
those values still carry no FinalUse capability. An embedding application must
keep its own effect and installation checks at the actual use boundary.

## Boundaries that remain open

- The fixed-feature ridge solve is not a production text or multimodal encoder.
  The numeric snapshot digest does not establish raw-turn origin or a current
  Memory Replay grant for each training row.
- An eligible registered parent is not evidence that it is the actually
  executing complete encoder/router/head policy. Selection and installation
  owners must establish that relationship.
- The inherited source limit remains 64 distinct datasets, enforced by
  `hepta-learning-artifacts/src/closure_v2.rs`. A new distinct snapshot per
  generation cannot extend this direct source-list representation indefinitely.
- Withdrawal checking blocks the guarded candidate use; it does not remove
  influence from already trained parameters. Exact reconstruction requires
  source-aware statistics and an appropriate source-independent prior.
- The 1 MiB reservation covers bounded numerical backing storage, not process
  RSS or upstream capture/feature preparation. A late synchronous fit is
  discarded; the adapter does not preempt its computation.
- The separately versioned two-Cell filter must reset or replay after changes
  to its heads, encoder, likelihood/noise, or transition assumptions. The native
  implementation does not grant persistent-state migration authority.

## Reviewable dependency order

The smallest coherent sequence is: snapshot/prepared-definition binding;
native ridge adapter and tests; exact payload codec and tests; native context
filter and tests; signed artifact publication; then cold readback and current-use
consumer plus retained validation evidence. Export declarations must enter with
their implementing modules. The optional publication-only staging file has a
`CellHeadV1` import used only by tests; remove that import in that intermediate
index version and restore it with the cold consumer. This staging observation
does not require changing the final tested source tree.
