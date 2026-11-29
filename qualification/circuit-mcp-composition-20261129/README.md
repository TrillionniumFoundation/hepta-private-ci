# Circuit and request-local MCP repair composition

The original Circuit failure-observation head passed the complete Cell engineering discovery (370 tests), while its unchanged global blocking workflow failed. Two failing MCP targets still use the inherited SSE error-erasure implementation and a redirected-discovery URL assertion. This composition brings the already reviewed request-local MCP repair into the Circuit branch.

## Exact composition

- First parent: `220deeb3a8126f775ee04e777d219b60b0f4994a` (#7331).
- Second parent: `dee6b95562226ffd7a5d7d1ef7671130193f9535` (#7269).
- Common ancestor: `c076d74a013a9be0b969fd42c3932fdcee74e3f0`.
- The first side changes 35 paths and the second side changes 29 paths relative to that ancestor. Their path intersection is empty.
- Combined source tree before this observation directory: `482e5475e185adc7fe39c35ae903ca4f1342ac38`.
- Reversing exactly the seven tree edits recorded in COMPOSITION.json reconstructs first-parent tree `ef8e4b55a1d6e198831a7fc130705f74390c0840` byte for byte.

Both parents' complete source and retained evidence remain present. No source file is edited beyond the original parents. This merge adds only the composition and original-failure observations. Permissions, body bounds, redirect/issuer rules, dependency pins, assertions and CI workflows retain their original behavior.

## Existing engineering evidence

The original Cell job 141234346806 in run 46227045933 passed 370 methods, including all eight new failure-observation controls. The original source-bound MCP job 141006352244 in run 46153944257 passed its five existing suites: 9 + 3 + 12 + 19 + 3 = 46 controls, zero skipped. The earlier GNU job 141007507220 freshly passed the four-case SSE integration target; its rmcp unit target was cached. These observations retain their original source identities and are not represented as execution of this combined tree.

The new combined head must run the unchanged original workflows. No local native or hosted result is claimed for this composition before that execution completes.

## Original blocking failure observations

Run 46227063912 belongs to #7331 head 220deeb. Its Rust, SDK and workflow subtrees are identical to its parent e38ad835. FAILURE_SUMMARY.json identifies all nine failed jobs. ORIGINAL_LOG_INDEX.json binds eight complete tool-decoded logs, with exact UTF-8 and compressed SHA-256 values. The large macOS ARM log is split into two bounded binary parts; concatenate the indexed parts before decompression. The index retains full-byte checksums.

The cargo-deny job reached the original cargo-deny action and failed. Both attempts to obtain its raw log returned the connector error Transport closed. That tool error is not the native cargo-deny diagnostic, and no cause is inferred from it.

## Remaining independent failures

- Official SDK OAuth scenarios still require the trusted authorization-origin fixture and constrained proxy integration. A policy refusal cannot be counted as a successful protocol rejection.
- Legacy Windows write execution still refuses an unqualified parent FILE_DELETE_CHILD bypass. The existing native MIC experiment retains a stale-label counterexample; this composition does not qualify that backend or remove the refusal.
- The Intel Matrix restart test reports Initialization; the ARM zsh approval test reports completion without the expected prompt. Their complete original observations remain in the logs and require separate diagnosis.
- Cargo-deny and the complete global blocking workflow remain required.

This is an engineering integration candidate, not activation, FinalUse, PoUW credit, a real-user learning result, or evidence that all project blockers are closed.
