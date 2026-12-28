# Provider budget v4 and the separate real run-mutex regression

## Candidate status

This is new source, not a recovery of the missing v3 patch. The original v3
identity JSON was recovered exactly from its complete recorded decoded JSON:
5,002 bytes, SHA256
`ea86d590c9f58708394df4f7ed094b32552ecccf038e433b4ce34418332c59c7`.
The 45,881-byte v3 raw patch with SHA256 `bf964a4c...` was last recorded on
ROG, which is currently offline. Its complete bytes were not available locally,
and its present remote availability has not been rechecked. Matching six
individual source components does not establish recovery of that whole patch.

The frozen v4 core is `provider-budget-v4-core.patch`, 45,036 bytes, SHA256
`7f05b5fa6a9837eff34b074c3b45e82033fc7b633e908c788ae1df5cdd1b5a45`.
Its immutable source is in `../provider-budget-v4`; its identity is
`SOURCE_IDENTITY_V4_CORE.json`. `ROOT_SOURCE_REVIEW.json` records the parent's
independent source review and its limits. The subsequent lock-regression source
is isolated in `../provider-budget-v4-lock`. Neither the frozen core nor the
17-file predecessor was changed by this increment.

The predecessor is the exact 3bb candidate, SHA256
`3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c`,
over repository commit `9f1ae4287ce04762858634d5551618aa94c6cfb4`. The source
copy first verified 177 selected working files against that commit's Git blob
IDs, then overlaid all 17 verified predecessor files. It is a small source copy,
not a complete build workspace. No other task's checkout was modified.

**No v4 Rust compilation, nextest execution, Clippy run, mutation execution, or
`just fmt` run has occurred.** This executor has no Rust or just tools, and the
ROG tunnel is offline. Static applicability and source-body checks are not a
passing Rust gate. The architecture agent owns the serial standard gate.

## Frozen artifact chain

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| `provider-budget-v4-core.patch` | 45,036 | `7f05b5fa6a9837eff34b074c3b45e82033fc7b633e908c788ae1df5cdd1b5a45` |
| `provider-budget-v4-lock-regression.patch` | 47,668 | `5b1591416115d46f857ffbcffb2f3ec56808774ac47e9d708faa08e766c6b97c` |
| `provider-budget-v4-combined-from-3bb.patch` | 89,255 | `e324ecbbbcdaa1f858e8b51f4fbd0e60a731394cef589da0d01b4f2afb71c7e0` |
| `SOURCE_IDENTITY_V4_CORE.json` | 5,015 | `f22f5079fa2901fb78b6e9587cf1175d3f0ce4b1a9f048dde50332e33ef2c31d` |
| `SOURCE_IDENTITY_V4_LOCK.json` | 6,926 | `213451dfc2ce3acca7940036ed8f56239e2a169e776beabbead18396fd4034cf` |
| `SOURCE_IDENTITY_V4_COMBINED.json` | 6,045 | `14cb2c8273d0cf2aaf1a73eb36121a554d87318bf0d8fe3b611f6917fd34aef0` |

The separate increment changes nine files. The combined patch changes seventeen
files relative to the 3bb predecessor. These are alternatives: apply core then
lock increment, or apply the combined patch once. Do not apply both forms. A
standalone Git index confirmed forward and reverse applicability and the same
final selected-source tree `83d50f01e9c149442e22b26303b9b5f0e3d4caeb`.
Every changed source file matched that resulting index. This is a source tree
identity for the selected small copy, not the full repository's tree ID.

## Core behavior and its boundaries

One non-clone permit and one original monotonic start travel through provider
execution, seven-owner preparation, signed evaluator/current-owner file reads,
and final snapshot-currentness reads. Those synchronous owner reads run inside
bounded blocking work. The worker owns the permit during real computation,
including when its caller times out or is dropped. A successful join is checked
again against the original deadline because a ready value can race its timer.

The provider receives owned copies of the exact admitted Objective material and
the original shared Prompt owner. Its public borrowed trait is unchanged. A
returned `total_micros` narrows the original start; it does not start a new
budget. Before that return the total is unknown, so only the authenticated
Objective/AuthBus deadline caps and the four-slot pool apply. A late result
cannot retroactively erase computation already performed.

Prepared stores its real monotonic deadline. State checks it after obtaining
the run mutex and again before context attachment. The runtime millisecond
deadline is rounded down within the budget's wall-clock cap. Running blocking
work cannot be forcibly stopped by aborting its waiter. The run mutex remains
synchronous: this patch rejects late admission rather than promising a hard
response-time bound. A policy Decision committed before later failure is
retained. A run started before an attachment failure is not atomically rolled
back by these checks.

