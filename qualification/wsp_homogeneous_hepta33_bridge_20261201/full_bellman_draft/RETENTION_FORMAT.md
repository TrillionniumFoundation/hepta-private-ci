# Full-tree exact retention format (source DRAFT)

This is an ordinary research artifact codec. It has no process, service, credential, weight-publication, retry or recovery interface. It does not reopen the previously stopped private publication work.

The library writes one immutable Snapshot of already returned values. It performs no dyadic arithmetic, comparison, F64/RN operation, model work, Bellman operation or input decode. There are zero new tests, builds or executions in this revision.

## What the snapshot includes

The optional original capsule bytes and original root34 F64 words remain separate from canonical exact-real dyadics. Canonical zero intentionally has no negative-zero sign; the original words preserve that provenance.

The complete CompilePrefix is retained, including partial law materialization, each controller/history/charge recipe, literal fee words, all returned exact fees, incomplete edges, current literal operation prefix and error. When a Program was returned it is serialized separately, including its actual private coefficient book and nodes. The codec does not assume that a caller-visible prefix has remained identical to that returned Program.

The EvaluationPrefix retains root decoded words, pending child chart and b, every activation, all terminal/Q/selected values, current product/sum, every branch's attempted and returned activation references, returned child value, fee product, charged value and partial action sum. The actual opaque Evaluation result is also retained separately if present.

All mathematical counters are copied: outer tree Counts; the exact Work's four counters; literal Work's attempted/returned, bit visits, integer-ratio steps, nested exact counters and complete last-operation operands/stage/result/error. Default limit numbers are explicitly source-default declarations. The codec cannot reflect private limit fields in a caller-replaced Work object and never presents those declarations as runtime attestation.

SourcePins.state remains the original/root provenance anchor. Derived controllers retain their full fields and are not claimed to hash to that original state pin.

## Declared scientific target

The codec preserves the written hybrid calculation. Mass transitions, emissions, forecasts, branch sums and maximization are exact real. Fees are source-shaped integer-RN64 words from the complete path charge prefix, then treated as exact dyadic coefficients.

This is not only an exact-filter-versus-normalized-F64 difference. Original joint_task.Oracle._state(key) reconstructs from initial state and leaves accumulated charges at0; the new tree retains path-dependent charges and evaluates the RN charge addition/subtraction at that actual prefix. Thus it is not a replay of the cached Oracle.q objective. Storage success changes none of these boundaries.

## Wire grammar

All integers use explicit little-endian encoding. No host float or decimal float conversion occurs. The file begins with eight literal bytes H33RET1 followed by newline.

Every frame consists of:

- kind:u16;
- reserved:u16, required0;
- index:u32;
- payload_bytes:u32;
- exactly that many payload bytes.

Frames are ordered by increasing kind and then strictly increasing index within kind. Payloads are self-describing inert values:

| Tag | Encoding |
|---|---|
| 0 | null |
| 1 | one boolean byte, exactly0 or1 |
| 2 | u64 |
| 3 | i64 as its two's-complement eight bytes |
| 4 | u32 length and exact bytes; length<=54000 |
| 5 | u16 length and UTF-8 bytes; length<=256 |
| 6 | sign byte, i32 exponent, u16 limb count, little-endian u32 limbs |
| 7 | u32 count and that many values; count<=1089 |
| 8 | u16 field count followed by text-key/value pairs; count<=64, unique keys |

A dyadic record is exactly sign*integer(limbs)*2^exponent. It is canonical: zero has empty limbs, nonnegative sign and exponent0; a nonzero has a nonzero highest limb and odd lowest limb. There are at most1024 limbs, and absolute exponent is at most32768. The decoder preserves these components as an inert record; it does not construct an executable Dyadic, Program, LawCapsule33 or Chart33.

## Frame kinds

