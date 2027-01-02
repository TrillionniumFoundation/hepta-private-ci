# Fixed saved-video exact quadratic reader: SOURCE_ONLY

## Scope and identity

Entry: video_quadratic_coefficients.extract_saved_coefficients(archive_path, binding_path, journal). The caller supplies a fresh empty dict. Both modules use only the Python standard library. There are no Torch, NumPy, pickle deserialization, model, optimizer, root, or network calls. Archive and binding bytes are checked before use and reread before return. A physical owner must separately freeze the two modules, interpreter, and owner, retain the intent, then make exactly one call and retain the returned result or exception journal.

Fixed archive: 13596842 bytes, SHA256 11fa4d0c31179df0ae41c4b602ba2d4be8d716fcfc7e37698e1b0d7eb9e64450. Original Git blob 91b5416ae284a1780367b13af9be5fb1243f5475; publication commit 374cc3bb2a24f0d782988522ad77c12ddb83291f.
Fixed INPUT_BINDING.json: 21424 bytes, SHA256 26ff669998f0e56d73d84cd771da619c48ca5c6e3efdb2d94d5dd684985cfb34. It fixes all 28 tar members, four ZIP directories and every small metadata byte.

This is an independent diagnostic on the already observed 34 test windows. The original weight w0=263664964253/2199023255552 and model versions remain fixed. The reader makes no new selection, holdout claim, or paid-cost claim.

## Exact storage

Roles: COPY, FINAL100, CONTEXT_TARGET.target, DELIVERED. Shape (34,4,3,32,32), stride (12288,3072,1024,32,1), storage offset zero; little-endian CPU FP32, 417792 words per role. Standalone prediction ZIPs use data/0. CONTEXT_TARGET uses data/1 for target and data/2,data/3 for 34 int64 capture IDs and starts. Context data/0 is read for whole-container checking but is not a coefficient input.

All ZIP entries are fully read with CRC validation. Whole tar/PT pins, complete directory equality, and exact opaque metadata bytes bind the layout. The earlier metadata preparation displayed pickle opcodes but never executed pickle. The runtime does not even import pickletools.

Both signed zeros represent zero. Nonfinite, genuinely negative, and greater-than-one FP32 words are rejected without clipping. Frozen identity order is capture 0/start 0..16 then capture 1/start 0..16. Capture stays an integer; no semantic capture name is invented.

## Arithmetic and output

For n=12288 pixels, C/F/T/D denote COPY/FINAL100/target/DELIVERED. Let d=F-C and r=C-T:
a=sum(d*d)/n, b=2*sum(r*d)/n, c=sum(r*r)/n.
The ideal MSE curve is a*w*w+b*w+c; delivered MSE is sum((D-T)^2)/n.

Each window first validates four roles and chooses the minimum canonical nonzero binary exponent e (zero window convention e=0). All pixels are then scaled to integers times 2^e. The shared denominator is n*2^(-2e). No per-pixel Fraction objects are constructed. b already includes the factor 2. Raw integer numerators, denominator, and e are retained.

coefficient_rows contains exactly 34 entries ordered by integer window=0..33; window/capture/start are integers. The fields a,b,c,delivered_mse,w0_ideal_mse are exact [decimal-numerator-string,positive-decimal-denominator-string] pairs. They need not be reduced. Additional fields retain delivered_minus_w0_ideal_mse, per-window max_abs_pixel_error, and the first maximizing four-word witness.

The top-level w0 uses the same pair encoding. max_abs_pixel_error is the exact maximum of |D-(C+w0*(F-C))| over all pixels, with window/pixel/raw-word witness. It concerns this fixed w0 only, not a uniform bound over weights. Archive/member/metadata pins, reading scope, and actual counts accompany the output.

## Failure retention and integration

Each window is attached to the caller journal before validation. Before a word is decoded, role/pixel/word_hex are attached. Before accumulation the operation, operands and already accumulated sums are present. Completed windows are immediately appended. Prepared return fields are attached incrementally.

Errors retain type, the first 4096 UTF-8 bytes, full message byte count/SHA256 and a completeness flag. A prefix is not represented as a full error message. Archive and binding closing checks are independent. The first error wins; later errors are secondary. A close error does not mask an existing read error.

The caller may serialize {"result": returned_result, "journal": journal}; its bound is in RESOURCE_BOUND.md. Source/interpreter before/after pins, resource limits, create-only output, fsync and true process exit belong to the future physical owner. The function alone does not guarantee persistence through OOM, process death, or storage failure.

This packet contains source, binding, metadata-preparation receipts, and AST-only evidence. It contains no coefficient RESULT, numerical reader invocation, optimizer call, new model output, or new policy.
