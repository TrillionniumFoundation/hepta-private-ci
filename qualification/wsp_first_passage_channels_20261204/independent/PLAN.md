# Independent directed-decimal event-law readback

This is an independent implementation check of the completed finite event-law
certificate, not a new scientific model evaluation. It imports neither the
producer nor the pinned original generator implementation, calls no network,
optimizer or policy, and reads no fresh64/TRAIN64 evaluation.

Bind the producer plan, result, generated literal generator words, checkpoint,
reference, two old public schedules and this source before execution. Decode
each binary64 word independently from sign/exponent/mantissa bits into a
Fraction. Check learned generator bytes against the actual checkpoint; rebuild
reference generator words from the separately frozen physical parameter words
using the original formula in independent code, then require byte identity.
Recompute exact row defects and conservative diagonals.

Use two Decimal contexts of 120 significant digits, FLOOR and CEILING. No
producer integer or matrix routine is imported. Positive exponential expansion
uses 32 terms after reduction to <=1/16, with a rational geometric tail and
outward reciprocal/squaring. Uniformization tails stop at <=1e-65, at most 1024
terms. Every operation is explicitly directed; no default-context addition or
unary negation enters a bound.

Unlike the producer's 132-state flags and 33-state edge-killed process, compute
no-upper survival on the subgenerator with the upper state removed (32 states),
no-lower with the lower state removed (32), and no-hit with both removed (31).
Compute endpoint and absorbing-first-hit separately. Reconstruct all four
joint cells by survival identities. All 28 law/schedule/prefix cases and their
derived complementary-decoder lower bounds must be enclosed by the producer's
exact rational intervals. Retain signed results, time-zero boundary cases and
all failures; do not select cases from observed agreement.

One existing CPU, 120 CPU seconds/150 wall seconds, 512 MiB, output <1 MiB.
This calculation is for the finite corrected-dyadic generators, not continuum
physics or native F64 policy execution. It does not extend the endpoint task
to another target or provide quality/generalization evidence.
