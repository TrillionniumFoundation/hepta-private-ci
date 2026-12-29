# Temporal Q40/RNE: arithmetic and conditional progress review

## Scope and fixed source

This is a mathematical candidate and a small exact-integer/Fraction
verification. It changes no V1 source, identity, checkpoint, journal or replay.
It is not a native/HIA proof, production implementation, owner integration,
or cold-recovery result.

The reviewed upstream source is main commit
380dc7fabb66e6516cfb79bb6a2a55d2039009fe:

- research/cell_system_review_20261229/typed_integration/ARGUMENTS.md,
  sections3–5;
- codex-rs/hepta-neuron/src/temporal_trace.rs;
- codex-rs/hepta-neuron/src/temporal_trace_tests.rs.

ARGUMENTS section5 proposes F=2^37 with final internal division toward zero
and a separate toward-zero Q24 projection. It is explicitly a design
derivation, with implementation and execution deferred. The present F=2^40,
nearest/even update is a different candidate numerical contract.

## 1. Domain and overflow theorem

Let H=8*2^24=2^27, F=2^40, and T=86,400,000,000. Let the internal integer
state X and lifted drive D=F*d satisfy

    -H*F <= X,D <= H*F,  -H <= d <= H,
    1 <= tau <= T,  1 <= dt <= 2^64-1.

The state bound is CLOSED: |X|<=2^67. Initial drive d=H reaches +2^67,
so a strict |X|<2^67 claim is false.

Use widened signed arithmetic before multiplication or time addition:

    s = i128(tau) + i128(dt)
    N = i128(tau) * (X-D)
    Y = D + N/s                 # rational expression

Then |X-D|<=2^68, |N|<=T*2^68<2^105, and s<2^65.
All fit i128. In contrast dt*D and the complete equivalent numerator
tau*X+dt*D may exceed i128; cancellation in the eventual quotient does not
make those intermediates safe. The same concern applies to a rearrangement
using dt*(D-X).

This arithmetic domain includes dt=u64max. The current owner requires a
positive prior monotonic timestamp and a larger u64 timestamp, so a real
owner delta is at most u64max-1. Proving the superset is harmless; it does not
make dt=u64max a reachable owner history.

## 2. Exact signed RNE algorithm

Compute the mathematical floor quotient and nonnegative remainder

    q=floor(N/s),  r=N-s*q,  0<=r<s,  b=D+q.

The required rounded value is

    b       if 2*r < s
    b+1     if 2*r > s
    b       if 2*r == s and b is even
    b+1     if 2*r == s and b is odd.

This rounds the complete rational value Y to nearest with ties to even.
Parity refers to the complete lower integer b. In this particular Q40
domain D is even, so q and b have equal parity; a generic translated
rounding helper must not assume that property for arbitrary integer D.

Rust signed / and % are toward zero. Starting with q0=N/s and r0=N%s,
the exact conversion is:

    if r0<0: q=q0-1; r=r0+s
    else:    q=q0;   r=r0.

Using a negative remainder directly in a nonnegative-remainder rounding
rule is wrong. A legal scalar counterexample is X=-3,d=0,tau=dt=1:
the exact value -3/2 rounds to -2, while quotient truncation gives -1.

The largest absolute quotient is bounded by 2^68. The full lower integer
b and rounded result lie in the closed interval with endpoints X,D.
Also 2*r<2^66. Therefore quotient correction, base addition, the doubled
remainder and the possible +1 remain inside i128.

To lift a negative drive, convert it to i128 before multiplication by F.
To project a negative state toward zero, divide toward zero; arithmetic
right shift is floor division and changes the contract. For example
X=-1 gives trunc(X/F)=0 but X>>40=-1.

## 3. Boundedness

Y=(tau*X+dt*D)/(tau+dt) is a convex combination of integer endpoints.
Rounding an interior real value to nearest cannot leave that closed
integer interval. Thus

    min(X,D) <= X_next <= max(X,D).

This proves state boundedness by induction and makes all subsequent
arithmetic bounds applicable. Both the initial lifting and either specified
Q24 projection remain inside the original output interval [-H,H].

## 4. Uniform quantization-error theorem

Let x_n=X_n/F. Compare with the UNQUANTIZED implicit-Euler recurrence
z_(n+1)=a_n*z_n+(1-a_n)*d_n on identical initial state, drives, tau and positive
clock intervals, where a_n=tau/(tau+dt_n). One RNE step contributes error at
most 1/(2F), so

    |x_(n+1)-z_(n+1)| <= a_n*|x_n-z_n| + 1/(2F).

Because a_n<=A=T/(T+1), same initialization gives

    |x_n-z_n| <= (T+1)/(2F) * (1-A^n)
               < 86400000001 / 2199023255552
               = approximately 0.03929017111704525 Q24 integer units.

The strict inequality is for finite n. The bound does not include
implicit-Euler discretization error relative to a continuous-time ODE.
It also relies on preserving all low state bits across checkpoint/recovery.

A toward-zero output projection adds less than one Q24 unit. An RNE output
projection adds at most one-half Q24 unit. The respective overall reference
bounds are less than 1.039290171118 and 0.539290171118 units.

Compared with the prior F=2^37/toward-zero design's internal bound
(T+1)/2^37, F=2^40/RNE improves this uniform quantization bound by a factor
of16. This is an arithmetic error-bound comparison, not a training,
semantic-quality, throughput or native-execution claim.

