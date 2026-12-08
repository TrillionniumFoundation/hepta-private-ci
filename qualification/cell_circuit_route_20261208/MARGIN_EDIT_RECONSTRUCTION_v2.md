# Bounded-margin certificate reconstruction after workspace loss

The active local working directory disappeared after the first bounded-margin
experiment. Its original native output archive and frozen heads remain intact
on the execution host, and their hashes were recorded before the loss. The
original local floating solver receipts and complete independent-certificate
JSON files were not copied to that host. Their previously reported hashes are
historical commitments, not substitutes for the lost bytes.

This is a new numerical reconstruction with a new execution time and cost. It
does not re-run a teacher, encoder, native inference or final task; it must not
replace a frozen head or be labelled as the original experiment. The original
protocol hash was abea9fd484dcc180631771b7a5e811f947f1100788162250dfaa937df38593dd;
its complete original bytes are unavailable, so this document is a new protocol.

Use exactly the five restored source files and source hashes of the published
geometry experiment: 111 paired teacher states plus eight protected states.
For each A→B and B→A direction, retain four independent 512-feature blocks and
biases; value=0, uncertainty=0.5 and threshold=1 remain frozen.

Maximize a common target-action margin gamma over the 111 training states.
Constrain all 2,052 real coefficients to [-8,8] and gamma to [-16,16]. Preserve
the original parent's 32 real affine outputs on eight protected states. On all
119 known states, constrain every action output to 8 minus the explicit Q24
quantization guard: ceil(sum(abs(q_aug))/(2Q))+1 integer output units, Q=2^24.

Run the same declared HiGHS linear program with primal and dual tolerances 1e-9.
Convert the inequality/equality multipliers to integers with denominator 2^40.
Recompute an exact weak-dual upper bound including the nonzero stationarity
residual's support over the coefficient and gamma boxes. Do not call the float
primal margin an exactly feasible lower bound.

Quantize once, using each binary64 coefficient's exact ratio and halfway away
from zero. Require exact equality of each reconstructed numerical head and all
119 independently calculated integer outputs to the previously frozen payload,
SHA 1d8731c227612211261376f9d23c9566dc1d01516f0d03013937bbac228098fc.
On mismatch preserve the reconstruction failure and leave the frozen heads
unchanged. Record all new numerical costs separately. No lambda, source label,
constraint, parameter range or final panel may be changed to force agreement.
