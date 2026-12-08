# V6 short signature window: exact failure and proposed timing repair

Status: PRETEST source based on `c1123042e`. No Rust command or test was run.
The original V6 failure is retained. It is not the earlier recursive-lock
failure and is not evidence that the actual source was revoked.

The original captured freeze took 6,080,551,356 ns. Observer issuance/expiry
were 1796752554539/1796752559539 ms; Evaluator issuance/expiry were
1796752556389/1796752561389 ms. Both original signatures returned with their
signer current checks passed. Freeze operation succeeded; its later current
postcheck returned `ValidityWindow`. Memory, Artifact and Dataset outer source
postchecks were all successful. The original five-second Observer signature
preceded Evaluator by1,850 ms and elapsed during the freeze's later work.

The role factory only sets `evidence_lifetime_ms`; moving that factory call
does not move an already issued signature. The private signer previously took
`issued_at` before full source admission and durable INTENT/PAYLOAD writes.
For a genuinely new operation it now reads the actual protected current clock
again immediately before constructing/signing the evidence. All prior source
admission and journal writes remain; issuer/root/journal current checks run
again. Existing operations still return above this branch with exactly their
old original times and bytes. No expiry is extended, signature repeated, old
operation revived, or configured lifetime increased.

Two redundant early full source reads are removed. Between the first removed
read and its retained later read there is only immutable JSON construction or
immutable complete-byte/scope equality. Neither comparison grants authority.
The retained Evaluator source check is inside the actual writer, after payload
construction. Frozen current use retains a full actual source check after its
byte comparison, followed by original Observer/Evaluator authentication, actual
Memory current observation and the final protected-clock immutable time gate.
No last check before a sign/use/effect is deleted, replaced by a cached Ok or
made less strict. Failed originals and postchecks retain their existing paths.

The freeze now records monotonic phase elapsed marks around source admission,
both original signing calls and its final postcheck, including failure returns.
Those marks use `Instant` and add no protected-clock/file I/O. Original signed
timestamps remain separately retained; phase cost is not a substitute for them.

The real test keeps5,000 ms signatures, a maximum5,001 ms wait, unchanged
Memory90/120s and namespace300s. It additionally requires exactly one real
pre-expiry final callback, both original exact five-second windows, zero effects
after actual expiry, and byte-identical original report after refusal. If this
still cannot admit before expiry, the next actual gate must fail and report its
phase costs. This patch does not predeclare a passed performance boundary.
