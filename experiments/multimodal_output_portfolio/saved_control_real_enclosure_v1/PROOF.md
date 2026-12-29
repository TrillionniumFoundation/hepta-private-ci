# Outward numerical bounds for saved multitarget NDU controls

Status: a new analytical/implementation stage. No numerical enclosure result is asserted by this document. The first fixed menu consists of the four original saved controls M0--M3 from the completed multitarget qualification; it makes no new control solve or training update.

## Exact target and input interpretation

The mathematical target uses each recorded binary64 profile/control number as its exact dyadic rational. Event probabilities are the declared positive integer event weights divided by their integer sum. This distinguishes the intended finite law from an intermediate rounded probability array. All recorded controls must satisfy the budget inequalities in exact rational arithmetic.

The verifier reevaluates the actual same-target forward and its full twenty-coordinate control gradient. Saved implicit-root values are candidate root centers. Saved residuals, objective values, gradient arrays, and observed gaps are comparison data; they are not premises of an enclosure.

## Fixed-point interval arithmetic

Use endpoints \(l/2^P,u/2^P\), with \(P=160\), and exact integer arithmetic.
For addition and subtraction, endpoint arithmetic is exact. For multiplication,
compute all four integer endpoint products, divide the minimum by \(2^P\) with
floor and the maximum with ceiling. For division by an interval excluding zero,
use the four endpoint quotients with exact outward integer division. Squaring
uses a zero lower endpoint when the input interval crosses zero.

For a nonnegative interval, the lower square-root endpoint is
\(\lfloor\sqrt{l\,2^P}\rfloor\). The upper endpoint is
\(\lceil\sqrt{u\,2^P}\rceil\). Integer square root followed by an exact-square
comparison computes these values without a floating-point square root.

Every operation therefore contains its real result. Induction on the expression
graph proves containment for any admitted finite composition. Denominator and
domain checks fail explicitly when containment cannot establish a required sign.
The core counts explicit interval/series checkpoints and checks the bit sizes of their integer arguments. These counters are not a count of every Python bigint instruction. The execution owner separately bounds file bytes and elapsed time and retains completed per-case results, Work counters and the first failure. Local root records inside a core call that raises before returning are not guaranteed to have been retained.

## Exponential and log-cosh

For \(0\leq t\leq1/4\), use the fixed degree-32 exponential sum
\[
 S_{32}(t)=\sum_{n=0}^{32}t^n/n!,
 \qquad
 0\leq e^t-S_{32}(t)
 \leq\frac{t^{33}/33!}{1-t/34}.
\]
The successive tail ratios are at most \(t/34\), which proves the geometric
tail bound. Evaluate the polynomial and upper tail by outward intervals.
For larger nonnegative arguments, halve a fixed input until it is at most
one quarter, apply this formula, and square back. Negative arguments use the
reciprocal of the positive result. Exponential is monotone, so interval inputs
can use independently enclosed endpoint values. A declared argument limit
bounds the number of halvings.

For \(0\leq x\leq1\), put \(r=x/(2+x)\), so \(0\leq r\leq1/3\). Then
\[
 \log(1+x)=2\sum_{n=0}^{63}\frac{r^{2n+1}}{2n+1}+R,\qquad
 0\leq R\leq\frac{2r^{129}}{129(1-r^2)}.
\]
This follows by integrating the geometric expansion of \(1/(1-r^2)\);
bounding all remaining denominators by 129 gives the displayed remainder.
It also gives an enclosure of \(\log2\) by setting \(x=1\).

For \(v\leq0\), evaluate
\[
 \log\cosh v=\log(1+e^{2v})-v-\log2,\qquad
 \tanh v=-\frac{1-e^{2v}}{1+e^{2v}}.
\]
Known nonnegativity of log-cosh may intersect its enclosure with \([0,\infty)\).
All series lengths are fixed before evaluation; no precision or tolerance is
changed after seeing a result. No system-libm exponential/log/tanh is used to
establish the bounds.

## Implicit-root residual enclosure

