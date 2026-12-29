# Canonical provider original validity

This repair changes the actual Agentd ObjectiveStart provider boundary. It uses the earlier original AuthBus expiry and durable RunStart deadline to cancel a cooperative wait, preserves current trust/Fleet checks, and refuses a synchronous late result before the canonical runner. A dedicated error code travels through the existing control envelope and becomes a typed client error.

## Original behavior and retained failures

The original implementation already had a 2 second outer control/client timeout. With an earlier 1.2 second validity, pending provider work returned a generic transport timeout at about 2 seconds. The original synchronous late-success case was already rejected by the existing current-authentication check. This receipt does not claim an infinite hang or original admission of stale work.

The first durable fixture altered the deadline after the owner was bound. Its initial passing run is retained with that limitation. A subsequent full run exposed the mismatch through an explicit objective-digest assertion: 339 passed, 1 failed and 6 skipped. The repaired fixture fixes its deadline before source and owner initialization, then waits for that same original deadline to enter the target window.

With the valid fixtures, the exact original state.rs file was temporarily restored while the other 201 scoped files remained unchanged. All three entry regressions failed their typed-refusal assertions, including the repository's stock retries. The exact original file, source snapshots, failure output and repaired restoration are retained.

## Actual repaired entry results

The final full scoped Agentd run passed 341 tests and skipped 6 existing opt-in or subprocess-entry cases. The receipt lists every skip and reason. AuthBus expiry returned typed refusal at 1201 ms; the durable deadline at 1200 ms; the synchronous successful invocation returned after expiry and was refused at 1215 ms. These are observed durations, not hard real-time guarantees.

Each case checks unchanged signed request bytes, learning ledger, witness, publication journal and retained original decision. The refused run and original policy artifact remain absent. Retrying the original request never refreshes its validity. A fresh same-owner request succeeds in the AuthBus and late-return cases. The expired durable objective remains DeadlineExpired under a fresh request and does not reenter the provider.

Scoped just fix and standard just fmt completed after the final tests. Two unrelated automatic compaction closure rewrites were restored to their exact tested bytes. The complete post-test formatting patch is included. No Rust tests were run after fix/fmt.

## Source, tool and lock provenance

Ten deterministic source archives bind 202 files for each important test/build phase and the final formatted snapshot. The package includes the actual CLI builds, complete stdout/stderr and authoritative process status, JUnit, signed-request observations, failed edits, failed downloads and source commits. Every compressed artifact and decompressed payload has a SHA-256 binding.

The required Bazel lock refresh, exact command and result are recorded separately in FINAL_RECEIPT.json. Bootstrap recovery retained the original failed attempts, materialized sparse inputs at exact Git bytes and used a checksum-verified official Bazel 9 binary. An incomplete shared V8 contents cache was preserved; independent cache/output directories restored the missing file from the unchanged verified archive. No dependency or check was disabled.

## Claim boundary

This remains a controlled local canonical fixture with a mock Responses provider, explicit synthetic qualification and DENY_ALL authority. Ordinary default-provider installation, governed positive parameter adoption, independent real-user utility and durable selected-policy recovery remain open. The current commit closes the earlier-validity wait and typed refusal, not those broader learning goals.

The initial evidence commit omitted 165 Bazel-prefixed archives under the root bazel-* ignore rule. GIT_ARTIFACT_RETENTION.json retains that finding; the following evidence commit adds a receipt-local exception and verifies that all 478 manifest archives are tracked with their original bytes. Both evidence commits are required.
