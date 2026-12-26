# Lossless rolling lexical packets across changes of root

Use the same 12 public four-wave streams and eight starting owners.
Retain the fixed, cyclic and last-price [bit-packed star](../direct_bitstar/PLAN.md)
assignments. Refreeze each choice using the original uncompressed
summary bill, not the changed lengths, so the original guard, model
and prediction trajectory are exactly comparable. The root can obtain
this hypothetical length from decoded counts and the old 144-byte
lexical format. No request for a future role or owner-private history.

## Encode in both directions

Keep the existing count codec, four-byte credit, model, projection
reply, role notices and acknowledgment rule. For both the upload and
the common direction, try an absolute representation of the eight
quantizer exponents and signed 4-bit integers. Try exponent and code
differences when a previous copy is available. For each block of 32
integers choose one of Rice parameters 0, 1, 2 or a fixed-width code.
Use the shorter of raw and coded absolute packets. Account for
separators and differential base version. Check exact byte recovery
of all original lexical payloads and complete header sizes.

* Raw control and absolute-only control, no cache.
* Fixed minimum savings of 1, 8 and 24 whole bytes over the best
  absolute transmission before using a difference. One byte is primary.
* A cost-aware threshold with one prior success, zero prior failures
  and separate local histories of attempted differences and recoveries
  by directed owner pair and direction. Select only if the saved
  bytes exceed the past failure fraction times the cost of one
  recovery now. Do not use unobserved receiver losses to set a price.

Use exactly the preceding committed copy. Uplink signals are private
to that owner and its receiving root. A new root cannot assume it
has the previous signal of another owner. The projected common direction
was available to all eight owners on successful installation. No
unpaid state redistribution. Report the additional local bytes needed.

## Missing state

Compare normal operation and a deterministic loss treatment. Before
waves 2 and 4, drop the root's cached uploads and the prior common
direction at the first two remote recipients. These losses are local,
unknown to senders. If a base is missing or expired, send a one-byte
request inside a normal frame and require a framed absolute lexical
replacement. Reuse the already received counts during repair. Count
all attempts, requests, full headers, returned payloads and additional
round trips. No update on incomplete recovery, corrupted framing,
unknown predecessor, or missing installation echo. Keep failure
fixtures and ordinary byte checks including synthetic cases which
force differences and recovery even if natural data never do so.
This is a trusted ordered session. No general detection of silent
same-version data corruption.

## Reporting

Reconstruct the full seven-link exchange on in-memory buffers. Compare
all per-stage costs, successful and failed cache attempts, worst frame,
extra round trips, root-specific results, and all cumulative balances
with the same seven-owner credit. Include a first miss when a complete
trajectory cannot be afforded. In overload, retain fees as estimates
and never count an unpaid suffix as consumed updates. This tests a
known reserve with reactive repairs, not a live authorization protocol.
Measure wall and CPU for each complete codec policy on both directions
separately, including cache and repair processing, and keep shared
verification separate. Use two independent replays and compare
non-clock output. Freeze source before the archive experiment.
