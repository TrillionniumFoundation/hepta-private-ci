# A sufficient stability condition for a fixed Cell circuit

This is a mathematical composition result and a bounded exact-arithmetic checker.
It does not infer the gains of HCSN cells, prove the continuity of a threshold
reset, authenticate a runtime scheduler, or demonstrate useful task performance.

## Fixed-input, fixed-mode assumption

Let a circuit state be a product of complete normed coordinate spaces, with update
map `F=(F_1,...,F_n)`. On a nonempty closed invariant product domain, suppose that the
component maps have already established bounds

\[
\|F_i(x)-F_i(y)\|_i\leq\sum_j A_{ij}\|x_j-y_j\|_j,
\qquad A_{ij}\geq0.
\]

Fixed external inputs are included in the map. Invariance means each permitted
coordinate update remains in that domain, including stale coordinate mixtures.
Choose positive weights `w` and check

\[
\alpha=\max_i\frac{\sum_j A_{ij}w_j}{w_i}<1,
\qquad \|x\|_w=\max_i\frac{\|x_i\|_i}{w_i}.
\]

Then `F` is a contraction of the complete invariant domain in the weighted norm.
It has a unique fixed point there and synchronous iterates converge geometrically.
The proof is direct: divide each component inequality by `w_i`, bound every
component difference by `w_j ||x-y||_w`, and take the maximum; completeness and
the contraction mapping theorem finish the argument.

For a finite nonnegative matrix, some such positive `w` exists exactly when its
spectral radius is below one. Necessity follows from the induced weighted norm.
For sufficiency choose `w=(I-A)^{-1}1=sum_{k>=0} A^k 1`, so `Aw=w-1<w`.
The checker only verifies supplied rational weights; it does not compute or
verify floating-point eigenvalues. This equivalence is about the declared bound
matrix. Failure of a conservative gain bound does not prove real divergence.

## Delayed asynchronous execution

At transition `t -> t+1`, any subset of coordinates may update, using coordinate
values from times `t-d`, with `0<=d<=D`; other coordinates retain their old values.
Every coordinate must update at least once in each `H` consecutive transitions.
Let `M_t` be the maximum weighted error from the fixed point over stored times
`t-D,...,t` (initial history also lies in the invariant domain).

With exact updates, a new value has weighted error at most `alpha M_t`, while
an unchanged value is bounded by `M_t`. Thus this rolling maximum cannot increase.
After `H` transitions every coordinate has been updated and is bounded by
`alpha M_t`; after a further `D` transitions the rolling history contains only
values satisfying that bound. Therefore

\[
M_{t+H+D}\leq\alpha M_t.
\]

Consequently `M_{k(H+D)} <= alpha^k M_0`. This conservative result gives a
schedule-dependent convergence rate, not a latency benchmark. A missing update
fairness condition or an unbounded read delay invalidates this proof.

## Uniform bounded numerical or message error

Suppose every updated coordinate has weighted additive error at most `eta`.
Set `b=eta/(1-alpha)` and `E_t=max(0,M_t-b)`. A new coordinate is at most
`alpha(b+E_t)+eta=b+alpha E_t`; an unchanged value is at most `b+E_t`.
Repeating the epoch argument gives

\[
E_{t+H+D}\leq\alpha E_t,
\qquad \limsup_{t\to\infty}M_t\leq b.
\]

The domain must remain invariant under the perturbed updates as well. Input
drift can be treated as an additive error only after an independent bound on
its effect has been established. The bound does not cover arbitrary packet
loss, Byzantine messages, changing topologies, or unbounded quantization error.

## Implication for neural circuits

A proposed feedback edge increases an entry of `A`; it must be assessed jointly
with the remaining circuit. Large one-way gain alone need not fail: `A=[[0,2],
[1/8,0]]` has the exact weighted row bound `alpha=1/2` with `w=[4,1]`.
Increasing the return gain to `1/2` removes strict contraction. Semantic utility,
network cost, and this dynamical sufficient condition are separate checks.

For spiking/reset HCSN cells, a within-mode Lipschitz bound cannot be extended
across thresholds without further analysis. A reset can map arbitrarily close
pre-threshold states to separated post-update states. One must establish a
valid hybrid-system argument, a single global contraction map, or common
contracting bounds together with a common fixed point and justified switching
conditions. Restricting execution to one invariant mode is another valid scope.
A common contracting metric alone does not imply a common fixed point: on
`[0,2]`, `F_0(x)=x/2` and `F_1(x)=x/2+1` are both 1/2 contractions, yet their
alternation has the two-cycle `4/3 -> 2/3 -> 4/3`. No whole-HCSN result is claimed.

`circuit_gain.py` rejects nonexact scalars, booleans, negative gains, nonpositive
weights, dimension mismatch, unbounded iterators, oversized rational inputs and
non-strict row bounds. It checks algebra over declared bounds only. Its tests
include a delayed fair schedule, a sharp disturbance floor, and counterexamples
to omitted fairness and unjustified threshold continuity.
