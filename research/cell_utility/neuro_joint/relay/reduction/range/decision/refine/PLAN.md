# Ask for a residual before asking for full precision

Reopen the same exposed SGD test histories and three frozen source
models. Use the [interval protocol](../PLAN.md), uncompressed float64
reference, ties and all identity constraints unchanged. Reproduce first
request counts. Primary second-stage width is eight bits per remote
coordinate. Compare three bits, plus a two-round three-bit refinement
using the same code recursively. No fitting, feedback or width search.
Lock source and weights before scoring.

On ambiguous rows only, send a one-byte request to each of seven remote
senders. Each sender already holds the uncompressed five coordinates
and its own message. Form the residual against the reconstructed center.
Divide its full quantization cell into equal subintervals, assigning
an exact internal boundary to the higher rank and the outer upper
endpoint to the last rank. Send five ranks, little-endian, zero-padded
to whole bytes per sender and row. Both parties update from these bits.
Prove that radius shrinks by the number of subintervals. After each
round use the primary interval gate; if still ambiguous after the fixed
number of refinements, issue the exact 280-byte response protocol.
Count requests, data, initial, worst-case and mean bytes, number of
rounds and average cost including an alternative explicit bit mask per
round and sender over the preceding round's active rows. Verify
canonical lengths, residual endpoints, ties and partial packets. As
before, test floating containment and decisions; no formal guarantee
about the floating implementation. A missing response aborts.

Require every seed's primary mean total below 40 bytes in both billing
conventions, zero interval misses and decision disagreements, and fewer
exact replays than the one-stage protocol. Report all variants, clipping
of numerically out-of-cell residuals if any, fallback rate per seed,
triggered disagreements, per-dialogue risk and peak traffic. Distinguish
bandwidth from serial latency. Do not turn this into a general user
or deployment guarantee.
