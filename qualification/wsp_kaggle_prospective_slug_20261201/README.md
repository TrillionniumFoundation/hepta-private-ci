# Prospective Kaggle targetless title correction

## Observed problem and change

The original generator normalizes and trims a request ID before truncating it to 18 characters. Truncation can leave a trailing hyphen. Appending the nonce separator then creates a double hyphen. The retained original provider acknowledgement established that the provider collapsed the repeated hyphen; strict notebook-reference binding correctly left that request UNKNOWN.

The prospective generator trims a trailing separator after truncation and persists `notebook_ref_generation=canonical-truncated-stem-v2`. A missing generation tag reproduces the original generator exactly. The strict response-reference checker is unchanged. Existing UNKNOWN requests are not rewritten, renamed, retried, or automatically reconciled.

The generation tag is used by submission preflight and the existing exact-target reservation-absence observer. Unexpected generation tags, malformed original nonces, and contradictory tagged references are refused.

## Completed focused verification

One frozen offline process ran all four controls successfully. It uses the complete original and revised adapters, the actual unchanged installed dependencies, and the real filesystem Ledger. Only the provider transport is manufactured. Socket creation is blocked throughout the controls.

1. A boundary-truncated title reproduces the observed normalization and the new request receives ACCEPTED.
2. The original adapter reproduces UNKNOWN. Opening that same ledger with the new adapter preserves all 8 files byte for byte, performs no second submission and refuses retirement of the retained acknowledgement.
3. A new lost-acknowledgement request remains UNKNOWN; typed missing status/get plus the complete owned inventory observe its exact canonical target without mutating its ledger.
4. A different acknowledgement reference remains UNKNOWN. Unknown generation, incomplete nonce, and contradictory tagged reference remain refused.

The result is `2903` UTF-8 bytes; complete logs and the source-pinned protocol are included. Waited child CPU was 0.166684 seconds, observer CPU 0.017671158000000003 seconds, and observed wall time 0.1937576660002378 seconds. Observer and child costs are disjoint; inner test-body cost is nested and is not added again. Final write and interpreter tail are not included in the inner receipt.

## Scope and reproduction

No provider calls, real-account reads, private model access, or execution of the fixture notebook source occurred. No installed release or historical production ledger was changed. These controls do not qualify the entire Runtime release and do not assert that arbitrary provider renaming is supported.

The exact original/dependency files are included for review. `run_once.py` creates a single exclusive evidence directory and refuses reuse. The existing evidence is the completed run; do not remove it to replay under the same identity. The offline command was:

```sh
python3 -B run_once.py 6cc4d4780f709d46057e1c73d57e07fa845d149fb5c8b568795e38d984055291
```

Applying this patch to a future isolated adapter release requires the same original and dependency SHA-256 identities from `PROTOCOL.json`. Exact original acknowledgement recovery is a separate operation and must retain the original request identity.
