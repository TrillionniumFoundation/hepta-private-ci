# Exact decisions with a known remaining horizon

Let s and f count purchased singleton successes and failures.
The [paid readout](../direct_flight_inherit/PROOF.md) estimates
(3+s)/(4+s+f), and 15 times this estimate must strictly exceed
11. The decision margin is 1+4s−11f. It rises by four on a
paid success and falls by eleven on a paid failure. At zero
or below the relay will never choose an update again, so replace
every nonpositive margin by one absorbing zero. Inactive
deployments, unfunded deployments and declines leave it unchanged.

## Reachable histories and exact partitions

After j deployments, s+f can be any value up to j consistent
with paid attempts. Any positive final margin is reachable by
taking all successes before failures and skipping extra slots.
A nonpositive final margin is reachable exactly when the last
failure could have occurred with a positive prior margin. This
requires 1+4s−11f > −11. This condition also suffices, by the
same order with the final failure last. The full-state comparator
enumerates these reachable integer count pairs, without assuming
they are minimal for any other objective.

Suppose r future deployments remain. Two margins a < b make
different decisions on some future history exactly when the
interval [a,b) contains

    d = 11v−4u >= 0,   u,v >= 0 integers,    u+v <= r−1.

Necessity follows at the first unequal choice. Until then the
two relays purchased the same u successes and v failures. The
larger remains positive and the smaller has reached zero.
A prefix of skipped slots can only reduce the number of such
purchases. For sufficiency, take u successes followed by v
failures. The larger stays positive through this path. The
smaller may stop earlier, already distinguishing it. Otherwise
the very next eligible opportunity distinguishes the two.
Use the sorted distinct nonnegative thresholds and count those
strictly below each reachable margin. Relays of equal rank agree
on every remaining continuation, and distinct ranks have the
distinguishing witness just constructed.

Independently refine classes backward from the single terminal
class. At each slot the signature consists of the present choice
and three next classes under failure, success and skip. For a
decline every branch leads to the same absorbing class. The
constructor checks that both assignments agree, then decodes
a representative of each class and verifies its transitions
against every reachable pair (s,f) and the normalized BP update.
This proves minimality for exact future purchase decisions by
a self-sufficient scheduler with no further advice. It does not
preserve the readout value. If only the current decision is
required and the root can send fresh instructions, a single
decision bit suffices.

With no public bound on remaining time, each distinct reachable
margin must be distinguished. For any a >= 0 there exist
nonnegative u and v solving 11v−4u=a. Take a sufficiently large
v with 3v congruent to a modulo four. Then u=(11v−a)/4 works.
With no bound on elapsed deployments either, reachable values
are unbounded by the all-success path. Thus no finite number of
states suffices for arbitrary lifetime under exact autonomous
relay decisions. Finite state exhaustion is never permission to
wrap the margin.

## Pricing the selector

At handoff both scripts know j and the configured horizon
(or the unbounded-future convention). The root retains exact
counts. The scheduler must recover its state even on deployments
with insufficient service funds. A separately variable spending
bit doubles the alphabet size from N to 2N. The integer 2i+e
means class i and level e. It is transmitted big-endian using
the minimum fixed byte count for this alphabet. The recipient
rejects unused suffix values and wrong lengths, and returns the
value at the same width. The root requires the matching echo.
Both directions use the [existing synthetic appendix](../direct_flight_duplex/PROOF.md).
There is no new application write. Activation history never
selects a shorter field. For each slot the code charges the two
complete fields, even if no opportunity occurs. If e is already
common knowledge, the lower bound for this extra distinction
does not apply. A fresh standard binary opening without any
history is the comparator.

The maximum required count cannot decrease as the horizon grows.
One can retain any earlier elapsed time and all its distinguishing
suffixes. This justifies the binary search for the first crossing
of 128 states per spending level. The code also checks the two
adjacent horizons. The relay labels, tables, assumed common
clock, receiver provisioning and ordinary transports have costs
outside this simulated byte calculation. The clock counterexample
demonstrates that an exact echo alone cannot align unknown stages.
No real permissions, authentication rules or access controls are
changed.