## 5. Why global strict contraction remains false

For constant integer drive d and fixed tau,dt, write X=D+k. This state is
fixed exactly when

    2*dt*|k| < tau+dt,

or equality holds and D+k is even. There is still a small quantization
dead zone. This fixed-point criterion is an unbounded-integer mathematical
condition; dt*|k| can exceed i128 and is not part of the bounded update implementation. Its radius in Q24 units is at most
(tau+dt)/(2*F*dt), bounded by the uniform constant above.

Two distinct fixed points are even reachable from valid integer-drive
initialization. Choose tau=2. Initialize with drive1, X=F at clock1; then
drive0 with dt=2F-2 gives X=1 exactly. Future drive0,dt=1 leaves X=1 fixed.
A history initialized at drive0 reaches X=0 and stays there under the same
future input. Their state distance does not decrease. All those timestamps
fit u64. Thus no globally strict same-input contraction factor below1
exists, including over reachable states.

## 6. Constant-drive visible output: projection must be explicit

Let a=tau/(tau+dt), g=|d-x0|, and E_a=(tau+dt)/(2F*dt). For a constant drive
and fixed positive interval, the reference-distance bound is

    |x_n-d| <= E_a+(g-E_a)*a^n.

The right side is a sufficient bound, not an assertion of equality.

### Toward-zero output

If d>0 and the internal state starts below D, then when tau>dt the internal
state can never reach D in finitely many such steps: every positive
integer internal gap k has a*k>1/2 at k>=1, so RNE cannot erase the last
internal unit. The truncated visible output can therefore remain one Q24
unit below d forever under the mathematical recurrence. Negative drives
have the symmetric problem.

A concrete fixed state uses d=1,tau=T,dt=1:

    X=F-T/2,   X/F=1-T/(2F).

It is fixed, trunc(X/F)=0, and RNE(X/F)=1. This is a remaining tiny-unit
effect, even though the original macroscopic V1 zero-state trap is repaired.

Starting from zero toward a positive drive d, a sufficient condition for
a visible truncated level m>=1 is

    (d-E_a)*(1-a^n) >= m.

Existence via this bound requires m<d-E_a. It does not guarantee the exact
integer target d for the toward-zero projection.

### RNE output

If the output projection is also explicitly RNE, the strict condition

    E_a+(g-E_a)*a^n < 1/2

guarantees the visible output equals the integer drive d. The strictness
handles odd/even target midpoint choices uniformly. Since E_a<0.04<1/2,
the condition is eventually satisfiable for any fixed valid drive,
provided the remaining u64 clock horizon allows enough updates.

There is a simple finite certificate without computing huge rational
powers. Let k=ceil(tau/dt). Bernoulli's inequality gives

    a^k <= 1/2.

After30 blocks, for any |x0|,|d|<=H,

    |x_(30k)-d| <= E_a + 2H/2^30
                 < 0.04+0.25 < 1/2.

Thus30*ceil(tau/dt) ticks suffice for the RNE output. The needed clock
increments must still fit the remaining u64 horizon. At dt=1 this is at
most2,592,000,000,000 microsecond ticks, a mathematical bound rather than
an experiment that was run. A tight geometric condition can yield fewer
ticks. No universal claim is made beyond the legal clock horizon.

## 7. Actual small verification

The retained Python prototype uses the bounded rearrangement and explicitly
emulates Rust signed truncation before floor correction. An independent
Fraction oracle forms the full unbounded numerator and applies exact RNE.

Actual checks include3990 boundary cases,2048 fixed-seed scalar cases,
8 domain refusals,190 fixed-point-condition cases,576 exact variable-step
trajectory bounds, signed midpoint/shift/overflow witnesses, and10000
logical ticks of the original macro-stall construction. They all passed.

For tau=T,dt=1, initial trace0 and subsequent drive2^24:

- V1 remained exactly0 through all10000 checked ticks; its one-step formula
  proves the zero state persists whenever another valid tick exists.
- Q40/RNE first produced a nonzero RNE Q24 output at tick2575.
- The same internal states first produced a nonzero toward-zero output at
  tick5150.
- Six selected prefixes were checked against exact Fraction reference
  trajectories and the exact geometric quantization bound.

These counts are arithmetic checks, not independent users, training runs,
wall-clock hours, statistical samples, or native execution. RESULTS.json
pins the tested prototype and verifier bytes and records runtime.

## 8. Required integration boundary

V1 identities and replay must remain unchanged. This candidate needs an
explicit new numerical profile/type/config identity binding F=2^40, internal
RNE, and the selected output projection. The previous F=2^37/truncation
design cannot silently share the same deployed identity if it is ever
implemented. At the reviewed main380 revision it was only a proposal.

Future checkpoint encoding must preserve every i128 low bit, validate the
closed state bound, bind the new kernel/config and reject wrong variants.
Owner admission, mixed partitions, allocation/encoding bounds, append
validation, cold recovery, consumer contracts and real native/HIA lowering
all require separate implementation and actual tests. An intentional
migration from V1 can lift an already reconstructed old Q24 state exactly
by F, but starts an explicitly new numerical lineage; it must not reinterpret
old journal records using this recurrence.
