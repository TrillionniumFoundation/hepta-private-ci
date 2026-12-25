# Q30 boundary relaxation: exact integer contract and approximation bounds

This is a deployment suboperator for an already normalized boundary. It neither
implements the complete HCSN cell nor supplies a differentiable training map.
No fit, model-weight update, backend change, runtime adoption, or performance
claim is part of this qualification.

## 1. Guarded integer semantics

Let S = 2^30 = 1073741824. The external scalar entry accepts three unsigned
64-bit integers B, T, A and first rejects any value greater than S. The unsigned
type supplies the lower bound zero. Only after all three guards succeed does
the code compute

    Q = S - A
    L = Q * B
    R = A * T
    N = L + R
    U = N + S/2
    Out = U >> 30.

The arithmetic is checked unsigned arithmetic; the right shift has the
constant count 30, which lies in [0,64). The exact specification is

    Out = floor(((S-A)*B + A*T + S/2)/S).

The input guard is semantically necessary: it occurs before subtraction,
multiplication, or weighted addition. A failed guard executes the HIA bounds
trap. Native HIA traps abort the disposable process; they do not return a
made-up boundary or promise a distinguishable machine trap code.

For admitted inputs, Q belongs to [0,S], and L,R are nonnegative. The crucial
bound uses the complementary coefficients:

    N <= (S-A)*S + A*S = S^2.

Consequently every intermediate is at most

    S^2 + S/2 = 2^60 + 2^29 = 1152921505143717888 < 2^63 < 2^64.

This is a mathematical bound on the stated program and guarded domain, not an
all-input proof of the installed compiler or of physical CPU execution.
Because 0 <= U <= S^2+S/2,

    0 <= Out <= floor(S+1/2) = S.

Thus the output box is invariant, including endpoints. If A=0, Out=B exactly.
If A=S, Out=T exactly. If B=T, Out=B exactly for every admitted A. All three
cases have zero final-rounding error. Computing Q as the exact complement S-A,
rather than independently quantizing two coefficients, preserves their sum.

## 2. Single-step approximation

Write h=1/S, bhat=B/S, that=T/S, ahat=A/S. Define the real rounded-map residual

    eta = Out/S - ((1-ahat)*bhat + ahat*that).

Nearest-integer rounding with half ties upward gives
-h/2 < eta <= h/2, hence |eta| <= h/2. At A=0, A=S or B=T the residual is exactly
zero. The tie direction is intentional; Python round uses a different
half-tie rule and is not the integer oracle.

Compare with an ideal normalized flow

    bplus = (1-alpha)*b + alpha*t,

where b,t,alpha belong to [0,1]. Exact algebra gives

    bhatplus-bplus =
      (1-ahat)*(bhat-b) + ahat*(that-t)
      + (ahat-alpha)*(t-b) + eta.

Therefore, with eb=|bhat-b|, et=|that-t|, ealpha=|ahat-alpha| and D=|t-b|,

    ebplus <= (1-ahat)*eb + ahat*et + ealpha*D + h/2.

D<=1 is available because the reference and represented states remain in the
box. The coefficient mismatch must not be omitted when A rounds to zero.
If externally supplied state and target values are also rounded to this grid,
their individual nearest-rounding errors are at most h/2.

For a physical interval [blo,bhi] with width W=bhi-blo>0, an exact affine
normalization/dequantization multiplies the normalized error bound by W.
Floating-point normalization, endpoint storage, and dequantization contribute
their own errors; this integer kernel does not compute or certify those steps.

## 3. Many steps and degenerate coefficients

Let rn=1-ahat_n and

    cn = ahat_n*et_n + ealpha_n*D_n + h/2.

Induction yields the nonuniform bound

    en <= e0*product(j=0..n-1,rj)
          + sum(k=0..n-1, ck*product(j=k+1..n-1,rj)).

The same formula is valid with the exact zero rounding term at structural
endpoints. Empty products equal one. This is an error bound, not a statement
that integer gradients contract or that the full nonlinear HCSN is contractive.

For a constant ahat>0, r=1-ahat and uniform Et,Ealpha,D,

    en <= r^n*e0
          + (1-r^n)*(Et + (Ealpha*D + h/2)/ahat).

