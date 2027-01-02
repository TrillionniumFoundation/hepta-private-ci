# Q30 belief error and NDU action guarantees

This is a mathematical interface review, written during recovery of the frozen
dense64 confirmation. It changes no frozen model, evaluator, native kernel or
task input. The counterexample verifier executes exact rational arithmetic only;
it makes no native calls and contributes no scientific samples.

## 1. Quantities that must be kept distinct

Let `b` be the ideal posterior under a specified, unchanged model and observation
history. Let the native state contain nonnegative integer words `q_i`, total
`M = sum(q_i) > 0`, and define its normalized belief by `bhat_i = q_i / M`.
The denominator is **M, not 2^30**, unless their equality has been established.
Assume a guaranteed error bound `||b-bhat||_1 <= epsilon`.

For row/action `a`, let `alpha_a` be its ideal value vector and `ahat_a` the
vector decoded from the actual Q24 table. Assume
`||alpha_a-ahat_a||_infinity <= delta_a`. This second assumption is about value
semantics, not merely serialization. Exact Q24 admission gives zero conversion
error relative to the admitted stored F32 table. It does not by itself prove
that the table equals an ideal planning solution or real-world utility.

The belief coordinate system, model, table semantics, phase, horizon and action
binding must agree. A state or error enclosure cannot be relabeled across a
weight edit that changes that coordinate system or transition/emission model.

## 2. A sharp span-based value interval

Write `span(x) = max_i x_i - min_i x_i`. For any zero-sum vector `v`,

    |x . v| <= span(x) * ||v||_1 / 2.

Proof: subtract the midpoint of the maximum and minimum of `x`; this changes no
dot product with `v`, and bounds every remaining component by `span(x)/2`.
Because both beliefs sum to one, `v=b-bhat` is zero sum. Therefore

    V_a    = alpha_a . b
    Vhat_a = ahat_a . bhat
    eta_a  = span(ahat_a) * epsilon / 2 + delta_a

implies the rigorous interval

    V_a in [Vhat_a - eta_a, Vhat_a + eta_a].

The coefficient term is `delta_a`, not `d*delta_a`, because `b` is a probability
vector. If all decoded coefficients lie in `[-A,A]`, then `eta_a <= A*epsilon
+ delta_a`. For coefficients in `[0,1]`, the radius is at most `epsilon/2 +
delta_a`. Known bounds on ideal utility may further intersect these intervals.

## 3. Sufficient conditions for an action guarantee

Suppose `w` is the row selected by exact native argmax. A sufficient condition
for it to be uniquely optimal among the represented rows is

    Vhat_w - eta_w > max_(a != w) (Vhat_a + eta_a).

A tighter pairwise error enclosure uses `beta_hat = ahat_w - ahat_a`:

    gap_hat(w,a) = Vhat_w - Vhat_a
    zeta(w,a) = span(beta_hat)*epsilon/2 + delta_w + delta_a.

If `gap_hat(w,a) > zeta(w,a)` for every competing action, then every ideal gap is
strictly positive. Replacing strict `>` with `>=` proves weak optimality, but
does not identify a unique ideal winner. A native tie rule does not guarantee
the ideal ordering when the intervals overlap.

For a uniform radius `eta`, the familiar sufficient condition is that the
native top-two margin exceeds `2*eta`. Even without separation, the selected
row has ideal regret at most `eta_w + eta_opt <= 2*eta`, because its native
value is no smaller than the native value of the ideal best represented row.
This is a guarantee within the represented alpha set. It does not establish
optimality over omitted policies or tasks.

For the current integer profile, coefficients encode

    E_ai = (ahat_ai + 8) * 2^24
    S_a  = sum_i E_ai * q_i
    Vhat_a = S_a / (2^24 * M) - 8.

The common offset cancels in a row comparison. Thus the pairwise error enclosure
can be checked using the exact integer margin `S_w-S_a`, compared with
`2^24*M*zeta(w,a)`. Such a checker would be an additional component; the current
exact native argmax alone does not calculate or guarantee `epsilon`.

If alpha rows represent an H-step undiscounted policy with per-step reward
range `rmax-rmin`, their span is at most `H*(rmax-rmin)`. For discount gamma,
replace H by `sum_(j=0..H-1) gamma^j`. This shows why the same belief error can
be harmless for a short terminal head but too large to guarantee a long-horizon value decision.

## 4. Quantization after normalization: the correct local bound

For an exact probability vector `p`, let `Q=2^30`, `q_i=floor(Q*p_i)`,
`M=sum q_i`, and `D=Q-M`. If `M>0`, then

    ||q/M - p||_1 <= 2*D/Q <= 2*(d-1)/Q.

Here `D` is an integer with `0 <= D < d`. To prove the bound, write
`f_i=Q*p_i-q_i`. For D>0, `r_i=f_i/D` is a probability vector and

    p = (M/Q)*(q/M) + (D/Q)*r.

