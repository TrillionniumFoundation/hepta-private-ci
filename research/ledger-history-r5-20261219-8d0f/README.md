# Exact historical credit readback (R5)

This Hepta change makes already-admitted Decision, Outcome and CreditBatch facts readable through the existing validated ledger owner, even after the original allocator credential has expired. It adds a read-only recovery interface; current write admission, witness acknowledgement, model execution, FinalUse and payment remain separate.

The original five-file native candidate against `45f4d808197b04a6a68ba4b2ac3d6f0c80944573` reconstructs source-only tree `7213e427549979c05d51b0883f1b094474cf69a5`. This public revision reconstructs source-only tree `2e908594414525fbbada782c5802686fdb139a00`: four Rust files remain byte-identical to that run, while the original publication Clippy command removed one unnecessary `.clone()` in the fifth file's test code. All production source bytes and assertions are unchanged. The original 234-case result belongs to the earlier tree; the changed case has its own actual targeted result below. The adjacent research records add no runtime behavior. This is a small coherent recovery increment: 749 added and 1 removed Rust lines, with seven behavior controls included in that count. It reuses the existing two crates and owner rather than introducing a competing ledger or clock.

## Behavior and authority boundary

`LedgerWriter::historical_credit_batch_receipt` finds the requested admitted batch and matches the original predecessor, canonical conserved allocation, principal and complete signed evidence commitment. Its canonical calculation shares the existing write path's pure structure/value helper. The write entry still invokes `allocator.validate(now)` before that helper; the history API does not invent an earlier current time or restore an expired credential.

`read_outcome_credit_history_v1` accepts a validated `LedgerWriter` and a complete `OutcomeCreditHistoryRequestV1`. The caller must retain the original Decision, Decision predecessor and signed evidence, plus the complete original `OutcomeCreditClosureRequestV2`. It verifies the Decision/Outcome lineage and exact requested CreditBatch ordering through the same owner and witness frontier. It returns `AuthorityPosture::DENY_ALL` in every successful history result.

| Result | Narrow observation |
| --- | --- |
| `DecisionAbsentRemainderUnknown` | This validated owner did not find the named original Decision. Other events and external effects remain unknown. |
| `OutcomeAbsentCreditUnknown` | The original Decision matches; the named Outcome was not observed. Credit absence is not established. |
| `OutcomeFoundRequestedCreditAbsent` | The exact Outcome exists, but the requested batch ID was not found. Another lawful batch for the same Outcome may already exist. |
| `OutcomeAndCredit` | The exact original events, bindings and order match; each original historical receipt retains its witness acknowledgement state. |
| Error | A conflict, poisoned owner, changed witness or unreadable state is not converted into absence or permission to retry. |

A durable credit record that was not acknowledged by its witness remains `LedgerCommittedUnacknowledged` after cold recovery. Reading it neither advances the witness nor appends a record. The implementation does not authorize another credit, refund, model training, reward or task execution.

## Original native evidence and retained failures

The repository is public. Its name, `hepta-private-ci`, does not imply private visibility. A preparation attempt that required a private repository actually refused to proceed when both the normal GitHub CLI and an independent API read reported `private=false`; that event stopped before Git initialization, fetch, index or ref writes. That refusal and the earlier private staging proposal remain owner-retained history. This is an explicitly new public representation with a narrower evidence payload.

The original native record archive is retained privately by the owner: 105 members, 1,325,944 bytes, SHA-256 `65859052c97c0395277eafe4d7dccd70997ca65a116a32e27e1d458b9dd126f7`. Its original source-selection failures, full canonical Git roster, source inventories, formatting commands, five tested sources, original lock/configuration, stdout/stderr, failed controller and actual JUnit remain intact. The complete original archive is **not included in this public change** because it contains original host paths and acquisition/management records. No archive member is rewritten or silently omitted from that owner-retained original.

This public subset contains the four unchanged Rust files and the explicitly revised test-bearing fifth file, plus the present explanation, [NATIVE_VALIDATION.json](NATIVE_VALIDATION.json), [ORIGINAL_RECORD_IDENTITY.json](ORIGINAL_RECORD_IDENTITY.json), [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json), and the exact path-free [independent fixed-record readback](root-independent-readback.json). Those identities let a reader bind the code and retained evidence summary. They do not provide the entire original execution payload or claim complete public reproducibility. There are no private Library links, account identifiers, host paths, credentials or encoded private archive bytes in this public subset.

The actual command was:

```text
just test -p codex-hepta-learning-ledger -p codex-hepta-intelligence --lib --locked
```

It used the unmodified repository `just` and `scripts/run-nextest.py`, Rust 1.96.0, original Cargo.lock, and original `local` nextest profile. There was no all-features expansion, altered retry policy or substituted test command.

| Observation | Retained fact |
| --- | --- |
| Crate test command | Exit 0; 195.330000902 seconds from command launch through reap |
| Executed cases | 234 PASS: 227 existing and 7 new |
| Suites | 97 intelligence and 137 learning-ledger cases |
| Pre-existing ignored measurement | 1, still ignored and not counted as a pass |
| Nextest test window | 107.219 seconds |
| New controls | All 7 really executed, including both Unix-only witness cases on Linux |
| Source inventories | All 12,595 records before and after are byte-identical; only the five candidate paths differ from the fixed baseline |
| Whole controller | FAILED / exit 1; retained without reclassification |

