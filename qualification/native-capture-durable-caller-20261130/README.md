# Durable native terminal capture and bounded Observer query

Canonical parent: `45ca5dfb5bf44239a00b2078c8f05df5332578b8` (#7597), following the journal core (#7587) and original Capture (#7569).

## Behavior

The concrete optional public driver path takes the existing trusted learning runtime, original Decision, current source policy and a protected Unix Observer endpoint. It contains no private key or trust-root constructor. It calls the existing physical driver, checks its exact persisted terminal correlation, obtains the original owner's preparation, and syncs a complete capture-attempt request before the first Observer Submit. The complete returned signed intent is synced before the existing sole learning owner receives Commit. The original physical output remains unchanged.

Submit carries the exact journaled body. Cold reconciliation uses Query for the same attempt and a read-only exact historical Outcome lookup. It never repeats the physical teacher task, resubmits an Observer task, retries an append, creates a signature, or renews source permission. The endpoint validates a protected absolute path, owner-only socket, filesystem identity before and after exchange, bounded frames and one caller deadline of at most 30 seconds. Cancellation and transport loss retain accurate pending or stored-intent states. Journal failure has its own uncertain status.

The original optional interface stays available. Missing durable configuration returns a typed ConfigurationMissing result. A physical terminal is not an independently measured usefulness label: the qualification Observer deliberately returns censored None, which remains None.

## Historical evidence boundary

KnownCommit is produced only by the live original Capture Commit response, with acknowledged and committed-unacknowledged recovery states retained.

HistoricalOutcomeReceipt proves only the exact Outcome append and witness state. Its original signed support binds the full capture payload, so a different capture cannot be substituted. However, ordinary ledger history does not store the separate capture relation or prove that CommitNativeTerminal admitted it. The historical result is deliberately a separate variant and cannot stand in for current training permission or verified historical Capture admission. The journal is not an authority.

A real regression first appends the exact Outcome through the existing generic owner path, corrupts the separate relation signature, verifies that the existing signature verifier rejects it, and then cold-queries the journal. The result remains HistoricalOutcomeReceipt, not KnownCommit. No append or teacher execution is repeated. Persisted owner proof of the full Capture admission remains open.

## Actual validation and identities

- Original combined checkpoint 67ef9c204d38756bea7f384479316aad8a0c9d9c: seven selected Capture unit tests and two public driver integration cases passed. Both packages / all targets passed strict await and unused-import Clippy. Scoped fix changed no production bytes; explicit formatter covered all twelve new/changed paths.
- New history-scope checkpoint bf6fa27c7947d7da25666186a6d475d391e2eb36: the two actual integration targets passed all three cases, zero skips. All fifteen source identities stayed unchanged during that gate.
- The new scoped just fix on both packages / all targets also passed strict await and unused-import checks, exit 0 in 30.33 seconds; owned source bytes did not change. Three unrelated pre-existing suggestions were recorded and restored.
- Explicit just fmt --base 2e7ca740d1098bb2355ecadf4d967d4a397d75e6 exited 0. Only the new test was formatted. The final local checkpoint is e525aae0e95c80c21bbf6833c99f8c47e628bccb. No tests were rerun merely after formatting.
- The five owner/wire and three journal core sources are unchanged. The journal core's earlier 61 passed / one existing ignored test is inherited evidence, not a new execution.
- Public driver tests used the earlier exact Capture CLI (SHA256 26f3fd7c2da24fb6a0f6eae35e37bc1c5e8549f96601e91e0b51a10a2b358dcc). They did not freshly rebuild the CLI for this epoch. A unified current-main build and fresh CLI remain a separate gate.
- Tests reopen the journal and caller, and stop/reopen the independent fixture endpoint. They do not claim that the whole Agentd process was killed and recovered.
- This Linux qualification uses explicit test keys and synthetic tasks. It is not real-user consent, usefulness gain, cross-user foundation-model training, or FinalUse. Native Bazel / other platforms have not been executed for this exact source here.

## Reviewable change size

Seven source paths add 1,515 lines and remove one: 888 production additions / one removal, plus 627 fixture and test lines. Production consists of a 127-line versioned transport, 227-line concrete bounded Unix endpoint, 513-line complete durable caller lifecycle, and 21 integration lines. The 513-line lifecycle keeps live submission and read-only recovery side by side; the small excess over the usual module target avoids introducing an unused intermediate API. Splitting the endpoint from its only actual durable caller would leave a public, unexercised transport layer. The owner/wire and journal storage prerequisites are already separate reviewable PRs. Negative controls remain in this layer.

No Rust dependencies, feature flags, lockfile, trust policy, production timeout, reward, or ledger identity semantics change.

## Evidence

EVIDENCE_MEMBERS.json identifies every raw byte in the local history-scope archive. Raw compiler and test output is compressed without editing. The archive includes the failed or unrelated fix suggestions, the complete final finishing patches, and exact source identities.

Earlier 26-record combined context is inherited unchanged at:
[caller-context-evidence.tar.gz](../native-capture-wire-owner-20261130/caller-context-evidence.tar.gz), with its [member index](../native-capture-wire-owner-20261130/EVIDENCE_MEMBERS.json).
Its SHA256 is 1cf382eca5f0eabd600de9ab9d128334bf18158f15f5b1b0f78fabf3c895671b.

The publication uses API-created commit metadata and this exact source content. It does not claim that the API commit itself was the local tested Git commit.
