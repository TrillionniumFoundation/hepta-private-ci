# Bounds for an exact daily kernel

Input comprises two header words and 384 triples of unsigned
64-bit integers, hence 9232 bytes. At the end of ordinal date
d in 1…12, each incoming count n is in [0,d−1]. The valid
fare range is [0,M] with M = 2³²−2. The word M+1 marks a
missing observation. The prior sum S must be at most nM.
All triples are validated before emitting any output. Count,
sum, and every validation bound fit their declared width for
valid states. Wrapping multiplication on an oversized invalid
count cannot authorize it, since n < d is checked separately.
This contract assumes distinct valid input and output buffers.
It does not check arbitrary caller pointers.

On missing data preserve both words. A first observation uses
(1,y). For a mature coordinate the direct update uses (n+1,S+y).
By the [normalized gradient identity](../direct_flight_prior/PROOF.md)
its unreduced form is

    S' = ((n+1)S + ny − S)/n.

The numerator equals n(S+y). It is divisible by n and n is at
least 1 in this branch. Both HIA and C place the subtraction after
the addition to avoid a negative intermediate. The largest temporary
before subtraction is bounded by (12·11+11)M < 2⁴⁰. The new sum
is at most 12M. No rounding is used in the model update or the
strict forecast comparison. Thus there is a single addition
implementation shared by both the reduced gradient and the direct
least-squares update. Any difference in execution time between
labels attached to that same code cannot be an arithmetic advantage.

Each endpoint retains only its own output. Reconstruct day d's
forecast before reading the day's closing input. Reuse previous
output on days with no observation. State induction gives count
and sum equal to the local Python reference at every closure.
A separate projection and purchase replay then checks actual
communication and realized sales. The 6144-byte output is a
dense pair table for local computation. Local memory traffic
is not submitted as a remote message. A sparse host implementation
need not incur this dense ABI overhead.
