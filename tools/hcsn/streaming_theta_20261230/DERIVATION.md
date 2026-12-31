# Endpoint-preserving theta-memory recurrence

## Fixed upstream object

The reference is `IntegratedHX.memory` in
`tools/hcsn/integrated_operator_20261229_r2/model.py`, read at
`f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc`, SHA-256
`ea541d6f86582b2484487cbc3326b5262bb4c95228a4d1313e95214715c9d239`.
The qualification imports that file after checking its bytes and calls the
original method directly. It does not construct the financial HX module or
replace the reference with another recurrence.

## Indexing and equality in real arithmetic

Let a mode have rate r > 0, interval duration h > 0 and a zero-order-held
post-renewal drive x_t during interval t. Its unweighted state is q_t at the
start of the interval. Define

\[
p=\exp(-rh),\qquad g=-\operatorname{expm1}(-rh)/r,
\qquad q_{t+1}=p q_t+g x_t.
\]

The output after that interval is y_t = sum_m w_m q_{t+1,m}. This is an
endpoint readout. Reading q_t instead would shift the output by one interval.
The drive is held constant over each interval; this does not replace it by the
underlying continuous renewal trajectory inside that interval.

Induction, with the supplied nonzero initial state retained, gives

\[
q_{t+1,m}=p_m^{t+1}q_{0,m}
  +\sum_{s=0}^{t}p_m^{t-s}g_m x_s.
\]

The upstream `times[k]` is k*h and its `response[k]` is
sum_m w_m exp(-r_m*k*h) g_m. Its lower-triangular multiplication is exactly
the sum over s in this expression. Its `initial_decay[t]` is p^(t+1),
so the nonzero-initial-state output also agrees. At the final interval,
`decay.flip(0)[s]` is p^(T-1-s); the original returned final state is q_T,
not a weighted output and not a state at the next interval.

For positive, potentially unequal h_t, put S_0=0 and
S_{t+1}=sum_{j=0}^t h_j. The independent all-history oracle uses

\[
q_{t+1,m}=e^{-r_m S_{t+1}}q_{0,m}
 +\sum_{s=0}^{t}e^{-r_m(S_{t+1}-S_{s+1})}
   \frac{1-e^{-r_m h_s}}{r_m}x_s.
\]

This also proves chunk continuation: retain q at the boundary and use the
same subsequent durations, rates, weights and drive. No repeated context,
reset, normalization or weighting of the carried state is needed.
The nonuniform-duration API is an explicit extension; the original model's
scalar duration and frozen source are unchanged.

## Gradients

The map is differentiable for r,h > 0. At a single step,

\[
\partial_q q'=p,\quad \partial_x q'=g,\quad
\partial_r q'=-hpq+
 \frac{hrp+\operatorname{expm1}(-rh)}{r^2}x,\quad
\partial_h q'=p(x-rq).
\]

The output's derivative with respect to w_m is q'_m. These local derivatives
compose through every prior state. A scalar h shared by T steps receives the
sum of the step contributions; a vector h has separate components. The
candidate never detaches a carried state, including across chunks.

The formulas above are real-arithmetic identities, not a claim that raw rate
derivatives are accurately rounded at every extreme r*h. The qualification
compares all five input gradients on its declared moderate-rate domain and
also uses independent central finite differences. The original 111-mode bank
has a much wider rate range and is separately checked for values, final state
and continuation. No raw-rate gradient guarantee is transferred to that
wider domain. Readout-weight gradients are unconstrained partial derivatives;
a constrained parameterization needs its own chain rule.

## State gain and storage

For |x_t| <= X and |q_0,m| <= Q_m,

\[
|q_{t,m}|\le e^{-r_m S_t}Q_m
 +\frac{X}{r_m}(1-e^{-r_m S_t}).
\]

Thus positive normalized weights do not imply unit DC gain: the original
memory gain contains 1/r_m. Replacing g by 1-p would change the operator into
a different low-pass law. A readout bound follows by multiplying these mode
bounds by |w_m| and summing.

The upstream implementation holds an int64 `lag` and an F64 `triangular`,
both T*T, together during its output calculation: those two visible tensors
alone require 16*T*T bytes. This excludes other arrays, temporaries, output,
autograd and allocator overhead. Its dense multiplication uses O(T^2*B*W)
work, in addition to construction of the mode responses.

The candidate needs O(T*B*W*M) arithmetic, O(B*W*M + M) inference work state,
and O(T*B*W) storage for the requested full output. A one-event caller can
consume each output immediately and keep only the carried state. Autograd
may save O(T*B*W*M) intermediates; training is not constant-memory. Python
loop overhead and M can make the recurrence slower for short sequences.
`COMPLEXITY.csv` is an algebraic shape calculation, not a measured memory
profile or latency benchmark.

## HIA scalar interface to implement separately

For each mode the computational input is `(q, x, p, g, w)`. Compute
`q_next = p*q + g*x`; return `q_next` and `w*q_next`. The caller accumulates
contributions in a fixed declared mode order. Coefficient preparation
`p=exp(-r*dt), g=-expm1(-r*dt)/r`, numeric ranges, overflow behavior, rounding
and coefficient error require a separate profile. This candidate's F64/Torch
qualification does not validate a quantized or emitted HIA implementation.

The durable binding must include mode order, full unweighted state, dtype,
parameter/model identity, time semantics, generation and readout version.
No owner, checkpoint import, adoption or production routing is installed here.