There is no default production canonical provider, new authority, fabricated
production Ready result, model evidence, quality score, dependency change, or
altered ignored-test attribute in this work.

## Separate regression: real Ready, blocked acquisition, committed receipt

The new required test is:

```text
authbus_dispatch::tests::objective_input_tests::canonical_input::admission_deadline::real_ready_admission_waiting_for_runs_lock_rejects_expiry_and_retains_policy_receipt
```

The test follows these actual boundaries:

1. The existing signed control/AuthBus/WAL fixture admits and publishes an
   Objective. The observation provider deliberately returns NOT_READY. The test
   checks the captured record and publication against the real input owner.
2. The existing seven-owner fixture is parameterized with those exact Objective
   inputs, run ID, generation, and authority epoch. Actual compilation, NDU,
   neural state, Prompt optimization, intuition, context compilation, and signed
   independent-evaluation paths produce Ready. No Prepared value is constructed
   by the new test. The fixture's original defaults remain unchanged for all
   previous tests.
3. Separate generator/evaluator/observer test keys and a signed trust
   distribution create real policy qualification. The test host has the exact
   selected profile pins. A generator signs the actual prepared Decision
   payload. Setup does not append a Decision.
4. The same private post-preparation method called by production authenticates
   that policy and commits through the actual durable ledger and witness.
   While the test holds the actual state `runs` mutex, a cfg(test) observer
   records a real `try_lock` returning `WouldBlock`, the Prepared's unmodified
   saved deadline, and a clone of that already-committed receipt.
5. The test verifies acquisition was blocked while the deadline was still live,
   waits until after that same deadline, checks the worker is still pending,
   and releases the real guard. The failure must be the exact post-lock
   `TimedOut` protocol error with the complete original policy receipt. The
   actual coordinator must contain no run, and durable learning records must
   still equal the committed pre-release snapshot.

The held standard-library mutex guard is intentionally retained across the
test's waits; a narrowly scoped test-only Clippy allowance documents that fact.
It drops on assertion unwind as well as on normal release. Observing the wait
has a five-second timeout, observing completion after release has a three-second
timeout, and the actual preparation budget is ten seconds. The observer cannot
replace a deadline, weaken an owner check, invent a receipt, or make a busy lock
succeed. It observes a rejected acquisition attempt; it does not inspect an
operating-system thread's futex state or promise scheduler fairness.

The old receipt-converter test and direct expired-Prepared check remain useful
unit checks; neither is counted as this real mutex regression. The new test
tests the actual post-preparation state phase, not a fully installed production
invocation provider. Its credential/model/metric inputs are explicitly test
fixtures, not production readiness evidence. Receipt preservation is checked
on the in-process result and actual ledger, not claimed for an untested wire
serialization path.

## Mechanical production extraction

`ADMISSION_EXTRACTION.json` and `ADMISSION_BODY_BEFORE.txt` retain the exact
pre-extraction body. The new method's production body, after removing the sole
cfg(test) observation statement, is byte-for-byte equal: 5,517 bytes, SHA256
`b91b76815c6efd8e837b9f4b27caa97508ab8bafeb201ce593d6fe7bfe702e35`.
`start_canonical_intelligence` still calls this method after the actual runner.

| Original value | New private method argument |
| --- | --- |
| Authenticated durable `record` | The same borrowed record |
| `intuition_product` | The same owned product invocation |
| `intuition_request` | The same request copied before preparation |
| `episode_id` | The same original request run ID |
| `run_snapshot_digest` | The same original canonical snapshot digest |
| `outcome` | The actual runner outcome, moved without substitution |

The freshness calls, authentication call, receipt-preserving closure, run start,
context attach, error mapping, and final conversion retain their original order
and bytes. The method is scoped to `state`; no public production admission API
was introduced. There is no Rust AST/typecheck claim while tools are absent.

## Required verification before attribution

The core identity lists six new tests and two enhanced tests that must appear
and execute. The new lock regression above must also execute without being
ignored or skipped. Apply the frozen predecessor, core patch, then independent
lock increment in that order, and verify the respective file hashes. Use the
repository's standard package test/fix/fmt flow with unchanged manifests and
lockfiles. If fix/fmt changes bytes, retain both tested and final source
identities and review the difference. A test result may only be attributed to
the actual source that was executed.

Deleting the post-lock `require_live_budget` would make this test encounter the
later wall-clock rejection rather than the required typed `TimedOut` branch;
the exact error assertion distinguishes those paths. This is a source-level
causality argument, not a claim that a mutation run has been executed.
