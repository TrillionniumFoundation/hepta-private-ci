# SNIPS precision and immutable numeric history

This packet records an actual pure intelligence-eval correction, its original gates, and real histories produced before the production correction. It does not establish deployed training, independent users, PoUW payment, whole-repository CI success or replacement of backpropagation.

## Exact integrated source

Parent commit: `7f85d4db706cef34d1b00333f0c87a29950dca44`.
Final qualified tree: `a126707a20697d1d682288f1ab33963ea6cdbc00`.
Source commits: `c088fae3516650da13d69880f3eb86c7a84657e5`, then `6f8fb4ee9a3c807a99590a827dc0bffb85cb8e93`.
There are 32 changed files, 1,074 additions and 62 deletions (1,136 text lines), plus 18 explicitly counted binary fixtures totaling 14,771 bytes.
Complete binary patch SHA256: `f8dc2b0e8204e9b1d990f71e1ed40537dfacd8acc3da6fcb5e0a04d3a0a7d7cd`.

| Original command | Actual result | Command seconds |
| --- | --- | ---: |
| `just test -p codex-hepta-intelligence-eval` | 230 passed, zero failed/skipped; test execution 1.253 s | 11.771387220 |
| `just fix -p codex-hepta-intelligence-eval` | Exit 0; all 118 crate files unchanged | 11.528630190 |
| `just fmt` | Exit 0; all 118 crate files unchanged | 0.752967419 |

The final behavior log SHA256 is `dd45f4c8d36e664c1c7b381be2d9139ae8125adbc44a75b99a22b2ee712bfcdf`. Fix log: `6c7195293d06181c488696d24764bd57b17f57352ee416cbe0798e01a59f2c00`. All 118 actual pre-test source/manifest/fixture files are resolved to identical included final bytes or byte-checked immutable base Git blobs in `qualified/tested-before-fix/SOURCE_RESOLUTION.json`. No behavior tests were rerun after final fix/format. The existing private timing large-enum warning and test-only eight-byte reference warning remain unsuppressed.

## Actual failure, capture and freshness correction

Five new public API regressions were first run against unchanged old production code: one passed and four failed, including a constant reward 1/2 incorrectly estimated as zero, common quantized-weight scaling, ties and zero-weight behavior. The actual command took 11.026785341 s and returned exit 100. Its log hash is `f880bce75e61803e2afbb21e6ae9f1872bcc291ab7173df3ab929248b9ee5049`.

An earlier setup attempt did not create the intended new test file because the received patch used unsuitable new-file metadata. Cargo reported a missing target and ran no tests. The patch, original failed command and corrected test-source record are retained. This setup error is not counted as a production regression.

Before changing production code, an actual invocation of the old public E2/E3/E4 owners wrote 45 files (80,504 bytes) into three histories: E2 complete; E3 complete with the original E4 signed capsule; and E3 retained input followed by its original EmptyDataset error with no result. The 7.265158816-second capture succeeded. Log hash: `33869b1af58c68a97ef2a424d364fceb53f19e26be06fafe3c459a254343ae1d`. The literal original file bytes, full test-witness anchors, original input/plan, attempts, times, raw-input identities, complete result codec, complete signed capsule and diagnostic text are retained in `actual-legacy-history.tar.gz` (SHA256 `e56b818ae7bf14658626498b921d8c0136729f263307a8bfd541a5a488590e48`). Test-only capture wiring was removed after freezing the evidence. No new algorithm reminted an old seal or constructed a substitute legacy result.

The first corrected-source regression attempt preserved an older overlay file mtime via copy2. Cargo reused the previously built test binary, and the same four failures remained. That failed attempt and observed source/binary timestamps are retained in `CORE_FRESHNESS_CORRECTION.json`; it is not attributed to a newly compiled correction. Rewriting the identical source bytes with a current mtime caused the original command to compile the crate and pass all five regressions (4.263738281 s, log `3ab977c5db7622ec8f12d39193c46c84fd930ab3acea786ead06b6ebb5b1e864`). The later full 230-test run compiled the fully integrated numeric-version source. Gates and test selection were never weakened.

Two bookkeeping-only qualification setup attempts failed before creating a qualification: an unseeded temporary index, then a freshly base-seeded index without sparse-checkout skip-worktree flags. Both scripts and the exact diagnosis are preserved. Enumerating actual edits with the original worktree index and constructing the final tree from only those pinned 32 files resolved the issue without source or gate changes.

