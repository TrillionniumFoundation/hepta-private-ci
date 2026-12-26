# Tightening the one-upload training comparator

The earlier distributed communication cap C equals the length of seven
faithfully encoded sparse raw uploads, with the eighth owner at the root.
The public projection has more structure than that codec uses. Recompute
the comparator on all 24 [unchanged training arms](../direct_shards/PLAN.md).
This is an offline accounting and reconstruction audit on the same
previously exposed simulations. No new target evaluation, actual user
samples, detail exports or network data transfers. Raw rows would expose
the entire feature and label sequence to a receiver.

## Codecs

For every owner, serialize four alternatives, with a distinct opcode and
the original 20-byte frame header plus four-byte count in each alternative.

1. Existing lossless bitmap with binary32 lexical values and label bits.
2. The same payload compressed using a separate zlib level 9 stream.
3. A projection-specific row code with an eight-byte history, one byte of
   count and label, and sorted nonzero lexical indices with signs, an
   exceptional magnitude indicator and six more bits for magnitudes above
   one. Recover a bounded signed integer ray and rebuild its Euclidean
   normalization. Admit this representation only after bit-exact checking
   against all binary32 inputs, including zero signs.
4. A separate zlib level 9 stream on the third alternative.

Require exact per-owner features, labels and row order after decoding.
The first two alternatives serve as fallback when either specialized
representation cannot be produced. Count the smallest complete frame for
each remote owner. Resolve ties by the above order. All selection work is
local and charged to the encoder timing. No cross-owner dictionary. Use
fixed integer limits and bounded decompression. Exercise malformed counts,
flags, tail bits, indices, truncation, signed zero and stream boundaries.
Compare pooled coefficients against the frozen central fit after joining
decoded owners in owner order. Report observed floating error and verify
the same fit on the same order before and after decoding.

## Cap accounting

Call the tighter feasible raw comparator C'. Report every codec, the
per-owner minimum, the best single codec for each whole arm, single-pass
time, the minimum's selection costs and the central solver timing.
Do not infer a minimum possible description length. For all eight
configurations in [direct_blocks](../direct_blocks/PLAN.md), recompute
standalone and full three-penalty feasibility, maximum search rounds and
zero-step cases using C'. Also check how many original standalone and
cached path receipts still fit. Do not transplant any score to a shorter
search trajectory. Include the original averaged-model bytes separately.
This is a cost audit only. Freeze the source before running on all arms.
