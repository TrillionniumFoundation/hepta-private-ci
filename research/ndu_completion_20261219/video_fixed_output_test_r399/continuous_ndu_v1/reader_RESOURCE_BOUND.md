# Reader-only resource and serialization bound

These bounds cover this fixed archive and the two reader modules. A future combined reader/optimizer owner must separately budget the optimizer. No time limit is a completion guarantee.

## Input and work

- Binding 21424 bytes; archive 13596842 bytes. Complete before/after input-file reads: 27236532 bytes.
- 28 tar members, total 20297145 uncompressed bytes, each at most 4 MiB.
- Four selected PT ZIPs, 31 total entries, 8357544 uncompressed bytes; each entry at most 1671168 bytes. This includes 1160 bytes of small metadata.
- Four retained FP32 arrays: 6684672 bytes. The target context storage is checked but not decoded as a coefficient role.
- 34 windows, 12288 pixel positions each; 1671168 validations, 3342336 dyadic decodes, 417792 reductions. No roots, model calls, Torch imports, optimizer calls, or pickle executions.
- Linux regular-file reads use O_NOFOLLOW; byte counts, full EOF, fd/path identity and SHA are checked. Paths are UTF-8 strings bounded by 4096 bytes.

At peak, compressed archive, selected PT bytes, ZIP storage and decoded arrays are below 40 MiB of raw payload. Copies/transient member buffers and Python object/runtime overhead remain separate; a 256 MiB address-space cap is proposed for a standalone reader. Root may use a larger explicitly frozen combined-owner budget. Suggested reader limits: one allowed CPU, CPU soft/hard 120/150 seconds, wall 180 seconds. These are ceilings only.

## Complete JSON bound

Use ASCII JSON, compact separators, no NaN, exact integer literals and the provided decimal-string pairs. Keep the full journal, including partial windows. The following deliberately loose ceilings cover {"result": result, "journal": journal}, including repeated serialization of aliased Python objects:

1. 34 window-work records excluding prepared_result: 34*8192 = 278528 bytes.
2. At most four copies of 34 returned coefficient rows, each <=4096 bytes: 557056 bytes.
3. Two source-provenance/metadata collections, each <=32768 bytes: 65536 bytes.
4. IO records, four escaped paths, exact before/after stat records, 28 tar rows and 31 ZIP rows: <=196608 bytes.
5. At most 16 serialized error-record occurrences, each <=32768 bytes: 524288 bytes.
6. Top-level labels, layouts, counters, maxima and remaining fixed fields: <=65536 bytes.

Total <=1687552 bytes <2097152 bytes (2 MiB).

The 4096-byte row allowance covers fourteen decimal strings of at most 156 characters for seven pairs, four additional integer numerator strings, the common denominator, fixed keys and a four-word pixel witness. The work-record allowance covers all partial sums, current four scaled operands, three ideal terms, counters and a maximum witness. It does not accumulate per-pixel history.

Error prefixes contain at most 4096 UTF-8 bytes; ASCII escaping is bounded by six output bytes per decoded character. Full message length and SHA are always explicit. Source-generated standard exception types and the fixed file schema bound the remaining error fields. Arbitrarily injected Python objects or monkey-patched exceptions are not admitted.

The IO allowance includes four paths escaped at worst 6*4096 bytes each; other strings are the frozen short member names. Regular Linux stat fields fit the stated allowance. A process killed before serialization may leave less evidence; this bound does not promise recovery from OOM or disk failure.

A standalone owner can reserve 2 MiB for its complete reader result/journal and an additional bounded file for its own lifecycle metadata, within a proposed 8 MiB output allocation. The reader itself does not create output files or install resource limits. Its caller must implement create-only output, short-write loops, fsync, stdout/stderr bounds and independent true-exit checking.
