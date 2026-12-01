# Actual qualification-history admission and performance gate

This record accompanies PR #7746. It preserves an unchanged-source baseline, a sparse-materialization setup failure, the successful whole native package run, source identities, the precise operator scheduling delta, formatter output, and raw logs.

## Sources and results

| Item | Actual identity / result |
| --- | --- |
| Original baseline source | b738c187016371a60165fdf82ca2a57112f5082a |
| Original accepted job | 1a22f300d5b-4d5a-28a |
| Original selected method | claim_query_rejects_more_than_512_references |
| Original method result | 1 passed; 122 unrelated methods filtered |
| Original method time | 57.091 seconds |
| Original build plus test | 309.3053132039495 seconds |
| Candidate tested source | 68a97e98ba5dad497f8d3efa4b2e20bed2a2a20b |
| Candidate accepted job | 1a22f3a4558-4d5a-2ca |
| Candidate native package | 123 executed and passed; 1 standalone helper skipped |
| Candidate whole test execution | 95.004 seconds |
| Candidate 513 method time | 48.375 seconds |
| Candidate build plus test | 106.43704090011306 seconds |
| Candidate scoped fix | 116.77698085992597 seconds |
| Candidate whole gate | 223.7277464759536 seconds |
| Final formatted source | 85e574c69c51d64324cda2b6987199d68ebb3204 |

The standalone ignored item is the preexisting authbus_outbox_tests::crash_delivery_child. The passing actual_process_crash_after_send_before_ack_redelivers_same_id method invokes it explicitly with --ignored and requires exit 73, then checks actual durable redelivery. It must not be run alone without its environment, and it is not an omitted history-control test.

The original package contained 123 methods including that helper; the candidate adds one real live-history/replay method, deletes none, and contains 124 including that helper.

## Exact commands and scheduling

Original source:

```text
just test --locked -p codex-hepta-evidence --lib -E "test(claim_query_rejects_more_than_512_references)" --retries 0
```

Candidate source:

```text
just test --locked -p codex-hepta-evidence --retries 0 --test-threads 1
just fix -p codex-hepta-evidence --locked
just fmt --base b738c187016371a60165fdf82ca2a57112f5082a
git diff --check
```

All candidate commands exited 0. The operator copied the exact repository CI runner and changed only its test scheduling by appending --test-threads 1, so the boundary method ran alone as in the isolated baseline. OPERATOR_POLICY.json and OPERATOR_RUNNER.py retain both source hashes and the complete actual code. Native tests, assertions, limits, workspace dependencies and lockfile remained original.

This single same-host observation is approximately a 15.3% wall-time reduction for the boundary method. The host was shared and its load was not controlled; no universal speedup, total CPU reduction, asymptotic improvement or ARM timeout resolution is inferred. The candidate includes an extra successful query of the first 512 actual references.

The separate Actions workflow uses ordinary full-package scheduling on Ubuntu and macOS ARM. Its results are independent of this serial operator gate and must be reported under their own exact source. The original full ARM Bazel 300-second limit remains unchanged.

## Integrity semantics preserved

Every new append still loads the complete original bounded non-IndependentDecision candidate set and checks each selected row's canonical JSON, payload/envelope hash and projected columns. The original 8192 capacity error remains. Only an IndependentDecision that consumes the evidence-set digest builds the complete sorted reference serialization and hash; ordinary receipt and revocation paths avoid this previously discarded work.

Authentication, exact receipt retry, lineage checks, replay advancement and insert transaction ordering are unchanged. That original bounded candidate set remains scanned on each new append. The existing exact idempotent-retry early return is unchanged; neither this optimization nor this record claims to scan every claim class or every retry.

The boundary method still performs 513 real signed durable appends. After the first 512 it requires exact successful retrieval of every expected ID; after the 513th it requires the explicit over-512 error.

The added live-history method appends and warms actual history, corrupts an older payload through the same controlled trigger-removal technique as the existing corruption/reopen test, and requires a new ordinary append to reject. It then restores the exact canonical bytes and retries the identical signed message and sequence successfully. This verifies both continuing live corruption rejection and rollback of replay/receipt effects.

## Failures and formatter delta

Accepted job 1a22f377e8c-4d5a-2b5 stopped before any test because the sparse checkout lacked the new original qualification runner path. Its complete stdout/stderr and 0-test result are retained in MATERIALIZATION_ATTEMPT1.json. The correct repository directory was then materialized without a substitute runner or dependency stub.

The production qualification.rs was byte-identical before and after fix/fmt. Only the new test's actual rustfmt output changed, published as Git blob c08f223f4371f989898ba5f8ee6ae0d7de5f71cb. No test ran after formatting.

## Raw evidence

[ EVIDENCE_HISTORY_GATE.tar.xz ](EVIDENCE_HISTORY_GATE.tar.xz) is the actual 29-member archive produced from retained execution files by accepted operator job 1a22f46100f-4d5a-2e9.

- Bytes: **38500**
- SHA256: **22d5b0e325177af79540a1ea3e581dd6c8cb1b74801e45c0131fed3b615625cf**
- Git blob: **4916f6a2fbbc31c153f98a8838d736349b13d099**
- Original baseline raw log: 45158 bytes, SHA256 **8651c5e690f0a6618c80f94475c45ce9d898247db5f85af38eea505e17e998b2**
- Candidate raw test log: 51865 bytes, SHA256 **4c053238507b48651fb3317e0f911fd2e484ac517afb19d33c5874a60faefae1**

The complete archive was retrieved and its measured Git blob matched GitHub's binary blob. It includes no build target. The complete original ARM retry failure and flaky target log is independently retained in PR #7752.
