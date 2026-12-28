# Qualified common-clock Riccati route through the F32 portfolio owner

## Outcome

The separate common-clock Riccati profile now has an actual native qualification and a normal Rust-library route through F32PortfolioSessionV1. All eight final files were published and read back exactly on research/ndu-f32-encoder-joint-main-a09-282018-v1, final commit 47eb21856141407325ff2097c3b71cb140cfe87e.

This implements the bounded conditional-law evaluator and owner interface needed by the output-portfolio programme. It preserves the existing fixed-eta joint objective as a separate profile. The next implementation work is empirical integer-count law integration, complete work/cost accounting, and decoder completion custody.

## Actual qualification

| Stage | Original H identity | Actual result |
| --- | --- | --- |
| Changed NDU package | desktop/1a2ba6397c0-49c7-28df | 211/211 passed; zero skipped |
| Scoped fix | desktop/1a2ba6b794c-49c7-2a28 | Exit 0 |
| Formatting | desktop/1a2ba70fbe5-49c7-2af9 | Exit 0 |
| Final source capture | desktop/1a2ba75847a-49c7-2b93 | Exit 0; eight files, 92,339 bytes |

The order was test, fix, fmt, then source capture. There was no test execution after fix/fmt. The 211-test run includes 17 new tests: ten arithmetic/profile tests, six complete-menu owner tests and one F32/refinement/ACK integration test. The earlier qualified F32 parent had its own 194-test NDU run; these counts are successive runs, not additive coverage.

All fifteen original H operations are retained, including failed and observational work. Every final process record is complete and durable, with full independently reconstructed stdout and stderr. Root performed 279 retained-evidence checks, including all process identities, complete bytes, five version-bound capture chunks, eight source pins and exact forward/reverse patch reconstruction. This review did not rerun Rust, the original JavaScript mathematical experiment, or a model.

The original actual bundle is blob 7a074283b64a17833cec83accabb00a2d539f58a, 2,607,936 bytes, SHA256 8138966fad47ed8ecc759aa8dae943ae0de59f8617a7b8dca5b14a47089eb787. ORIGINAL_ACTUAL.json preserves those exact UTF-8 bytes.

## Mathematical and operational contract

For integer Q32 preference axes P_L and P_R, the implementation preserves the original coefficient a=(4Q-P_L-P_R)/(256Q) before computing u=4ad. A forty-term positive Taylor enclosure and explicit tail bound produce Q48 bounds for exp(u). Rational conditional averaging precedes the nonlinear Mobius flow; the evaluator never rounds a conditional mean to Q32 before transport.

The profile admits at most 64 labelled equally weighted worlds, partitioned into at most 32 child groups per action. Child value intervals lie in [-4,0], service duration is an integer from zero to nine, and the declared deadline is at most eleven. Every eligible row must cover the same full conditional support. A strict interval winner is required; overlap or touch rejects instead of inventing a tie-breaking value.

Complete terminal cumulative fees are inside each continuation value. The parent does not subtract the same service fee a second time. Current preference axes, clock, cumulative cost, full law and continuation identity are part of the declared context. Costs cannot be removed as a cash translation through nonlinear differential utility.

The original owner remains responsible for its menu, resource accounting, pending phases, selected refinement and output ACKs. Selection works on an owner clone and commits only after the complete evaluation and original callback agree. A projected child clock/cost is not a completed service. The F32 integration test exercises an actual synthetic shared forward and a second selected refinement, then the original completion acknowledgements.

## Final-source review

The pre-gate to final-source delta has 45 hunks over six files and reconstructs in both directions. The baseline-to-final delta has ten hunks over eight files and also reconstructs in both directions.

The fix command recorded three fixes. The arithmetic change replaces a remainder test with is_multiple_of after the nonzero denominator guard. The owner change uses the equivalent short-circuit condition for separated candidates. The test removes a redundant clone at the final use of its context; the context is moved, not assumed to be Copy. Other changes are formatting, import order and expression-block formatting. Full exact deltas remain in the original bundle.

## Preserved failures and applicability

The first Bazel refresh reached its original deadline (exit 124). A bounded successor with two missing archives supplied to its private cache completed successfully. MODULE.bazel.lock remained byte-identical to baseline. The final dependency and BUILD-path diff is empty.

The first pre-test observer hit a 30-second full-worktree status timeout and exited 1, before compiler/test execution. Its explicit successor read the 26 known source/dependency paths and exact Git facts without repeating the full tree scan. That admission succeeded.

The initial contract unnecessarily listed Bazel refresh despite no dependency changes. The retained applicability successor corrects future gates: refresh only when Cargo.toml or Cargo.lock dependency changes require it. Earlier attempts remain visible and are not relabelled as required scientific work.

## Published code and remaining work

CODE_PUBLICATIONS.json records four normal non-force commits with 345, 496, 428 and 214 changed lines, each below the repository's 500-line limit. The last commit matches all eight qualified final files. Intermediate publication commits are not independent qualified builds.

PR 8828 remains the normal integration path. The previous head's required CI failed on inherited spelling diagnostics and a five-minute scope-checkout timeout. That failure is under separate repair; this local qualification does not assert that remote CI or protected-main integration passed.

The current law is declared input, not an authenticated learned population law. Structural units are not calibrated physical time or utility fees. The current owner adapter still needs cumulative accounting for rejected work and a contract that places actual evaluation fees before the corresponding NDU table is constructed. Natural encoder/checkpoint quality, decoder conditioning and completion, video capability, held-out joint outcomes, risk calibration and full HIA/GPU execution remain separate acceptance work.
