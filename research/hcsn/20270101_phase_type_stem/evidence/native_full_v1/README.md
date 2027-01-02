# Full HIA numeric profile: frozen evidence

SUMMARY.json reports the final finite qualification. ARCHIVE_MANIFEST.json
lists every archive member's SHA256 and the complete archive identity.
native_full_v1_complete.tar.gz preserves both builds and both qualification runs.

The archive contains complete generated HIA, Core, ELF and build receipts;
pre-execution source freezes and candidate source copies; original JSONL
observations, numerical/sequence fixtures, case inventories, stdout/stderr;
and the post-run qualification relationship and final integrity checks.

attempt01 compiled successfully but had zero candidate entry calls. Review
required raw-bit rejection before floating helpers; attempt02 is the executed
candidate. qualification01 and qualification02 use the same candidate ELF and
same finite numerical inputs. The second run corrects host summation order and
tests an output range that truly crosses the input boundary. Both are retained.
The second freeze uses a run-local zero-call statement; QUALIFICATION_CHAIN.json
explicitly records earlier execution without altering the original freeze file.

The final run has 179 numerical cases, 32 rejected calls and one valid disjoint
ABI call: 212 physical calls. Both runs total 424 calls, still 179 unique
numerical cases. The finite host transcription comparison is not an executed
Rust binary, a cross-runtime proof, a production owner or a performance claim.
The complete known-rate numeric recurrence executes in one native call.

Operational cloud/provider/remote-job receipts are not part of this archive.
