# Original numeric records, revision R0

This is a frozen format for a proposed run, not an execution result. Standard cases total 395573; 11 variable-length or actual-alias cases bring the total to 395584 ABI invocations. These are deterministic numeric records, not statistical samples.

## Standard records

`STANDARD_RECORDS.bin` contains exactly 416 bytes per record, little endian.

| Offset | Original field |
|---|---|
| 0..8 | Sequential u64 index |
| 8..12 | Family u32 |
| 12..16 | Family-local index u32 |
| 16..24 | Request p_bits u64 |
| 24..28 | Frozen expected ABI status u32 |
| 28..32 | Independent Fraction expected Core return u32 |
| 32..112 | Actual complete source-after, 80 bytes |
| 112..240 | Actual complete output-after, 128 bytes |
| 240..304 | Actual complete work-after, 64 bytes |
| 304..400 | Actual 16-byte prefix/suffix redzones of all three allocations, in source/output/work order |
| 400..408 | Actual original wrapper packed return u64 |
| 408..416 | Monotonic native-call elapsed_ns u64, excluding reference and serialization |

The request is reconstructed exactly from the frozen family/index and compared with the initialized native source before invocation. Output/work initial patterns come from qualification_cases.py; every redzone is 16 bytes of 0xD3. All initial bytes are read back before each invocation. Actual fields must be copied from native memory, never from expected data. Every source remains unchanged; every refusal preserves complete output/work; every success matches the independent Fraction output/work in full.

The standard record size is exactly 395573 × 416 = 164558368 bytes. Append records in call order. Flush after each 1024-record batch, fsync at completion and failure custody. Record the started-but-not-saved frontier separately after a failure; do not retry or call such an invocation unexecuted.

## Special records

`SPECIAL_RECORDS.json` contains exactly 11 records and is bounded by 128 KiB. Save actual loan sizes, allocation identity/offset, complete backing before/after, each loan before/after, all redzones, raw return and elapsed_ns. Alias cases actually share backing ranges. Their before views are the consistent views of that shared backing, not three mutually incompatible independent patterns. The original ABI rejects aliases with status 4 and oversized loans with status 1; rejected calls do not enter Core. All allocated backing remains unchanged.

## Custody acceptance

Raw evidence is capped at 224 MiB, one binary record file at 176 MiB, JSON sidecars in aggregate at 8 MiB, closed ZIP at 31 MiB and final provider artifact at 32 MiB. Compression has no assumed guaranteed ratio: exceeding its cap fails the run with retained originals. No post-run reduction of the exhaustive panel is permitted.

Success requires original outer/child exit 0, complete RESULT counts, no FAILURE, original process closure, before/after source guards and full ZIP member SHA/CRC readback. Retain source/tool/ELF identities, request and call intent, complete stdout/stderr and original closure receipts. This format makes no owner-adoption, independent-sampling or performance superiority claim.
