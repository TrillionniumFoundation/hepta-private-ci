# Original point-service and QP qualification: final52

The original six-stage execution and the named 52-source capture are now retained on this branch. They are distinct from the later private-helper source split, which still needs its own normal qualification.

## Original results

- PREPARE, CALLER, TEST, FIX, FMT and CAPTURE each returned H0 with complete durable logs and both EOFs. There were no external stage replays.
- The two-crate TEST recorded **964 passed, 2 skipped, 9 slow and 1 flaky** across 13 binaries. All 14 point-service and eight QP test definitions are joined to their original PASS results.
- The journal partial-frame test's first nextest try timed out at 60.272 seconds; the original built-in second try passed in 40.704 seconds. Both original records remain present.
- FIX returned 0 but its stderr contains three E0603 diagnostics from temporary-fix validation. It is not described as diagnostic-free.
- No post-FMT test was run. The later capture recovered 52 named source files (547249 bytes), 31 fixed files and 12 guards. Seven physical output files were recovered completely.
- The peer's saved-data review established 1538 unique checks using 1539 actual predicate evaluations: one receiver serialization mistake was corrected without rerunning the target or the complete review. Both first and corrected records are retained.

## Source and observation limits

Forty-two final source files were unchanged; the peer reviewed all 56 FIX/FMT hunks in ten changed files. The original test helper reached 617 lines after formatting. A separate SOURCE_ONLY proposal moves its unchanged 155-line trait implementation into a private child module; it preserves all 14 test names and bodies and leaves the failure-test module untouched. That proposal has not inherited the old test pass.

The E0603 diagnostic concerns cohort_coordinate_credit_episode_tests.rs, which was outside the original named capture. Its final state at the old capture cannot be inferred from these records. A later bounded read will be a new observation, not a backdated repair of the original capture. Whole-worktree cleanliness and compatibility with subsequent main changes remain separate work.

## Original bytes

PREPARE.original.json through CAPTURE.original.json retain the exact immutable stage archives. SOURCE_CAPTURE.original.json retains the exact original named capture. HANDOFF.original.utf8.json is a UTF-8 envelope: its content string reconstructs the exact original 1827684-byte handoff and all 79 members. The envelope identity is separate from the original identity. It contains final source bodies, base and pre-gate comparisons, both patches, all original receiver checks and the preserved first failure.

SIX_STAGE_CHAIN.json provides handles, digests and string fingerprints. ROOT_PUBLICATION_SCOPE.json records this publication's identity checks and limits; it does not edit pending fields in original documents. No compiler, Rust test, solver, model or H process was entered to publish these records.
