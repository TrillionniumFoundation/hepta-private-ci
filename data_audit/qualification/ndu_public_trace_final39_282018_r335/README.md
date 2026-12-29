# Public trace final 39: original gate and named recovery

The published source is the exact post-FIX/FMT set of 39 named Rust files, 400065 bytes. Its public-trace owner retains original rows, payment and acknowledgement stages, same-tick ordering, common public observation boundaries, and the shared episode work account.

## Observed gate

| Stage | Original observation |
| --- | --- |
| PREPARE / CALLER | Original successful receipts retained in full |
| TEST | 942 passed, 2 skipped; before FIX/FMT |
| FIX / FMT | Both original jobs exited 0 |
| Original CAPTURE | Exited 1 when full-worktree git status exceeded 60 seconds |
| Named recovery | New authorized job exited 0; 7 evidence files, 5281728 bytes, 85 fixed-version pages |
| Post-FMT tests | None; no test or compiler was replayed during recovery |

Named recovery job: desktop / 1a2c05097e8-49c7-12180. The original failed CAPTURE is preserved unchanged.

## Independent Root acceptance

ROOT_ACCEPTANCE.json records 312 independently recomputed source and bidirectional patch checks across all 39 files. At the publication parent, 31 existing paths already matched the final source exactly; the NDU lib baseline matched the earlier actual32 source and gained 19 module/export lines. Seven new public-trace files and that lib change complete this publication.

Root read every hunk of the eight FIX/FMT-changed files. Changes comprise wrapping, optional trailing commas, item ordering, equivalent return-arm blocks, and one nested if-let transformed into an equivalent short-circuit let chain. No arithmetic constants, payment/completion rules or assertions were changed. This is a review of the supplied changes, not a general Rust equivalence proof.

The original source, workflow, PREPARE, CALLER, TEST, FIX, FMT, failed CAPTURE, successful source capture and recovery actual are stored in original UTF-8 envelopes. Each envelope preserves the complete original text, original Git blob and bytes/SHA256. Its outer envelope identity is separate.

## Scope

This accepts the exact named source set and its observed original gate. Whole-worktree cleanliness, other tracked files after FMT and untracked paths outside the named list remain unknown. Stable original index bytes do not assert index-to-HEAD tree equivalence. Historical receipts retain their original pending-Root flags; ROOT_ACCEPTANCE.json is the later acceptance.

Public traces are declared complete cohorts on a common observation grid. They do not by themselves establish an unbiased real provider law, an optimal policy, media quality, or a full HIA implementation. The next point-service and QP integration is a separately reviewed source and gate.