| Kind | Contents | Maximum count |
|---|---|---:|
| 1 | Profile, opaque original inputs and scope flags | 1 |
| 2 | Mathematical Work and tree counters | 1 |
| 3 | Compile status/current literal fee/error | 1 |
| 4 | Law materialization status/scalars/current values | 1 |
| 5 | Compile-prefix transition table | 6 |
| 6 | Compile-prefix emission coefficients | 6 |
| 7 | Compile-prefix success factors, index=2*t+y | 12 |
| 8 | Compile-prefix remaining-horizon forecast | 7 |
| 9 | Compile-prefix node | 1317 |
| 10 | Returned Program metadata/book constants, or null | 1 |
| 11 | Returned Program transition table | 6 |
| 12 | Returned Program success factors | 12 |
| 13 | Returned Program forecast | 7 |
| 14 | Returned Program node | 1317 |
| 15 | Shared immutable chart words | 1318 |
| 16 | Evaluation status/pending chart/error, or null | 1 |
| 17 | Activation | 1317 |
| 18 | Returned Evaluation, or null | 1 |
| 65535 | Pre-footer census and wire-end declaration | 1 |

The footer has actual counts from before its own frame. The reader independently compares frame count, byte offset, dyadic count and limb count. It requires all singleton kinds, ordered identities, complete payload consumption and exact EOF. The footer is delivered to the consumer only after EOF. Neither a delivered intermediate record nor a footer found in a truncated/trailing stream grants completion.

Chart IDs follow first encounter while visiting activations and their branch records in stored order. A temporary pointer-key registry only identifies Arc aliases in process. Pointer values are never written. Identical-valued but separate charts are not merged. Charts may be shared in storage, but each activation and returned value remains distinct.

## Work and failure prefix

WritePrefix stores started/complete/reentry state, current frame kind/index, its exact header and payload buffer, confirmed header/payload byte counts, current phase and the first returned error. Original Snapshot values remain borrowed and unchanged.

CodecWork is separate from all mathematical Work. It records frame attempts/builds/returns, atom attempts/returns, dyadic attempts/returns, returned limb encodings, metadata/payload bytes actually appended, write calls and confirmed bytes, and flush calls. Requested write bytes may count repeated suffix requests following short successful writes; they are not unique file size. A failed write may have externally unknown side effects beyond its returned count, so only confirmed bytes are certified.

A short successful write advances by its returned length. A zero write, exception, overflow, exceeded cap or reused prefix refuses. There is no reopen, retry after Err, deletion or automatic new attempt. The current complete/partial payload remains in the caller's prefix if a frame cannot be emitted.

ReadPrefix keeps only bytes actually returned by Read, not an unread zero-filled allocation. A failed parse retains the exact raw frame and parse offset. A callback failure retains the parsed inert frame and raw bytes; preceding callbacks were delivered once. A short read, malformed tag, noncanonical dyadic, missing singleton, trailing bytes or budget failure refuses without restoring a scientific object.

The generic writer flushes at the end. Flush is not fsync, an atomic commit or proof that bytes reached durable storage. Process death or allocation failure is not caught. The future ordinary owner must retain the original inputs/source/request, run the scientific body at most once, call the codec after an observed Result, fsync its controlled output, obtain the whole-byte hash, independently read back the exact artifact and inspect its own final budget/cleanup/terminal result. A process killed before Snapshot can be emitted remains UNKNOWN; this codec does not create a live checkpoint mechanism or replay permission.

## Capacity and absence of execution authority

The codec is bounded by512MiB total wire,8MiB per frame,64MiB non-dyadic payload metadata,100000 dyadic values,8192 frames,4000000 value atoms and nesting depth16. Source-derived counts and conservative storage arithmetic are in RETENTION_CAPACITY.md. They are not CPU/RSS qualification.

No cryptographic hash implementation is embedded. The future owner supplies the complete source/input/output SHA binding; a syntactically valid altered stream is not authenticated by this reader alone. Raw records remain private when inputs are private. Only safe aggregates/hashes may be published.

The new module and its parser have not been compiled or tested. All original input, installed numeric, original F64/cached-Oracle, quality, deployment and durable-owner authority remain false.

The original cached Oracle elapsed reconstruction sum(duration[:tick]) is also distinct from the retained successive-addition elapsed route. Elapsed is not an input of the current edge-fee formula, but is an input of public43 and downstream representations; the codec preserves the actual word without substitution.

## Fresh-prefix contract clarification

Before any IO or clearing, each writer/reader rejects every non-default field of its caller-owned prefix. The complete CodecWork/ReadWork values are compared with their derived zero defaults; writer frame identity and all confirmed offsets and reader current-payload cursor are included. On this rejection only rejected_reentry becomes true; existing bytes, offsets, counters and prior errors are not cleared or replaced. This is a trusted-call accounting guard, not authentication of caller memory.