Let \(H(v)=av+b\log\cosh v\), where \(a=1+\Delta\rho\),
\(b=\Delta\lambda\), and \(c=a-b>0\). Then \(H'(v)\geq c\) for all real \(v\).

Suppose an interval \(R\) contains the exact right-hand side and an interval
\(E\) contains \(H(\widehat v)-R\). If \(\epsilon\) is an upper bound for
\(\max(|\inf E|,|\sup E|)/c\), monotonicity and the mean-value theorem imply
\[
 K(R)\subseteq[\widehat v-\epsilon,\widehat v+\epsilon].
\]
Here \(K=H^{-1}\), and \(K(R)\) denotes all roots for right-hand sides in \(R\).
No new Newton iteration, root search, or trust in the saved residual is needed.
A nonpositive exact right-hand side allows intersection with \((-\infty,0]\).

Apply this successively to the four saved late roots and the saved outer root.
Reevaluate quality curves, costs, moments, and driver from their input enclosures.
Use the nonnegative pairwise variance identity
\[
 \operatorname{Var}_p(Y)=\sum_{i<j}p_ip_j(Y_i-Y_j)^2
\]
for normalized exact event weights. The mean, risk scale, event partials,
late inverse slopes and outer inverse slope then give interval control, initial-state,
and alpha partial gradients of the same real forward.

## Full support-gap enclosure

For an exact feasible recorded control \(q=(x,y_1,\ldots,y_4)\), let intervals
\([l_k,u_k]\) contain the true full control gradient. The support function is
\[
 \sigma_Q(g)=
 \max\{\max_i(g_x)_i,\ \sum_j\max(0,\max_i(g_{y_j})_i)\}.
\]
Evaluate this expression and \(g^\top q\) by intervals. If the resulting
gap interval is \([L_\Gamma,U_\Gamma]\), intersect its lower endpoint with
zero because \(q\in Q\), and set
\(\overline\Gamma=\max(0,U_\Gamma)\).
Concavity then proves
\[
 0\leq\max_{q'\in Q}V(q')-V(q)\leq\overline\Gamma.
\]
The original 1e-8 observed acceptance threshold remains a separately reported
comparison. The new stage reports whether the independently enclosed upper gap
also meets that threshold; it retains failures without changing the menu.

When all control-gradient upper bounds are nonpositive and \(q=0\), the exact
support gap is zero. Such a result proves global optimality of zero service
within this declared two-date control model. It does not identify zero service
with an immediate-stop action having a different timing/utility definition.

## Connection to the explicit encoder bound

The independent mixed-Hessian derivation uses \(\eta=(z,\alpha)\), constants
\(\mathcal L\) and \(\mu_F>0\), and proves
\[
 \|\partial_\eta V(q,\eta)-\nabla_\eta\max_{q'}V(q',\eta)\|
 \leq\mathcal L\sqrt{\Gamma/(2\mu_F)}.
\]
The same outward arithmetic can produce an upper bound for \(\mathcal L\),
a positive lower bound for \(\mu_F\), and a bound on the saved partial-gradient
error. This gives a fully explicit, conservative machine-level inequality.
If positivity cannot be established, that bound is unavailable rather than
silently replacing its denominator or precision.

## A direct true-objective improvement criterion

A large worst-case gradient bound need not prevent a useful comparison of
two parameter updates. At a fixed parameter \(\theta\), suppose the saved
feasible control has value enclosure \([L_\theta,U_\theta]\) and gap upper
bound \(\overline\Gamma_\theta\). The exact optimized value obeys
\[
 \Phi(\theta)\in[L_\theta,U_\theta+\overline\Gamma_\theta].
\]
Therefore
\[
 L_{\theta_{\rm new}}>
 U_{\theta_{\rm old}}+\overline\Gamma_{\theta_{\rm old}}+\delta
\]
proves \(\Phi(\theta_{\rm new})-\Phi(\theta_{\rm old})>\delta\).
This criterion uses the same true law, targets, costs, and admissible control set.
It requires no convexity in neural parameters and no unproved global Lipschitz
constant for the neural optimizer.

For several fixed public contexts with nonnegative normalized context weights,
take the weighted sums of the lower and upper value bounds. Keep each context's
conditional event law separate. A forecast-law change, altered objective, or
different physical cost convention invalidates this particular comparison.

This analytical update criterion is not retroactively inserted into the already
frozen shared-encoder SGD experiment. Its first use on those saved trajectories
would be a separately fixed postprocessing stage, with no checkpoint reselection.
