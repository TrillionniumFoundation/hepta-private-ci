# Exact Cauchy encoder through the actual HIA byte ABI

This stage fixes the compiler, numerical domain, source inputs and refusal controls before numerical execution. It reuses the existing canonical Cauchy artifact; it does not choose centers, train weights, choose a threshold, score development accuracy or open any final pool.

## Exact reduction

The existing Rust profile admits only 64 Q24 words of the form pixel × 2^20, with pixel an integer from 0 through 16. Every center obeys that same lattice. Consequently every squared distance and the stored lower median scale share the factor 2^40. Cancellation is exact:

    floor(2^24 * S_q48 / (S_q48 + D_q48))
      = floor(2^24 * S_pixels / (S_pixels + D_pixels)).

Each squared pixel difference is at most 256. All 64 terms and every nonnegative prefix sum are at most 16,384. The canonical nonzero median has 1 <= S_pixels <= 16,384. The denominator is positive and at most 32,768; the numerator is at most 2^38. Checked signed-i64 arithmetic therefore suffices for every admitted value. Positive signed integer division has the same floor semantics as the original positive i128 division. A result remains between 0 and 2^24.

This reduction does not apply to arbitrary Q24 vectors. The ingress rejects a non-grid word even when its input digest is recomputed. It also checks exact canonical encoder serialization, profile, dimensions, 64 distinct centers, center input commitments, training-input commitment, and the exact 2,016-pair lower median. The real run fixes the entire encoder SHA256, not merely these numeric conditions. Cold decoding alone does not prove how FPS selected centers from the 160 inputs; the existing artifact and original manifest supply that historical source binding.

## Real ABI and identity owner

The pinned f33 compiler supports borrowed byte buffers. It does not provide a typed tensor memory API. The new function accepts center bytes, input pixel bytes, a mutable output byte buffer, the integer scale and the batch count. The public export is explicitly registered under the previously qualified borrowed-byte-snapshots profile. No unavailable i128 or SIMD opcode is introduced.

The admitted Q24 vectors are packed losslessly into u8 pixels. The Core rechecks every loaded pixel <= 16, exact buffer sizes, nonzero bounded scale, batch 1..64 and checked integer operations. Output words are stored explicitly in little-endian order using the same helper as the qualified native64 batch implementation. Packing, canonical validation, median recomputation and hashes have separately recorded preparation costs.

The numeric Core does not authenticate an encoder digest, generation or training history. The source-pinned research ingress binds the immutable encoder artifact, owner generation 2, layout digest, each complete Q24 input commitment, packed input bytes, Core and ELF. The Rust comparison uses the real canonical decoder, original Driver and SharedEncoderOwner, without changing their source. No live runtime slot or default backend is adopted.

## Frozen workload and comparisons

Only the previous training array's first 64 rows are used, in original order. Their label fields are absent from TRAINING_PREFIX.json. Four additional numerical inputs are fixed: all zero, all sixteen, alternating zero/sixteen and the first canonical center. Prefix batches of 1, 8, 32 and 64 training rows plus the four-input synthetic batch are run cold and with one warmup plus five measured repeats. Repeated prefixes are not independent data.

Every feature word and digest must match actual Rust output, with exact order, cardinality and immutable input snapshots. Both cold and warm scopes retain the complete receipts. Ten native traps, eight ingress refusals, eight actual Rust owner refusals and three canonical artifact refusals are mandatory. The late-invalid-pixel case must show the first complete row written correctly before the trap and untouched fill bytes after it; the entire failed batch is refused.

This is an encoder-only stage. No CellHead is evaluated, and no head cost is silently assigned to the encoder. Compiler/source preparation, Rust build, HIA emission/linking, canonical ingress and packing, fresh subprocess costs, FFI-only time, original Rust full-owner time and its internal arithmetic counter are different scopes. No claim about training time, general BP replacement, foundation-model transfer or statistical speedup follows from this comparison.

The input extraction verified every member of the original #7758 evidence archive in memory and retained only the requested previous-training inputs and encoder. The first extraction used the wrong training filename and failed; its error and corrected exact-path readback remain in the preparation evidence.

Stage publication is not a numerical result. The next small runner stage supplies the actual Rust probe and source-bound Actions execution, retaining every failure.

