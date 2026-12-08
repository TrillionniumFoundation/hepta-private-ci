# Exact cold source read — PRETEST

This phase removes the need to keep old `SharedExperienceUseV1` values in memory
between ordinary Tool sessions. It does not renew a source or extend any TTL.

The complete cold Artifact reader already validates every original transition,
full parent/output payload and exact inherited grant obligation. Its lineage
can now export those complete rows as descriptive lookup pins. Authored roots
and manifest-only derived objects cannot export a fabricated grant history.

`ResearchToolStateMemoryV1::read_original_tool_state_sources` takes that complete
history, checks the enrolled parameter scope, then calls the existing real Host
`read_observed_goal_error_grants`. The legacy name does not provide a GoalError
label: this is the actual store read under the original current-cut lock, with
exact policy revision and consumer/purpose checks. No use is deserialized.

The returned policies enter the ordinary actual Replay scope. While its SQLite
writer exclusion and owner guard remain held, every full source row, Memory
record, support digest, original citation commitment and ordered citation
metadata must equal the complete historical obligation. Batch bodies and each
original member/citation join are checked as before. The original callback rows
and trailing source check are captured separately, including metadata mismatch.

The source-row formatter is shared with Dataset admission; the old V1/V2/V3
field meanings and encodings remain unchanged. Only the original batch proposal
includes the extra full citation metadata. A failed current read cannot fall
back to a historical receipt, a different revision or another equal body.

The report preserves all returned policy values, complete actual source rows,
postcheck, refusal and elapsed cost. The existing batch read API does not expose
partial reads on error: its completed-policy count is therefore null on a
failed batch, not a guessed zero. The owner batch attempt is still recorded.
The cost interval includes row validation, actual owner reads and the guarded
comparison; it excludes the earlier complete Artifact decoding and report I/O.
Any enclosing ordinary command must also retain its full wall/CPU cost.

One new actual-owner fixture is PRETEST: three previously recorded public
bodies, two real batch Memory records/grants, serialize only descriptive rows,
drop all old use values, close/reopen the same owner/cut, and reread from the
actual store. Altered citation metadata is refused while its original reads
remain in the capture. Revoking the first batch refuses the complete old scope;
the second batch remains readable without authorizing the omitted whole scope.
It does not construct an Artifact/learning result or run a tool/child.

This is cold source restoration within the unchanged 90-second source and
Replay windows and the original Memory owner lease. It does not close the
persistent-source authorization blocker documented in the separate design.
No Rust test, worker, signer ceremony, environment call or numerical experiment
ran during this source phase. The parent owns the next actual Rust gate.

The following integration phase connects this read to both ordinary single-body
and explicit-batch initialization. After the real derived publication it drops
all old use values before closing Memory, reopens the actual Artifact/history,
reads exact grants through the new owner route, archives the original read and
postcheck, then enters another fresh combined Memory/Artifact scope to compare
the full cold payload. It retains the read report in the ordinary completion.
This source also remains PRETEST; the old executed run and its costs are not
rewritten or rerun, and a newly observed expiry must fail normally.
