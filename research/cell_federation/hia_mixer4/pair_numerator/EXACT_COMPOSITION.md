# Exact pair contribution to a Q24 mixer

Let Q = 2^24. The four u64 inputs are w0,w1,x0,x1. All are checked at
most Q, and w0+w1 is checked at most Q before multiplication.
Then 0 <= w0*x0+w1*x1 <= (w0+w1)*Q <= Q^2 = 2^48 < 2^64.
The two wrapping multiplies and wrapping addition therefore equal exact
integer arithmetic. This is a ten-operation Core function, using only
constants, checked unsigned add/subtract and wrapping multiply/add.

Partition a valid four-peer stochastic row into pairs (0,1) and (2,3).
Both pair masses are at most Q. Their two exact Q48 numerators sum to
the original four-term numerator. One host operation
  (numerator01 + numerator23 + Q/2) // Q
is exactly nearest rounding with upward half ties and fits u64.

The first four-peer native image was emitted, but its required independent
lowering check returned unsupported for int.shr.checked. The complete
guide also excludes checked multiplication, division and remainder.
Replacing the shifts by division would not close the proof gap.
The initial program, unchanged objective and actual refusal are retained.

The pair helper is a separately registered component. Full-row mass
validation, a single immutable input/topology snapshot, adding both
numerators, rounding, scheduling and durable return retention remain
owner responsibilities. A partial return cannot publish a transition.
The full native four-peer mixer is not qualified by this component.

All 420 valid component cases project the 210 frozen valid four-peer cases.
Ten additional cases exercise oversized words and pair mass above Q.
Original four-peer invalid cases are not relabeled as valid mixers.
The machine checker must independently prove the supplied ELF; finite
cases are separate functional observations. No speedup or full training
claim follows from same-program paired evaluation.