The controller failed after the test command completed because it looked for JUnit at `target/nextest/local/junit.xml`. The unchanged command had written the actual file beneath `source/codex-rs/target/nextest/local/junit.xml`. Later read-only verification matched all 234 original JUnit cases to all 234 original PASS lines and the original run UUID. That verification did not regenerate JUnit, repeat tests or turn the controller into a successful event. A still earlier launch-unknown job was fenced; its historical execution outcome remains unknown.

The original `just fmt` attempt also failed because that earlier exact source archive had no Git metadata. The retained preparation then used the unchanged `scripts/format.py` five-file scope and original crate/edition/rustfmt arguments: ten formatting/check commands passed. That proves the exact candidate formatting, not that `just fmt` had succeeded in a Git worktree. Publication checks must report their own actual results. This record does not claim a complete workspace test, Clippy/fix pass or a cross-platform qualification from the two crate suites.

## Original publication gates and the explicit test revision

The first genuine Git-worktree publication attempt ran the unchanged `just fmt` successfully (exit 0, 0.583751878 seconds) with all 12,600 source records unchanged. It then ran the unchanged `just fix -p codex-hepta-learning-ledger -p codex-hepta-intelligence --locked` successfully (exit 0, 38.735255375 seconds). Clippy simplified one test expression:

```diff
-        let mut relabelled_decision = original_decision.clone();
+        let mut relabelled_decision = original_decision;
```

This is the variable's last use after the preceding loop. `ProductionDecisionV2` contains owned values, so this is a move replacing a now-unnecessary clone. It is not a claim that the type is `Copy`. The entire source prefix before `#[cfg(test)]`, the original assertions, Cargo.lock and all other files stayed identical. The publication source guard correctly stopped that attempt as FAILED before staging, committing or pushing. Its complete raw failure and source snapshots are retained; they are not converted into a successful integration event.

The original file was 45,162 bytes / SHA-256 `3b9007bd31acae54e07773f148cb8c6627250dc9984cd95e0bc5997b5204caa0`; the revised file is 45,154 bytes / `267a8e7f175cb2d4697a1435767d0f23446dd7ae4371c4316d0607ebcc3b0747`. Independent byte review verified that this single expression is the entire change. A separate, explicitly authorized validation then ran the repository's original command:

```text
just test -p codex-hepta-intelligence --lib --locked -E 'test(=outcome_credit_v2::tests::historical_closure_rejects_relabelled_or_conflicting_original_inputs)'
```

That single invocation returned exit 0 in 37.302275136 seconds including compilation and exit; nextest reported one actual PASS (0.789 seconds for the selected case, 0.811 seconds for its test window). The selector excluded 96 other cases; they were not rerun or counted as passes. The original `local` profile and retry configuration remained unchanged, and the retained stdout/stderr and JUnit show no actual retry, flaky result, skipped selected case, error or failure. The original source/profile/lock were retained; all 12,600 source records and HEAD, index, refs and worktree status matched before and after. Whole management through record readback was 52.635871138 seconds, which is distinct from the test window.

The new selected-case result is 4,020 bytes / SHA-256 `988dfb927f71b1a013f7677fc142b7a1f7cd189d9c5497879ac47ace3b79be82`; its JUnit is 563 bytes / `1fa2b77b9fa2c0161c6dc1c9a18d4621308ea7fd69c544f321afafb20486de81`, and stderr is 7,333 bytes / `96d27d032e4116549be690d7a40c783bf0ba2e695abf1296821251def79fcec6`. These complete original records remain owner-retained because the command records contain host paths. The adjacent independent readback JSON remains the unchanged historical review of the earlier 234-case run. This revision does not claim a fresh 234-case run or a successful publication based on the previously stopped attempt. The final normal Git publication gates must independently confirm that these reviewed bytes remain stable.

## Coverage and remaining integration

The new behavior controls cover expiry with cold owner reopen; canonical allocation permutation and conflicts in original evidence; a real read-only witness descriptor causing commit-before-ack failure; absent/partial/complete readback without persistent writes; conflicting original Decision/run requests; retained unacknowledged credit; and another legitimately committed batch when the requested ID is absent. These are bounded filesystem/owner tests, not a hard power-loss or hardware durability guarantee.

The ordinary daemon has not been wired to durably retain and reload every original request required by this API. No new outbox, dispatcher, owner, issuer or automatic retry is introduced here. That caller-side obligation is a separate increment. Loaded Cell/model identity, current selection and revocation, FinalUse, globally non-resettable experiment budgets, independent model quality and Chain settlement are also separate obligations. Hepta learning credit is not an automatic TRNM payment.

All production, ordinary-consumer, FinalUse, consensus, independent-quality and Chain-payment qualifications remain false. The retained tests establish the stated local historical-readback behavior under the original owner contract; they do not close the broader decentralized evolution protocol.
