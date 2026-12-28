# DirectPair D08 recovery-cost assertion successor, V6

Status: source-only. V6 has not built or executed any control. V3 remains
15 PASS / 1 ERROR; V5 remains 7 PASS / 1 FAIL. Neither original result is
rewritten. The V4 cleanup source was never executed.

## Actual V5 failure and its cause

The V5 build succeeded with actual binary
dc2807175b145620eec00314192c57c10b402df560c32b77ae86ecf9b2db0014,
equal to V3. The fixed eight controls completed once, retries zero, in
19.970 seconds. RUN_RESULT.json is 2032 bytes with SHA-256
d98c517b25dd1b8dbbad068733789ecdbeb7b657312c0d15605d4b3501de2ed0.

C01-C07 passed. D08 reached its final total-count assertion and failed
because total changed from six to seven. Parent=1, Candidate=0 and
Observer=0 remained unchanged. The newly retained command-0006 is exactly
a completion-cost entry with completion.request.json and
completion.finish.json; it has no owned process directory or child/wait4
record. It is not an additional bridge execution.

The actual recovery postlude retained wall_ns=96604417 and
current_process_cpu_ns=91524000, with phase_complete=false and the
current-Python-process-only scope. These are observations from V5, not
future expected timings or a performance claim. They exclude their own
record persistence, other-process CPU, prior lifecycle and later replays.

The original V5 Parent cleanup separately retained signal EPERM, actual
collector wait4 PID 90258 / status 9, original_wait4_confirmed=false,
cleanup_confirmed=false and unknown_group_tail=true. Collector recovery
did not reconstruct the missing command-child result or cost.

V5 did not take a complete command-prefix byte snapshot before its retry.
Its surviving records and source trace identify the extra cost entry;
they do not retroactively supply that missing before-image. V6 adds the
before/after byte assertion prospectively within this one deterministic
control.

V5's 443 original files were sealed and individually compared to their
archive. The archive is 16707724 bytes, SHA-256
6e49b46d53355bae96716645819631e4e5d8d3614b9972dc318b48870a7fe8c3,
under direct-pair-evidence/v5-original-seal. The original V3 archive and
error result remain separately retained and unchanged.

## Minimal change and precise acceptance

No production Rust/Python source, binary semantics, quality rule, deadline,
task input, claim/risk mechanism, source grant or cost measurement changes.
Only D08's final assertions, the fixed one-case runner, this protocol,
README and source-freeze inventory declaration change.

Before the one exact retry, D08 retains all regular files in every existing
command directory as actual bytes and records their sizes and digests. It
captures the existing permanent claims and claimed original fields. After
the retry it requires all of the following:

- The complete old command list remains the exact prefix, and every byte
  in those original command directories is unchanged.
- Exactly one new entry has kind completion-cost and the returned completion
  call identity. Its directory contains exactly kind.txt and its two
  request/finish records: no owned directory, child record or wait4 record.
- Parent=1, Candidate=0 and Observer=0 remain fixed. The permanent claim
  rows and original claim/original/report/seal/receipt/failure/postlude
  fields remain equal; the retained first postlude is not overwritten.
- The new record belongs to the actual current process and same trial/
  attempt, records recover-original / retained-original-recovery, has
  phase_complete=false, and retains integer nonnegative wall/CPU values.
  Its declared pre-postlude-write cut and exclusions remain explicit.
- Committed statistical units remain zero, current_complete remains false,
  and the old incomplete child/group-tail state is unchanged.

The recovery cost is not deleted, zeroed, divided between tasks, or charged
as an independent useful-work observation. V6 corrects the assertion that
mistook all archive entries for new process executions.

## Fixed execution after independent review

The only selected control is
AcceptanceControls.test_D08_missing_wait4_is_not_complete_cost.
C01-C07, the other fifteen original controls and the 187-test Rust gate are
not selected or rerun. There are no additional numerical/model experiments.

Freeze source-freeze-v6 and independently review its exact V5-to-V6 delta.
Verify all production and native build bytes still equal V5/V3. Run the same
actual locked/offline example build once, with the explicitly retained
target-v3 cache and a new build-v6 receipt/binary copy. Require the actual
binary to remain equal to V3; a mismatch or build failure stops the control.

Then run exactly once:

    python3 research/cell_federation/direct_pair_utility/run_recovery_cost_control_v6.py
      --inventory ABSOLUTE_V6_SOURCE_INVENTORY
      --build-receipt ABSOLUTE_ACTUAL_V6_BUILD_RECEIPT
      --v3-result ABSOLUTE_ORIGINAL_V3_RUN_RESULT
      --v5-result ABSOLUTE_ORIGINAL_V5_RUN_RESULT
      --output NEW_PRIVATE_CONTROLS_V6_DIRECTORY

The fixed inventory is one isolated Memory/risk/prefix context, one setup,
one make-request, one owner child, Parent=1, Candidate=0, Observer=0.
The archive kind sequence must be admit/current/inputs/Parent/completion-
cost/verify/completion-cost. Five of those entries have actual owned command
starts; the two completion-cost entries have no owned process starts.

Preserve every actual exit, raw process record, cost record and failure.
No automatic retry or replacement result is permitted. Seal and report the
one-case outcome before any later style gate. All prior receipts keep
tested_source_commit=null, and all production/reward/full-lifecycle
authority flags remain false.
