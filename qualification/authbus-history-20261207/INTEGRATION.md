# AuthBus history integration, 2026-12-07

This directory records the complete disposition of two original AuthBus tips:
`31c655ad612631b190f68bf09394c9280a8953a9` and
`535e398dde62be63cbbd3363564b2b6fd0f955ec`.
The integration commit keeps both tips as original parents after the reviewed
code forward ports in carrier ancestor `558581e34f38978cbfbb927dc55c56cb044306db`.

## Whole-tip disposition

The original tips contain 52 and 47 changed-path occurrences respectively:
99 occurrences across 76 distinct paths. Every occurrence, including manifests,
lockfiles, workflows, scripts, documentation and diagnostics, has an explicit
disposition in `HISTORICAL_DISPOSITION.json`:

- 37 occurrences are forward ported into the current implementation.
- 17 occurrences are superseded by the individually mapped current contracts.
- 45 occurrences retain their exact original bytes and executable modes under
  `<source-head>/source/<original-path>` in this directory.

The original history retains every source object, including superseded code.
The 45 relocated files add no active workflow, package manifest or Bazel BUILD
entrypoint. Historical scripts and encoded generator payloads are data here;
the integration did not execute them. This is a per-path resolution, not a
blanket preference for one side of a merge.

## Closure of the historical repository-source blockers

The historical ledger is retained byte for byte. Its statements about pending
work and earlier failures describe the earlier observation. The following later
evidence resolves its three remaining repository-source obligations:

| Historical obligation | Current implementation and actual qualification |
| --- | --- |
| AUTH-C04/C08 maintenance successor | Signed, bounded maintenance is owned by Agentd RuntimeTasks, with cancellation, generation fencing, durable receipt freshness, readiness and metrics. All original tests and the maintenance successor cases passed in the full seven-package run. |
| AUTH-C09 private descriptor opening | All three readers use nonblocking, nofollow descriptor-bound opens and identity/size/mode checks. Nine actual regressions cover FIFO substitution, new inode/symlink substitution, and hardlink/mode/size drift across the three readers. |
| Historical fcntl link contracts | Current process-lifetime flock remains in place. The actual `owner_lock::tests::symlink_owner_lock_is_rejected_without_touching_its_target` and `hardlinked_owner_lock_is_rejected_without_touching_its_target` cases passed, supplementing the existing dentry and independent-process coverage. |

The complete selected scope was agent-protocol, agentd, authbus, bao-adapter,
evidence, learning-ledger and authbus-p1-3-qualification. The original 838
selected cases and all 12 original ignored identities were retained. The final
run selected 862 cases: all 862 passed on the first attempt, with zero final
failures and zero flaky passes. It completed naturally with exit code 0.

The prior 851-case run failed one fixture. That result remains a failure in the
historical ledger. The earlier generator diagnostics and their failed gates also
remain historical failures; later results do not rewrite them.

## Exact source and evidence bindings

- Native qualification job: `desktop/1a2526cf1ad-e37d-19777`.
- JUnit run UUID: `120eb905-f9b9-4c92-945d-3ca282aaae59`.
- JUnit SHA-256: `42b335111d36e5bb30278a764d538e91b6e2180ee54dce8cc146dee2c8381bd5`.
- Tested native source tree: `e42db8fe7a336db4913eb7a77610abca1f4c3f26`.
- Final native source tree after scoped fix and formatting:
  `17e7d19989338cbcf4b51552e0483c7865167d5f`.
- Final 18-path payload SHA-256:
  `f093bb4f8d5be7ecd9750588b36615638d60d00538664f75dd72c3954241f033`.
- Root proof of exact 18-path integration into the current carrier:
  `442caa57a2891702e9c60d22b5cf3e5e93a5ec45d331004a77e6961f7566e63c`.
- Historical disposition SHA-256:
  `c4c55d4e6616851206fdefe1f59827e6d0e62db2773d8fc40aa88a7f33d0a3da`.
- Original all-99 source archive SHA-256:
  `05d23f4c07b70e5fc05affd88258266806ff446758ec33613e17608d5a66cf94`.
- Independent root integrity proof SHA-256:
  `8ac1e989766b372578a4d2821928ab6f7924d6ec6f2302fa77f8e11beac38217`.

The scoped fix and final formatting both exited 0. The entire finalizer delta
was reviewed: one equivalent inherent-method predicate rewrite and mechanical
formatting changes. Tests were not rerun after these finalizers. Existing
warnings were retained and were not suppressed to claim a warning-free run.

## Qualification boundary

This evidence qualifies the recorded seven-package source, with the exact
reviewed 18-path result integrated into the current carrier. It does not label
the complete combined workspace, remote RBE, codex-state unit tests, or the
separate permission/bootstrap and WAL successor as passed. Those have their
own source-bound qualification gates. KMS, external providers, production
staging and power-loss behavior remain outside the claims made here.