With constant ahat=0 the integer state stays B0, and the generic division by
ahat is invalid. The valid recurrence retains coefficient mismatch:
en <= e0 + sum(k,Ealpha_k*D_k), with zero integer rounding. If ideal alpha is
also zero, the ideal state stays b0 and no new error accumulates. At ahat=1,
the integer output is the quantized target, with zero rounding, and the
coefficient/target terms remain as in the single-step identity. A tiny
nonzero ahat can make the generic steady-state bound large; it is not
evidence of a uniformly accurate zero-rate limit. The trivial bound en<=1
also holds when both ideal and dequantized states are in [0,1].

For fixed A, quantization produces plateaus and discontinuities after encoding
real inputs. Neither an everywhere C1 map nor a useful ordinary derivative is
obtained. A later surrogate-gradient or straight-through rule would be a
different, separately specified training algorithm.

## 4. Frozen external exponential coefficients

The moving-boundary design uses alpha=1-exp(-lambda*time). The native program
has no exponential, logarithm, or floating-point instruction: A is an external
frozen input. The preparation artifact uses lambda=2 and the exact rational
absolute times 0,1/40,1/20,3/40,1/10, corresponding to x=lambda*time in
{0,1/20,1/10,3/20,1/5}. These are exact design times. A binary64 clock or library
evaluation is a distinct implementation and is observed separately.

For 0<x<=1/5,

    alpha = x - x^2/2! + x^3/3! - ... .

The positive term magnitudes decrease. The even 32-term partial sum is an
exact rational lower bound L; adding the positive 33rd term gives an exact
rational upper bound H. At x=0 both bounds are zero. Preparation uses Python
arbitrary-precision fractions, retains every numerator and denominator, and
verifies that floor(S*L+1/2)=floor(S*H+1/2)=A. This establishes that the entire
certified interval has the same Q30 rounding, without trusting a floating exp.

Let alpha_tilde=(L+H)/2. The retained coefficient record separates

    Epre = (H-L)/2
    Eq = |A/S-alpha_tilde|
    Ealpha <= Epre+Eq, with Eq<=1/(2S).

Thus precomputation enclosure width and coefficient quantization remain
separate. The midpoint is an exact rational; printed decimal strings are
display approximations, not interval certificates. For other external
implementations, any valid precomputation bound Epre can be substituted into
Ealpha <= Epre+1/(2S). If the nonnegative clock product x itself is perturbed,
|alpha(x+dx)-alpha(x)|<=|dx| follows from exp(-x)<=1 on this domain and can be
added separately.

The structural tests A=0, A=S and A=1 are distinguished from the finite
exponential table. A=S is the complete-relaxation endpoint, not a claim that a
finite positive x has exp(-x)=0.

## 5. Native qualification and explicit proof boundary

The installed HIA direct Linux x86-64 profile supports u64 comparisons,
Boolean conjunction, checked multiply/add/subtract and checked right shift.
Canonical direct emission, a separately identified GNU linker, actual native
bytes, Core admission and byte-encoding checks are recorded under immutable
identities. No shared backend or runtime is edited or adopted.

The independent supplied-ELF validator advertises a narrower acyclic unsigned
subset that omits multiplication and shifts. A scoped lowering-refinement
request is retained with its actual unsupported diagnostic. Core admission,
same-implementation encoding checks, exact mathematical integer bounds and
finite native observations are distinct evidence. None is relabelled as the
missing universal machine-refinement proof.

The frozen tool workload covers endpoint grids, half ties and adjacent
positions, invalid range guards, fixed random triples and a declared chained
path. Native baseline and candidate may name the same immutable bytes because
the purpose is functional qualification, not optimization or an improvement
comparison. The acceptance objective explicitly permits unchanged bytes.

A separate bounded, task-private qualification process loads only the exact
emitted image hash, binds the u64 ABI, and uses native output as the next state
over the seven frozen 4096-step sequences. It compares every state to a Python
arbitrary-precision integer oracle. It also records a binary64 recurrence with
external coefficients and an explicit error envelope. That floating comparison
adds an absolute 8*2^-53 per-step arithmetic allowance, in addition to actual
target and coefficient mismatch. All observed floating states must stay in
[0,1]. Under correctly rounded basic arithmetic this allowance exceeds the
three-operation error of b+alpha*(t-b) on this box. It is not a claim about the
accuracy of an unobserved libm implementation: each used external exp value is
bound to its actual stored bits and to the rational enclosure separately.

The supplemental process is not counted as a second HIA optimization
evaluation or a deployment adoption. Its actual native artifact, source,
workload, environment, limits, timing and output identities are retained
separately. There is no extrapolation to complete HCSN dynamics, training
speed, multimodal models, energy use, or a Transformer comparison.
