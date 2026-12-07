# Readout sensitivity and internal-time consistency

Parent implementation: `7670d999169f3fc4e63feef9d5a5d872496e5053`.
The raw-norm fit, global cap 1000, nine arms, six initializations and the fresh
evaluation populations remain fixed. The results below concern the finite
active-law/refractory-queue model, not an exact continuous renewal solver.

## 1. A sensitivity budget must use raw coordinates

For stored FP32 constants, the real affine map is

\[
h(f)=w^T((f-c)/s)+b=a^Tf+\beta,\quad a=w/s.
\]

Consequently, `||w||` alone does not control sensitivity when a coordinate of
`s` is small. The already sealed fit constrains `||a||_2 <= B`, yielding

\[
|h(f)-h(g)|\le B\|f-g\|_2.
\]

This controls readout amplification of *measured internal feature error*; it
does not make that error vanish. For floating-point predictions,

\[
|\widehat h(f)-\widehat h(g)|
\le B\|f-g\|_2+E(f)+E(g).
\]

`bounds.py` computes the standard FP32 normalization/dot-product error bound
`E`, including absolute subnormal rounding terms. It assumes round-to-nearest,
finite intermediates and no flush-to-zero. Its FP64 evaluation is numerically
checked, not an outward-rounded interval proof. The new `stable_predict` uses
the same serialized bytes, evaluates in FP64 and returns FP32. This changes the
arithmetic profile explicitly; it adds no clipping or learned parameter.

## 2. Fixed-drive active/reset dynamics are nonexpansive

Append an absorbing event state to the killed active generator `Q(u)`. The
extended generator `A(u)` has nonnegative off-diagonals and zero column sums.
Its implicit-Euler resolvent `R_h=(I-h A)^{-1}` is nonnegative and column
stochastic. Hence `||R_h||_1=1`. Queue shifting, event insertion and release
through a normalized reset distribution are also mass-preserving positive
maps. The full one-step map at fixed drive is therefore L1 nonexpansive.

The ideal rates use `B(z)=z/expm1(z)`, with `-1 <= B'(z) <= 0` and
`B'(z)+B'(-z)=-1`. For the recorded diffusion `D`, spacing `dx` and `TOP`,

\[
\|A'(u)\|_1\le L_A={2D\over dx\,TOP},\qquad
\|R_h(u)-R_h(v)\|_1\le hL_A|u-v|.
\]

The second inequality follows from the resolvent identity and the first.
It includes the killed flux as event mass; dropping that mass would make the
conservation argument incomplete.
The implemented Bernoulli evaluator's truncated small-argument series and
floating-point operations are numerical perturbations to this ideal map;
the Lipschitz expression alone does not bound their accumulated error.

## 3. Recurrent feedback and coarse/fine internal clocks

Let `G` map each full cell law to three features, and `W` be the recurrent
matrix. Since `30*tanh(z/30)` is 1-Lipschitz, the complete finite step satisfies

\[
\|F_h(p)-F_h(q)\|_1\le(1+hL)\|p-q\|_1,\quad
L=L_A\|W\|_1\|G^T\|_1.
\]

This uses the sum of L1 errors over the eight cell laws; both input laws have
unit mass per cell. The implementation allows an explicit larger active-mass
bound to cover a declared numerical tolerance. The uncentered feature norm is
used, so no hidden zero-mass cancellation is assumed.

For dyadic meshes, let `P` keep the 26 active masses and sum adjacent fine age
bins. It is positive, L1 nonexpansive and preserves the observation because
every refractory bin has the same feature row. Define the *internal* defect

\[
d_n=\|Pq_{n+1}-F_h(Pq_n)\|_1,
\qquad q_{n+1}=F_{h/2}^{\,2}(q_n).
\]

For a coarse trajectory `p`,

\[
e_{n+1}\le(1+hL)e_n+d_n,\quad
e_N\le(1+hL)^N e_0+\sum_{n=0}^{N-1}(1+hL)^{N-1-n}d_n.
\]

Thus a readout bound follows by applying `B ||G^T||_{1->2}` to the final
state bound, plus separately measured arithmetic. This is a comparator-specific
discrete bound. Convergence to a continuous delayed law additionally requires
a consistency estimate for `d_n`; a small pairwise difference alone is not such
a theorem. No canonical external-packet adapter enters this argument.

The tanh control has fixed state dimension and an analogous gain
`max(1-alpha/2) + sum(alpha*abs(gain))/10 * ||W||_1 * ||G^T||_1`.
Its coarse/fine defect is evaluated independently, with no probability-law
interpretation. All arms retain their original input and total physical time.
