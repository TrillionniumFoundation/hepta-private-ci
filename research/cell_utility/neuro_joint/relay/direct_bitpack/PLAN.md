# A streaming lossless history packet suitable for native endpoints

Follow [mixed-radix counts](../direct_moments/PLAN.md) with the same
binary moments, unchanged lexical bytes, four-byte credit, 20-byte
envelope and 12 public, previously studied streams. This comparison
changes only the representation. It does not evaluate labels on a
new test set.

## Use one interval per field

Encode each of the 17 marginals using the bit length of the sample
count. Use the elementary two-set bound for every pair, no triangles,
no learned or schema assumptions. In public feature-index order,
use the bit length of upper minus lower, including width zero. Reject
nonzero padding, out-of-domain values, missing or extra bytes. Use
a separate opcode. Give the 512-row size proof. Require bit-exact
agreement for all 170 recovered integers, including constant columns
and the label, and all other fields of the packet.

## Implementations

Use a Python reference, a native HIA v9 kernel and a C control on the
same logical fields. Require the native interfaces to support both
directions and be callable in a later process test. Report any host
preparation or validation, machine image sizes, builds and binding
work. Check a sample in HIA Core. Include tiny, empty, maximum,
non-word-aligned and invalid tails, and cover all eight terminal bit
offsets. Keep malformed or incomplete results out of the deployed
model. Only valid data in the archive trials.

## Costs

Reissue the prior native Python DEFLATE/raw choice and the earlier
mixed-radix pair control. Price the elementary bit codec without trying
several candidates. Repeat the full complete-frame socket-pair trial
on both fresh and cumulative moments, including the same hardware
timers and short-bid fee accounting. One warmup for each frame and
three repeats in cyclic order, two full launches. Require identical
non-clock records. Recompute all prior equality checks. Show the
extra bytes or cost relative to older methods even when unfavorable.
For each clock compare whole codec and total frame time, any setup
or initializer, total actual frames and the serial break-even rate
under the earlier latency model. Report the model with launch costs
as well as the warm case. Avoid network-speed or user-level claims.
Bind the images and source before running the archive comparison.
