# Single-pass canonical verification on receipt

Reproduce the absolute-only, single outgoing encode experiment with
the same real socket transfers as [the first native study](../direct_absolute/PLAN.md).
Use the same HIA v9 and C toolchains and an independent Python oracle.
No change to any bits in either application message. Keep all original
roles, credits, independently checked trajectories, 12 public streams
and eight starting roots. This is a codec study on repeated tasks.

## Remove redundant work

The initial native decoder re-encodes the result to verify canonical
representation. Replace this with an exact online sum of candidate widths
inside the receiver and a last-byte padding check. Reject non-minimal
selection even on a tie with a lower indexed mode. Require exact length,
legal symbols, and maximum bits as before. At the transmitter use a
deterministic two-symbol lookup per input byte instead of two single
lookups. Charge and disclose additional table space. Leave exponent handling,
frame validation, count decoding, vector restoration and audit unchanged.

Compare raw, original and optimized HIA, original and optimized C.
The primary is the optimized HIA implementation paired with the prior
HIA implementation. Reuse each common outgoing encoding among the seven
separate frames, retain seven independent decodes, and include all
application bytes in the fee accounting. Use one warmup plus three
rotating measured trials. Compare total sender, receiver, local service,
and codec CPU cost with the original method and with raw. Preserve worse
cases. Report a cold build and repeated-use screen at 1 and 10 Mbit/s
under the same serial service model. Include the one-time construction
of the lookup tables. Verify a representative sample with the HIA
interpreter and explicitly force non-canonical alternatives in tests,
including equal-length modes. Freeze native program identity before the
full benchmark. Run twice and compare all non-clock values.
