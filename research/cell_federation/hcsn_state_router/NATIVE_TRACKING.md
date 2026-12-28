# Hybrid state-router trajectories: clocks and finite-time bounds

This prospective extension of host evidence ef7adf2e32096102c3e6655d4f61373855a991a2
uses the unchanged HIA renewal ELF for local two-state updates. Softmax, mixing,
admission and verification remain host computations. The scheduled bias changes
are manual function-version edits, not weights learned from agent trajectories.

## Operator and two separate old read vectors

For the four actual HCSN profiles on C=[0,1]^8, define

\[
 \Phi_{k,i}(u,v)=T_i\!\left(\sum_j\pi_{k,ij}(v)u_j\right),
 \qquad F_k(x)=\Phi_k(x,x).
\]

The value vector u and feature vector v can have different coordinate ages.
Both remain in C. Local gain is at most 3/4, softmax row gain at most 1/4,
and the centered box radius is 1/2. Hence

\[
 \|\Phi_k(u,v)-\Phi_k(p,p)\|_\infty
 \le\tfrac34\|u-p\|_\infty+\tfrac3{32}\|v-p\|_\infty
 \le\alpha\max(\|u-p\|_\infty,\|v-p\|_\infty),\quad\alpha=\tfrac{27}{32}.
\]

The existing edit composition bound is uniform on C times C. The logit change
bound is uniform in v, and the centered value bound is uniform in u:

\[
 \sup_{u,v\in C}\|\Phi_k(u,v)-\Phi_{k-1}(u,v)\|_\infty
 \le\tfrac34\,\tfrac12\,\sup_{v\in C}\|\pi_k(v)-\pi_{k-1}(v)\|_1\le\nu.
\]

This stronger two-input guarantee is required when replacing old parameters.
A smaller bound verified only on diagonal F samples cannot replace it.
The registered one-port bias change 1/1024 has nu=3/16384. One immutable version
contains the entire router and local coefficients; independently aged parameter
components are not mixed.

The implementation certifies one Q24 probability, sets its partner to the exact
complement, rounds the mixture, then calls the native nearest-half-up local map.
Its physical error allowance is epsilon=5/(4Q), Q=2^24. Unresolved finite
exponential rounding is a retained execution failure, with no Float64 fallback.

## Transition indexing

Before transition k, state is x^k and the last completed active version is
F_(k-1), except at bootstrap. A staged edit selects logical F_k. Without an
edit, F_k repeats the active function without making a new generation.

Parameter age zero uses F_k. Positive age a uses the stored F_(k-a).
Value coordinate r reads x^(k-min(k,(k+r) mod 3))_r; feature coordinate r reads
x^(k-min(k,(k+2r+1) mod 3))_r. Parameter age is min(k,(2k+1) mod 3), so D=P_age=2.
All blocks use the same immutable pre-batch histories, including later workers
in the sequential batch calculation.

A completed batch publishes x^(k+1) once and stores (k,F_k). Failure preserves
the previous state, clock, active/staged endpoint and histories, adds poison,
and refuses retry. The mathematical error is e_k=||x^k-p_k|| before updating,
where p_k is the fixed point of F_k. Distance from x^(k+1) to p_k is a separate
diagnostic. After T updates, choose F_T=F_(T-1), with zero drift and no extra
update or generation, and measure e_T.

## Finite-time envelope

Let g=1-alpha=5/32. Each ideal F_k contracts C into itself, has a unique fixed
point, and satisfies ||p_(k+1)-p_k||<=nu/g. For a coordinate's latest update
before x^t, coverage gives t-H<=tau<t. Its feature/value read times satisfy
tau-D<=s<=tau. Relative to p_tau, each read is bounded by e_s+D*nu/g.

The two-input contraction contributes alpha times that maximum. Replacing the
old complete map costs P_age*nu, and rounding costs epsilon. Comparing p_tau
with p_t adds H*nu/g. Thus, for t>=H+D,

\[
 e_t\le\alpha\max_{t-H-D\le s\le t-1}e_s+C_H,\qquad
 C_H=\frac{(H+\alpha D)\nu}{g}+\epsilon+P_{\rm age}\nu.
\]

Use B_t=1 for every integer 0<=t<H+D, because x^t,p_t are in C. For later t use

\[
 B_t=\alpha\max_{s\in[t-H-D,t-1]\cap\mathbb Z}B_s+C_H.
\]

Induction gives e_t<=B_t under the checked assumptions. Retain the full envelope,
including the initial transient. The actual coverage is H=4 for serial and
H=2 for two-Cell atomic batches; these are completed-transition clocks.

The limiting floors and sufficient target-1/16 edit budgets are

\[
 E_{\infty,4}=9/200+8/Q,\quad E_{\infty,2}=3/100+8/Q,
 \quad\nu_{\max,4}=3276775/12884901888,\quad
 \nu_{\max,2}=3276775/8589934592.
\]

A limiting floor is not an early-time acceptance bound. Compute and separately
check the finite terminal B_256 and B_128 against 1/16.

## Nonlinear fixed-point enclosures and observation semantics

For each of the two function endpoints (bias zero and 1/1024), start synchronous
Q24 Picard iteration at the box center and perform exactly 128 full-map steps.
Each step reads one complete old state and makes four host integer local
evaluations. No native call occurs in this phase.

At the resulting q, use the independent alternating-series oracle to enclose
the continuous image F(q). If I_r=[l_r,h_r], set

\[
 r_{\max}=\max_r\max(|q_r-l_r|,|q_r-h_r|),\qquad
 \rho=r_{\max}/(1-\alpha).
\]

The contraction inequality gives ||q-p||<=rho. This residual calculation uses
the continuous image directly, with no additional integer evaluate call.
Require rho<=1/65536. Retain wide intervals or failures; do not extend the
iteration count, change tolerances, or call an approximate residual exact.

At each prestate record L_t=max(0,||x^t-q_t||-rho_t) and
U_t=||x^t-q_t||+rho_t. These enclose e_t. Since U_t<=e_t+2*rho_t, check
U_t<=B_t+2*rho_t as an interval-readback consistency check. This is not a
numerical observation of the exact e_t or an observed proof of e_t<=B_t.
At the terminal index, independently require both B_T<=1/16 and U_T<=1/16.
The latter is an actual error enclosure against the target without extra slack.

Endpoint enclosures are reusable only by full functional-parameter equality
within one case. Preserve all iterations and residual intervals. Each case is
a fresh process, so setup work and cache state have explicit boundaries.

## Counts and costs

Each case/mode performs 256 main backend pair updates: 64 per Cell. Each native
case therefore performs 512 scalar calls. Two native cases give 1024 main calls.
The separate batch-failure probe gives exactly two additional calls before a
different worker raises an injected error before FFI; it is not an HIA trap test.

Fixed-point work is 2 endpoints times 128 steps times 4 Cells =1024 host local
evaluations per case/mode, 2048 per mode, and 4096 across reference plus native.
There are eight independent residual probability evaluations per case and zero
additional local integer evaluations for the residual calculation.

Attempted groups, completed-output counts, native prefix observations and
unknown internals of failed groups remain distinct. Record phase CPU/wall,
before/after cache statistics, selected orders, recomputations, journal bytes,
and full-process costs. Native pair time includes durable prefix retention.
Unknown external costs remain unknown. Development unit-test work is separate
from the four main-case denominators and retains its own raw jobs.

The two schedules have different histories and trajectories. Equal update
counts do not establish identical-workload speedup. This experiment does not
measure semantic utility, online learning, distributed execution or
foundation-model weight training.