## Arithmetic behavior

SNIPS now accumulates `sum(weight_raw * reward_raw)` in Q64 and performs one final nearest/ties-even division by `sum(weight_raw)`. It does not first round each weighted reward to Q32 as IPS does. IPS, DR, ESS, support and all-action weight-envelope gates are unchanged. For the existing dataset and weight bounds, the new numerator uses at most 90 magnitude bits and the ESS weight-sum square at most 116, so checked i128 operations remain adequate.

Constant rewards and the convex hull of supplied Q32 rewards are preserved for nonnegative quantized weights. Scale invariance is claimed only for exactly proportional quantized weights whose original gates still pass. The point digest changes to v2. Confidence interval endpoints use the original IPS and mean-weight quantities and therefore do not numerically change; independent arithmetic review checks their existing outward rounding margin. This is not proof of actual propensities, independent clusters, future validity or real usefulness.

## Numeric identity and history boundaries

A private closed profile enum distinguishes the literal legacy profile from current `temporal-q32-snips-q64-v2`. Current temporal and qualification seals use new domains. Existing wire fields and journal magic are unchanged; receipt integrity recognizes precisely the actual old and current seal preimages. Historical integrity never reseals an old receipt.

New E2/E3 jobs use the current profile. Explicit public legacy recovery methods provide read-only old E2 input diagnostics and old E3 retained evaluations. Ordinary current recovery does not silently select the old profile. Saved E3 results must match their original job profile. Start, recompute, ordinary qualification, the independent current-use revalidator, and E4 create/publish reject legacy data before new provider release, consumption, Begin, journal append or authority CAS. E4 historical recovery still returns the entire original signed capsule using original E3 bytes; it does not make it current by changing the clock, digest or seal.

The three actual compatibility cases cover E2 diagnostics and no-work rejection; E3 complete/no-result literal recovery and no-work rejection; and whole E4 historical receipt equality with rejection by current qualification paths. A separate new current job produces the corrected 1/2 estimate, current profile, successful qualification/publication/revalidation and explicit recomputation. E2 has no full historical-result capability and is not represented as one. Test authorities remain test authorities; these are real-file and public-owner tests, not evidence of deployed consensus or production callers.

## Two reviewable stages

Stage 1 tree `713279bb513404101e6d11be2929c182f6feaa47`: nine files, +539/-62, 601 text lines. All eight production postimages simultaneously install the arithmetic and complete numeric identity/current-use boundary, with five public arithmetic regressions. There is no new-arithmetic/old-profile intermediate state.

Stage 2 tree `a126707a20697d1d682288f1ab33963ea6cdbc00`: 23 files, +535/-0, 535 text lines, 18 binary fixtures totaling 14,771 bytes. This adds compatibility tests, their child-module hook, fixture helper, provenance README and Bazel compile_data declaration. Stage 1 does not reference absent future fixtures.

Both exact stages separately passed their original formatter and `cargo check -p codex-hepta-intelligence-eval --tests`, without changing their source bytes. Stage-1 type check took 8.274104324 s; Stage-2 took 3.932111337 s. Exact command timings and log hashes are preserved mechanically in stages/CHECKS.json and each stage directory. The final 230 behavior tests belong to the integrated final source, not to an independently run Stage 1 behavior suite.

Independent reviews cover arithmetic bounds, confidence rounding, every current/legacy entry point, the literal captured bytes, module/fixture reachability and reconstructed Git trees. Their original NOT_RUN labels describe those reviewers' own source-only work; root's separate original gate records establish execution. A stage-review patch comparison initially differed only in abbreviated versus full Git index hashes; normalization proved entire patch equality and the original comparison was retained.

## Limits

This correction closes demonstrated SNIPS arithmetic and numeric-history compatibility defects at the tested pure-evaluation boundary. It does not close production host assembly, truthful logged probabilities, global alpha spending, independent user/lineage evidence, physical-work uniqueness, Chain payment finality, complete training cost, foundation-model emergence or a general replacement for BP. Broader remote CI failures remain separately reported. The paused PFT, MCP/SSE, host/C/raw and Chain execution/publication domains were not rerouted through this work. Both source proposals are draft PRs and have not been merged or approved.