The L1 distance between two probability vectors is at most two. This argument
also shows why using `2D/(Q-D)` is valid but unnecessarily loose. A small mass
deficit proves this local bound only when q actually results from flooring the
specified p; the mass guard alone does not prove closeness to an ideal history.

## 5. The current integer filter has intermediate floors too

The admitted zero-redraw reference first floors prediction, then floors
emission products, then floors the Q30 normalization. One must not apply the
last-section bound to the final floor and ignore the first two.

Let P be the column-stochastic transition, and l the positive emission vector.
For input raw q of mass M, write

    a = P*q; r = floor(a); Mp = sum r; Dp = M-Mp
    u = l*r; U = sum u; v = floor(u); N = sum v; De = U-N
    qnew = floor(Q*v/N); Mnew = sum qnew; Dn = Q-Mnew.

At the genesis step prediction is skipped, so `Dp=0`. Assuming positive Mp
and N, and `m <= l_i <= L`, a valid local normalized error bound is

    rho <= 2*(L/m)*Dp/M + 2*De/U + 2*Dn/Q.

All terms compare the actual rounded step with the ideal filter applied to the
same normalized input q/M. The first term can be tightened to
`2*L*Mp*Dp/(U*M)` by using the actual post-prediction emission evidence.
The emission deficit De need not be an integer; it is in `[0,d)`.
Both Dp and Dn are integer deficits below d for a valid single-floor step.
These are state-local computable bounds, not a statement that an arbitrary
unbounded history remains accurate. If normalization fails, there is no valid
next belief/action to guarantee.

## 6. Propagating an actual error enclosure

For probabilities p,c and positive emission vector l, define
`B_l(p)=l*p/(l.p)`. Then

    ||B_l(p)-B_l(c)||_1
       <= (L / max(l.p,l.c)) * ||p-c||_1
       <= (L/m) * ||p-c||_1.

Proof: for any `f` taking values in `[0,1]`, let
`k = B_l(c).f`. The difference of posterior expectations equals
`(p-c).(l*(f-k))/(l.p)`. The vector in the numerator has span at most L.
Apply the zero-sum span bound and the total-variation dual representation.
Interchanging p and c gives the maximum-evidence denominator.

Let `tau(P)=0.5*max_(i,j)||P[:,i]-P[:,j]||_1`, so prediction contracts L1 by
at most tau. A safe update error enclosure is

    epsilon_t <= min(2, lambda_t*epsilon_(t-1) + rho_t),

with `lambda_t = tau(P)*L/m`. A tighter observable choice replaces m by the
ideal emission evidence computed from the approximate input before the native
intermediate floors. This does not require knowing the ideal latent history.
Unrolling gives a product of the lambda terms multiplying the initial error,
plus each local rounding error multiplied by all subsequent lambda terms.

If a valid uniform `lambda<1` is established, this yields the useful uniform
bound `lambda^t*epsilon_0 + rho*(1-lambda^t)/(1-lambda)`. Without contraction,
the error enclosure can grow to the trivial bound two. One cannot simply multiply
the one-step error by time, let alone identify it with an 80-step observed
maximum on a finite qualification panel.

For a single binary symmetric transition, `tau=|1-2h|`. A static channel has
tau=1. A bank with distinct noncommunicating hypothesis blocks also generally
has global tau=1, even if each block's sign transition mixes. Consequently the
current zero-redraw bank and its static atom do not provide the above uniform
contraction condition merely from their transition design.

## 7. Exact support-loss counterexample

Use one static binary hypothesis: h=0, p=3/4 and prior `(1/2,1/2)`. Feed 24
positive observations followed by 25 negative observations. In the ideal
posterior the final likelihood ratio is `3^(24-25)=1/3`, so the final positive
probability is exactly 1/4.

Under the declared integer recurrence, the negative state first becomes zero
at positive observation 19. With identity transition and strictly positive
likelihoods, that zero is absorbing. The final normalized integer posterior
remains `(1,0)`. Thus the final L1 error is exactly 3/2. For canonical terminal
classification rows `(1,0)` and `(0,1)`, the integer head selects positive,
while the ideal head selects negative; the ideal regret is 1/2. All later
integer states can still have exact mass Q and satisfy the ordinary mass guard.

The value/margin theorem does not fail here: a valid propagated epsilon cannot
be replaced with the tiny one-step floor bound. With epsilon=3/2 the native
margin is insufficient to guarantee the action. The finite qualification's
small observed error therefore cannot be promoted to an arbitrary-history
belief-accuracy or task-action guarantee.

## 8. Interface consequence

An action guarantee requires a history-valid belief error enclosure, a
semantically justified coefficient error, and an actual margin that clears the
resulting interval. Exact integer scoring only closes the arithmetic part.
Maintaining support, using greater precision, bounded-horizon replay or
conservative interval states may support a future repair, but each requires a
new numeric contract and qualification. None is silently added to the frozen
dense64 candidate or to the original native-call evidence by this review.
