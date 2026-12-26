# Communicate a low-dimensional shared solution under a rolling byte cap

This is an offline, exploratory follow-up on the same six matched
public training panels in both orders. The full shared gradient and
local-edit results may already be known. No held-out labels are used.
Each stream keeps four whole-task waves and eight owners. Each
owner predicts before the current labels, then appends its true rows
to the local prefix and optionally shares an update. All arms start
with the intercept .5. No center is chosen by its later scores.

## Shared coordinates and payloads

Use an intercept and the first 16, 32 or 64 binary history coordinates.
Add the first 16 and 32 of a fixed permutation of the same 64 coordinates
(seed 70017) as equal-dimension controls. The 64-coordinate map is
primary. A shared coefficient is zero on every omitted coordinate.
This tests supplied feature structure. It cannot establish that a
network discovered the structure. The numerical rank may be smaller
than the selected width.

Owners send exact counts for their design's upper Gram triangle and
feature-label products, including the intercept. Compare raw little-endian
16-bit counts with level-9 deflate of those counts. Use the shorter
valid representation per owner, plus the same 20-byte header and a
four-byte row count. The root adds the seven fresh contributions and
its own, solves the resulting pooled ridge equation with penalty 4,
and sends a center to each owner. Also test a separate leave-owner-out
center for each recipient, computed from the same incoming frames.
Do not send any lexical rows. Sparse statistics may still identify
examples or reveal labels. This is not a privacy mechanism.

Use binary32 or signed 8-bit or 4-bit broadcast. Quantize in a single
block with a signed 16-bit power-of-two exponent for the two low-bit
formats. Use the same codec at the root. Include a one-byte reply with
a 20-byte header from each remote. Confirm bitwise decode and check each
equation independently against a direct fit on the rows actually
admitted. Treat 8-bit pooled as primary. Compare every precision at the
same precision across pooled and leave-owner-out. Retain both the
natural budget and a matched schedule using the 32-bit fit criterion
for every lower precision. Report byte differences, quantization errors,
delays and failed configurations rather than discarding them.

## Credit, prediction and diagnostics

Follow [the original per-wave budget](../direct_stream/PLAN.md)
exactly, charging eight embedded one-byte scheduling fields each wave.
The trusted benchmark client already has the public rows and can
evaluate the entire price before asking owners to send. Charge pending
rows once only. If an entire exchange does not fit, no inter-owner
message is sent. Buffer all pending updates and keep the old shared
model. Previously unspent allowance carries only inside this stream.
For matched schedules compute a separate virtual balance with 32-bit
frames. The actual bill always uses the actual width. Keep failed final
buffers and report their sizes. Reserve all confirmations and include
work after the last prediction without claiming utility for it.

Score the shared predictor directly and the same local ridge edit as
in [the personal readout](../direct_personal/PLAN.md), which includes
every local row whether or not the global upload was deferred. Also
score exact unquantized, unrestricted prefix solutions with identical
coordinates and owner inclusion rules (all or leave-owner-out) as
descriptive numerical comparators. Retain full-dimensional centralized,
centralized leave-owner-out, local-only and prior shared gradient
controls. Charge each alternative separately. No new sockets or external
consumers are implied. Check task-equal Brier and strict .5 hit for
all waves and the later three, domains, order reversals, paired wins,
ties and adverse results. Include actual encoding, decoding, fitting,
distribution, acknowledgement and local edit clocks. Freeze code first
and require two independent runs with equal non-timing outputs.
