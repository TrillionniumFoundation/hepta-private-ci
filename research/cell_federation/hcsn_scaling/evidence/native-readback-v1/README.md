# Native-return readback repair: retained failures and separate interoperability

Source commit: 723c34ffc641713b7d102d79f9b702a84b918fc4.

The original verifier did not stop while a same-inode journal kept growing
during readback. It also accepted an identical-byte path replacement after
opening the reader. Both problems were reproduced with real filesystem files
before modifying the source. The actual old-source unittest exit code was 1
with two failures. Its enclosing job exited 0 only after verifying and retaining
those expected failures.

The repair freezes acknowledged record and byte budgets, checks them on every
read, and rechecks the path identity after reading. All seven regression tests
passed on both Mac and Linux. Controlled read hooks provide deterministic
scheduling; the files themselves are actually appended, truncated or replaced.

## Observed outcomes

| Check | Original source | Repaired source |
| --- | --- | --- |
| Continuously appended, correctly linked journal | Finite harness stopped at read 9 | Refused excess at read 5 |
| Identical-byte replacement after opening | Incorrectly accepted completion | Refused and poisoned |
| Complete file regression suite | Two selected regressions failed | Seven passed on each host |
| Separate Linux native interoperability | Not run for this repair baseline | Exactly two existing-ELF scalar calls |

The Linux interoperability check executes one two-state update with state
(3Q/8, 5Q/8), prepare(0.01, 0.0), and the existing Q24 preparation rule.
The native results [5735861, 10935601] match exact_integer_step. The journal has
six records, two requests, two returns, no pending request, and no poison.
The repaired Python verifier is new; the HIA ELF is unchanged.

## Complete evidence

RECEIPT.json identifies the source, job requests, actual outcomes and archive.
NATIVE_READBACK_EVIDENCE.zip contains original and repaired source, the same
regression test source, actual old failures and new passes, all persistent
filesystem fixtures, full Linux requests/returns, the existing native artifact,
source deployment and driver, seven complete durable job receipts with commands
and stdout/stderr, and the exact archive assembly scripts.

Every archive member has its byte count and SHA256 in MANIFEST.json.
The nested Linux archive is also preserved byte-for-byte. Command identity uses
the exact request_digest and idempotency_key; the nonessential numeric
request_fingerprint is omitted because a JavaScript number may lose precision.
All captured job log byte counts were checked against authoritative stored and
seen counts. No scientific execution was retried or enlarged.

Readback work is bounded by the frozen prefix plus one bounded excess read;
operating-system I/O wall time is not bounded. This change does not establish
safe concurrent writers to one journal. Worker-local prefix ownership remains
the contract.

## Separation from earlier results

The prior fixed-N scale experiment and its 15,360 native calls remain bound to
the old runtime source and evidence commit
df59c26e39bee16b12d2e9fc351a082228ffc18e. They were not rerun or relabeled.
The repaired source was used only for the new seven-test suites and the two-call
Linux interoperability check. No model weights, configuration, native router,
or HIA kernel were changed by these checks. Full external research cost and
external-model token usage are unknown; measured process/test costs are retained.
