# Charge bundled assignment and return identifiers on the simulated clock

Reuse the [local three-teacher protocol](../direct_bit_pipe/PLAN.md)
and the same teacher availability, keyed and global arms, four finite
lags, permanent loss and stop-aware assignment flags. The benchmark
clock sends one byte per teacher and receives one marker per teacher
at every release, plus a drain. Count all these bytes in every
synchronized arm, alongside startup and terminal records.

Test a push protocol that bundles an immediate assignment into the
current one-byte clock command on the selected worker's stream only
if that choice is forced for every possible readiness and bit pattern
on earlier outstanding requests. Prove this test using causal score
bounds. If the decision is not forced, collect all responses due at
the current tick first and send an explicit one-byte assignment.
As controls use a separate one-byte assignment every time on the same
clock and replay the original explicit two-byte assignment comparator.
Do not delay any dispatch to the next tick. No future readiness,
outcome or candidate completion may be used to choose bundling.

A teacher with a known stream and at most 152 requests can name a
pending response by its position in the ordered outstanding list.
Use a one-byte success/position code with a reserved end marker and
an explicit escape for large outstanding ranks. Also try a same-tick
batch carrying the subset of pending positions, success bits and
a count. Derive exact representable ranges and encode, decode and
cross-check them on real and synthetic cases. Count control,
fallback, late and never transmitted bytes. Retain actual response
and action roots. Do not assume arbitrary responses arrive in
issuance order. State which order is reconstructible when several
reports arrive in the same tick. Report CPU and elapsed costs in
both domain orders, with independent synthetic boundary tests.
No cryptography, remote requests or real model service is involved.
