# Artifact lifecycle producer binding qualification

Base: `67303c23bf170fc0d9193865455efd0d262e9e1b` (main source snapshot).

## Observed defect

`ArtifactLifecycleJournalV2::append` accepted a new `producer_id` for every event without binding it to the artifact's earlier origin. After producer A trained an artifact, a caller could declare B as its producer and pass A as evaluator. The anti-self-evaluation comparison used B, so the journal accepted A's self-evaluation. Separately, a snapshot with its later record's producer changed recovered successfully with the original event and chain digests: producer metadata is outside those digests.

Two executable regressions failed against the original production source. The independent origin/credential control passed. No payment or ordinary production exploit is claimed: the verified selector independently compares against its manifest producer, and this qualification exercises the journal contract.

## Change and compatibility

Record an artifact's producer only after its first append passes all checks. Reject a different producer on later appends, including the append-based snapshot recovery path. Failed appends leave the journal unchanged. The map is reconstructed from existing records; no durable record, event digest, chain digest or snapshot wire encoding changes.

Origin is historical provenance. Credential expiry, credential/epoch/role rotation and different producers of different artifacts remain supported. The final positive regression evaluates with one credential, advances the same actor to a shadow role under a different credential and epoch, replays the exact event under the existing current-head contract, then restores the full snapshot after credential expiry. Existing valid snapshots with consistent origin remain valid; previously accepted producer drift now fails closed.

The change does not authenticate the first declaration. The host remains responsible for authentic producer and actor evidence. It grants no new selection, adoption or payment authority.

## Native evidence

| Run | Result |
| --- | --- |
| Original main with the three initial regressions | 1 passed, 2 failed; 123 filtered or ignored; zero retries |
| Candidate whole `codex-hepta-learning-artifacts` crate | 125 passed, 0 failed; 1 existing ignored process-worker test; zero retries |
| Scoped Clippy including tests, `-D warnings` | passed after removing one redundant test-only clone |
| Original `just fmt`, `just fmt --check`, `git diff --check` | passed |

The crate's existing kill/reopen parent tests passed; their helper process test is intentionally ignored in ordinary test enumeration. The new production code is byte-identical to the final tested production source. Final test source differs from its executed source by rustfmt layout and removal of one unused clone of an event value. The exact executed bytes, final difference and failed/fixed Clippy logs are archived. Per `AGENTS.md`, tests were not rerun after final formatting; normal CI must validate the published head.

Rust/Cargo/Clippy/rustfmt 1.96.0, `just` 1.59.0 and nextest 0.9.152 were used. The full workspace's offline resolution is blocked by an unrelated unavailable dependency (`gix-imara-diff`, captured by the neighboring population-identity qualification). This run uses an isolated two-crate source projection: `hepta-types` and `hepta-learning-artifacts`, with original crate source/manifests, original `just test`/nextest wrapper, both original vendored `curve25519-dalek` and `getrandom` patches, and only workspace membership/unrelated patches reduced. All **41 resolved package identities and checksums match the original lock**. Source hashes and the projected manifest/lock are archived.

The scoped nextest config preserves the applicable 30-second/two-period watchdog and local profile, excluding overrides naming absent unrelated workspace packages; commands explicitly use `--retries 0`. An initial projection omitted the `getrandom` vendor patch and used the registry copy. Those early results are retained but are not the acceptance run: both baseline and candidate were rerun after the patch was restored. The matched baseline predates the stronger positive credential-rotation control; the two negative regression assertions are unchanged. Vendored `curve25519-dalek` emits 27 pre-existing unnecessary-unsafe warnings; the changed crate passes the strict scoped lint check.

## Evidence package and reproduction

`lifecycle-producer-execution.tar.gz` contains command receipts, baseline failures, candidate results, executed source, final formatting/lint difference, dependency/source manifests, projected build inputs and a SHA-256 manifest of archive members. `OBSERVATION.json` pins the archive's exact digest. This is a compact run record, not a replacement for the source tests.

On a fully provisioned checkout, use the repository's normal runner:

```sh
just test -p codex-hepta-learning-artifacts --retries 0
just clippy -p codex-hepta-learning-artifacts -- -D warnings
just fmt
just fmt --check
```

For the defect baseline, keep the new sibling test file/module declaration and restore only production `lifecycle_journal.rs` to the pinned base. Both origin-drift negative tests should fail. Do not treat this scoped Linux run as full-workspace, Bazel, cross-platform or hosted CI acceptance, or as evidence of trained Cell transfer, useful-work rewards or foundation-model capability.
