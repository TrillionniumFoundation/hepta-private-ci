# Feature expansion: original numerical and lifecycle evidence

## Delivered behavior

The Rust HMCELL3 ridge state can append explicitly supplied Q12 hidden
columns without changing its original input dimensions or output heads.
Zero new output weights preserve the old represented function. Old bias
moves to the last coordinate; anchor and active head are padded separately.
The migration recomputes new moments from the retained original active
rows, including zero-weight rows, preserves removals and import history,
and guards artifact, epoch, generation, revision, and capacity identity.
It does not grant candidate adoption, utility, novelty, or reward authority.

The Schur-complement derivation gives the exact real-valued optimum for the
expanded quadratic. With S positive definite, H = T - C' S^-1 C, and
G = Bz - C' U*, the objective improvement is tr(G' H^-1 G) >= 0.
Strict improvement needs G != 0. Integer rounding has a separately stated
quadratic gap bound only when the rounded head remains representable.
The implementation rebuilds sufficient statistics and uses full Cholesky;
it is not an incremental rank-one implementation.

## One actual qualification run

The original owned just test child exited 0: 338 PASS, one stock-profile
SKIP, and all 52 mandatory names passed (40 inherited and 12 new controls).
The outer gate exited 1 because the collector pattern missed the actual
nextest ordinal field. No numerical qualification was repeated to repair
that collector. The original failed FINISH, complete source freeze, stderr,
JUnit, trace frames and actual retained test executable are included.

Independent readback verified all original bytes, 338 unique ordinary
JUnit testcases, all 52 required names, and twelve complete first-attempt
trace frames. The two PASS lines per new control share one ordinal and are
the progress and final displays of the same attempt. The future parser
change was checked by reparsing copied original evidence, with zero new
Rust tests, models, or build commands. All original failed bytes remain.

The command's wall time was 33.110151 seconds. Its own kernel wait4 reported
59.332934 user CPU seconds, 4.092724 system CPU seconds and raw max-RSS
1,290,616,832. These are complete command costs including compilation and
existing tests; they are not an update latency or BP comparison.

## Twelve completed controls

| ID | Actual result |
| --- | --- |
| F01 | Eight inputs preserve raw outputs/bits exactly; hidden width 2 to 4 adds 10 parameters. |
| F02 | Expanded head [0,3,0] has J = 11 q^2 and separates the selected opposite-sign inputs. |
| F03 | Duplicated features lower J to 8 q^2 without a new function span; another integer head reaches 7 q^2. |
| F04 | Separate anchor [1,0,-2] and active [5,0,3] survive migration; J = 45 q^2. |
| F05 | Exact old import retry, overlap, AlreadyMerged, epoch mismatch and bounded import history are distinguished. |
| F06 | Two active of three lifetime IDs, one tombstone, one zero-weight row and revision 5 survive without resets. |
| F07 | Thirteen malformed preflights refuse before migration calls. |
| F08 | Private S/B/c, shape and cache faults refuse without mutating the original state. |
| F09 | A removed row remains removed; one active of two lifetime IDs and the anchor remain intact. |
| F10 | D=512, H=255 to 256, K=16, one active row, capacity 4096; 596256 numerical-array bytes and 529 extra parameters. No maximum-size solve was run. |
| F11 | Equal-input targets 4q and 8q remain inconsistent; prediction 4q gives data loss 16q^2, J=24q^2. |
| F12 | Equal old S/B/c can imply opposite new cross/target moments; old summaries cannot recover missing feature moments. |

Here q = 4096. The nested completed instrumented calls total 71 artifact
decodes, 85 hidden transforms, 42 cached-head predictions, 34 full
predictions, 11 head quantizations and four solves. These categories overlap
by call nesting and must not be added as independent total work.

## Post-test source changes

The required scoped just fix and just fmt each exited 0. Fix changed only
a needless test vector to its equal array slice. Six Rust files were
formatted. Original, after-fix and after-format bytes and complete patches
are retained. No numerical tests were repeated merely after style changes,
as the repository instructions require. The future collector additionally
accepts the optional nextest ordinal; its original and corrected source,
minimal diff and readback are included.

Ten normal source commits, their exact patches, the tested source snapshot
and final committed source are in the archive. No force push, hook bypass,
protected-main merge, or production activation is part of this delivery.

## Scope and remaining work

This closes the explicit feature-expansion state migration and its finite
numerical/lifecycle controls. It does not establish that supplied new
features can be learned from traces, that all skills are identifiable from
visible input/output, that held-out utility improves, or that a foundation
model has been trained. Duplicate-column improvement can reflect the
regularizer alone. Conflict at identical input survives expansion.

The source and theory make the next efficiency gap concrete: full moment
rebuild and full factorization remain. A separately frozen rank-one
solver and a matched workload comparison are needed before a training-time
advantage can be claimed. Replaying old observations to obtain newly
required cross moments must be charged as work.

## Archive layout

- originals/: all completed evidence under the run root, excluding build caches.
- leaf-config/: all six exact leaf workspace/configuration files.
- source-final/: complete current numerical-crate and bound recipe sources.
- external/: original peer reviews and source/commit receipts.
- history/: all ten normal source patches.
- SOURCE_BINDING.json: tested and final Git identities.
- ARCHIVE_MANIFEST.json: every payload's original absolute path, size and SHA256.

The package verifier compares every member to its retained original bytes;
it executes no numerical or model code. Build caches are excluded, while
the actual tested executable is retained in originals/.
