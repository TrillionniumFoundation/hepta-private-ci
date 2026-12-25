# When a shared output shock makes feedback worth paying for

A controller that predicts the mean and covariance of the four head returns can still choose the **wrong direction**. It also needs their conditional covariance with the evolving state that determines joint delivery quality. In the example below every open-loop optimum is an equal split. Feedback raises utility from 0.239940 to 0.267054. With two calibration observations and eight blocks per decision, using the most likely covariance sign *reduces* utility to 0.233189. Integrating uncertainty into the decision instead gives 0.241567. These numbers refer to an exactly specified stochastic model, with calibration costs settled separately.

The [Hepta NDU specification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f467abbd6d64bf4c939010d2f0863499f3fd09c/docs/learning/NDU_FBSDE_SPEC.md) separates task state, preference, external objective, observation law and budget. We take its scalar exponential specialization with constant preferences. [V8](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9baf6fcbb332b3cfdbb7db47e6e487de31d2637/experiments/multimodal_output_portfolio/v8/merton/README.zh-CN.md) solves switch-dependent jump costs. [V9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e9baf6fcbb332b3cfdbb7db47e6e487de31d2637/experiments/multimodal_output_portfolio/v9/ndu.md) introduces distribution constraints. Here we isolate a continuously observed factor, give an explicit bound for reallocating integer blocks on a finite clock and solve an identification problem for that factor.

## 1. From encoder to forward law and backward utility

An encoder initializes context, decoded drafts, cell memory, current alignment phase $x_0$, immutable objective $J$, preference $P_0$, and budget. Assume the visible phase and remaining time summarize the relevant opportunities conditional on the context. The four heads in order are text, audio, image and video. Reserve the cost of mandatory drafts, validation and delivery first. Over normalized time $[0,T]$, one unit of optional capacity per unit time is split into predictable fractions $a\ge0,\ \mathbf1^\top a=1$. The residual budget is $T-t$. Every block within an interval sees the same vector of head innovations. Fractions therefore scale exposure linearly. A single categorical draw with probabilities $a$ or four independent clocks running for fractions $a_i$ have different variance laws.

Let $R$ be four incremental improvements in a common externally defined score, $X$ a phase on the circle, and $Q$ accumulated quality. In the available filtration $W$ is standard Brownian motion. Conditional on frozen context,

$$
dR=\mu\,dt+\sigma\,dW,\qquad
dQ=a^\top dR,\qquad
dX=b\,dt+\ell^\top dW,\qquad Q_0=0.
$$

The state law deliberately has no feedback from $a$ into the phase drift. The joint law of $Q,X$ does depend on $a$. Put $\Sigma=\sigma\sigma^\top\succ0$, $C=\sigma\ell$, $d=\ell^\top\ell>0$. The coefficients are constant. The fixed terminal objective is $Q_T+g(X_T)$ for a bounded smooth periodic $g$. $Q$ may be observed only at settlement since it drops out of the action rule. The phase is observable at every permitted decision time. No oracle measurement of an unrealized head is used at inference.

For $\gamma>0$ maximize conditional exponential certainty equivalent $-\gamma^{-1}\log E_t e^{-\gamma(Q_T+g(X_T))}$. Its tower property follows by exponentiating. At fixed policy the positive conditional exponential moment is a martingale. Taking its negative scaled log gives $dU=(\gamma/2)\|Z\|^2dt+Z^\top dW$ under Brownian representation, hence NDU driver $f=-\gamma\|Z\|^2/2$. This is an unbounded analytic model with finite exponential moments. Deploying via bounded Q32 projection would change its equations. Likewise, variable preferences, paid interventions, spikes or resets require their own transition and boundary rules.

### Proposition 1. Explicit feedback with incompletely hedgeable noise

Write the optimum as $Q_t+v(\tau,X_t)$ for $\tau=T-t$. Define

$$
H=\Sigma^{-1}-\frac{\Sigma^{-1}\mathbf1\mathbf1^\top\Sigma^{-1}}
{\mathbf1^\top\Sigma^{-1}\mathbf1},\quad
a_0=\frac{\Sigma^{-1}\mathbf1}{\mathbf1^\top\Sigma^{-1}\mathbf1}+\gamma^{-1}H\mu,\quad
F(a)=\mu^\top a-\frac{\gamma}{2}a^\top\Sigma a .
$$

These expressions specify linear solves. Let $r=d-C^\top H C\ge0$, $\kappa=\gamma r/d$ and $b_*=b-\gamma a_0^\top C$. Indeed $0\preceq H\preceq\Sigma^{-1}$ and $\sigma^\top\Sigma^{-1}\sigma$ is an orthogonal projector. Suppose $a_{0i}\ge |(HC)_i|\|g'\|_\infty$ for every head. Then for $N\sim\mathcal N(0,1)$

$$
v(\tau,x)=\tau F(a_0)-\kappa^{-1}\log E\exp[-\kappa g(x+b_*\tau+\sqrt{d\tau}N)],
\qquad a^*(\tau,x)=a_0-HC\,v_x(\tau,x).
$$

At $\kappa=0$ replace the negative log term by $E g$. This policy is optimal among all predictable simplex policies, unique up to time-probability null sets. At the optimum $Z=\sigma^\top a^*+\ell v_x$.

**Proof.** The Hamiltonian for the remaining time variable is

$$
v_\tau=bv_x+\tfrac d2v_{xx}
+\max_a\left\{ F(a)-\gamma a^\top C v_x-\tfrac{\gamma d}{2}v_x^2\right\},
\qquad v(0,x)=g(x).
$$

The mixed Hessian of $Q+v$ vanishes, but its exponential transform produces the cross term $-\gamma a^\top C v_x$. Maximization on the affine hyperplane gives $a^*$ by completing the square. The resulting equation is $v_\tau=F(a_0)+b_*v_x+(d/2)v_{xx}-(\gamma r/2)v_x^2$. The exponential of $-\kappa(v-\tau F(a_0))$ solves the linear drift-heat equation, giving the formula. The derivative $v_x$ is a positively weighted average of $g'$, so the sufficient condition ensures feasibility. If it fails one must check the actual shares and, where a face binds, solve the constrained equation with the appropriate active set.

For any admissible policy, let $D_t=\exp[-\gamma(Q_t+v(T-t,X_t))]$ and $z_t=\sigma^\top a_t+\ell v_x$. Itô's formula gives

$$
\frac{dD_t}{D_t}=\tfrac{\gamma^2}{2}
 (a_t-a^*)^\top\Sigma(a_t-a^*)dt-\gamma z_t^\top dW_t .
$$

The stochastic exponential with integrand $-\gamma z$ has expectation one since $z$ is bounded. Use it as the density of $\mathbb P_a$ relative to the original law. Integrating gives the exact policy loss

$$
v(T,x_0)-U_0^a=\gamma^{-1}\log
 E_{\mathbb P_a}\exp\!\left[\tfrac{\gamma^2}{2}
 \int_0^T\|a_t-a^*(T-t,X_t)\|_\Sigma^2dt\right].
\tag{1}
$$

Here $\|u\|_\Sigma^2=u^\top\Sigma u$. Positivity and equivalence of measures prove both optimality and uniqueness. The identity values policy errors under a *tilted* law. Unweighted training mean square error cannot simply be substituted.

## 2. A solvable four-head benchmark

Set $T=1$, $x_0=b=0$, $\gamma=2$, $\mu=\mathbf1$, $\Sigma=I+\mathbf1\mathbf1^\top/4$, $d=1$, and

$$
C=s c,\quad s\in\{-1,+1\},\quad c=(1,-1,2,-2)^\top/\sqrt{20},
\qquad g(x)=-\log\frac{1-\epsilon\cos x}{1-\epsilon},\qquad\epsilon=0.4 .
$$

A realization uses four independent head shocks, an independent common shock of loading $1/2$ on every head, and an independent phase shock. The phase loadings are $s c$ on the head shocks, zero on the common shock and $1/\sqrt2$ on its own shock. These are design parameters. The phase measures temporal alignment, with zero penalty for perfect alignment.

Here $a_0=\mathbf1/4$, $HC=C$, $F(a)=1/2-\|a-a_0\|^2$, $r=1/2$, $\kappa=1$. The derivative bound $G=\|g'\|_\infty=\epsilon/\sqrt{1-\epsilon^2}$ makes all shares exceed .05. With $z=\epsilon e^{-\tau/2}$,

$$
v(\tau,x)=\tau/2-\log\frac{1-z\cos x}{1-\epsilon},
\qquad a^*(\tau,x)=a_0+s c\frac{z\sin x}{1-z\cos x}.
$$

The same return distribution requires opposite adjustments in the two worlds. Ignoring the cross term yields equal shares in both.

Define the unnormalized settlement moment

$$
D_h(x)=1+\epsilon^2/2-2\epsilon e^{-h/2}\cos x
 +(\epsilon^2/2)e^{-2h}\cos(2x).
$$

It equals $E(1-\epsilon\cos(x+\sqrt h N))^2$. A deterministic schedule has terminal moment
$e^{-1+2\int\|a-a_0\|^2dt}D_1(-2\int a^\top Cdt)/(1-\epsilon)^2$
by joint Gaussian tilting. Since $D_h'(x)=2\epsilon\sin x(e^{-h/2}-\epsilon e^{-2h}\cos x)$ is positive for $0<x<\pi$, both factors are minimized at equal shares. Mixing complete schedules independently cannot improve this. The exact gain over **all** such schedules is

$$
\tfrac12\log\left(1+\frac{\epsilon^2(1-e^{-1})^2}
 {2(1-\epsilon e^{-1/2})^2}\right)=0.0271140620\ldots
$$

## 3. Integer execution and a uniform loss bound

Use $n$ intervals of length $h=1/n$, $M$ concurrent, equal-weight blocks each. The feasible set $\mathcal A_M$ consists of simplex shares with $Ma_i$ integral. Each interval consumes exactly $h$. For known $s$ the **exact** backward recursion in utility coordinates is

$$
V_0=g,\qquad
V_{k+1}(x)=\max_{a\in\mathcal A_M}
\left[hF(a)-\tfrac12\log E e^{-2 V_k(x-2h a^\top C+\sqrt h N)}\right].
\tag{2}
$$

Exponential tilting of the joint Gaussian increments shifts the phase mean by $-2h a^\top C$ and contributes $hF(a)$. The physical phase process still has zero drift. Conditioning on each current state and minimizing the next moment proves (2) by induction. All count assignments with the same $a^\top C$ share a transition, so we retain only the smallest norm in each exposure class. For $M=32$ this reduces 6,545 count vectors to 129 actions with no value loss.

### Proposition 2. Clock and block resolution

Even without solving (2), at each boundary take the current continuous optimum, round it to the nearest legal counts in Euclidean norm, and hold for one interval. Define

$$
K_x=\frac{\|c\|\epsilon}{1-\epsilon},\quad
K_t=\frac{K_x}{2(1-\epsilon)},\quad B=2(\|c\|_\infty+G),
\quad R=\left[\frac1M+(K_t+B K_x)\frac h{\sqrt3}+K_x\sqrt{\frac h2}\right]^2 .
$$

Then

$$
0\le v(1,0)-V_n(0)\le v(1,0)-U_0^{\rm hold}
\le\frac n2\log\left[1+(e^{4h}-1)\min(1,R/2)\right]
=O(h+M^{-2}).
\tag{3}
$$

**Proof.** The fractional parts of $Ma^*$ lie in a unit box with integral coordinate sum. Its vertices are binary since two fractional entries permit a compensating perturbation and a lone fractional entry is impossible. Convex decomposition gives a rounding with those fractions as inclusion probabilities. Its expected squared count error is at most $4/4=1$, so the nearest deterministic solution has share error at most $1/M$. Taking the largest fractions first minimizes the sum of squared rounding errors.

The feedback map has derivative bounds $K_x,K_t$ by differentiation and $|\cos x-z|\le1-z\cos x$. Under the tilted law in (1), the lifted phase has diffusion variance rate 1 and drift $-2(C^\top a+v_x)$ bounded by $B$. Conditional on the interval start, at elapsed time $u$ the root mean square policy error is at most $1/M+(K_t+B K_x)u+K_x\sqrt u$. Minkowski's inequality on the uniform time interval gives an expected integrated squared error at most $hR$. On the simplex tangent space $\Sigma$ acts as identity and the squared distance never exceeds 2. The secant bound for $e^{2y}$ on $[0,2h]$ bounds each conditional factor in (1) by $1+(e^{4h}-1)\min(1,R/2)$. Iterated conditioning proves (3), without independence between intervals.

At 64 intervals and 32 blocks this analytical bound is below the gain over every preset schedule. Thus integer execution can beat the open-loop optimum even without relying on numerical grid accuracy. The proof requires divisible output work with common shocks and an exact phase observation. An indivisible token or a learned phase with unknown error requires a separate comparison.

## 4. Learning the cross term when equal-share logs are uninformative

Take two half intervals and $4\mid M$. Fix the first action to the equal split. The second may depend on the entire observed aggregate history and independent calibration data. Suppose the only unknown is $s$. Under equal allocation, the aggregate $Q$ and phase increments have zero covariance and are independent Gaussians. Their whole path law, including the settlement score, is identical in the two worlds. Any number of such aggregate logs leaves a symmetric prior unchanged. This premise would change if the logs contained individual head outcomes.

### Proposition 3. No robust improvement from uninformative logs

For a second action $a$, put $u=\|a-a_0\|^2$, $z=a^\top c$, and $D=D_{1/2}$. Conditional on phase $x$, the two second-stage moments after removing their common positive factor are

$$
P_a(x)=e^uD(x-z),\qquad N_a(x)=e^uD(x+z).
$$

Write $D(x)=1.08-A\cos x+B_2\cos(2x)$, with $A=.8e^{-1/4}$ and $B_2=.08e^{-1}$. Since $z^2\le u/2$,

$$
\tfrac12[D(x-z)+D(x+z)]\ge D(x)-(A/2+2B_2)z^2
\ge D(x)(1-.4u).
$$

The last inequality uses $D(x)\ge(1-.4e^{-1/4})^2$, $e^{-1/4}<.78$ and $e^{-1}<.37$. For $0<u\le.75$, $(1+u)(1-.4u)>1$. Thus under equal prior the conditional average moment strictly increases whenever the action changes. Integrate over the common first-stage history including any independent randomization. A policy changing the action with positive probability must lose in at least one world. Equal shares are minimax for this information structure.

### Proposition 4. Two directional observations and a calibrated decision rule

In a separate training experiment allocate to head 3 alone twice, on independent trajectories of known duration. Record the **unwrapped** phase change and head-3 quality change. Center by their known means and divide by their known standard deviations. Each pair $(X_i,Y_i)$ is standard bivariate normal with correlation $s\rho$, $\rho=c_3/\sqrt{1.25}=.4$. The log likelihood ratio favoring the positive world is

$$
L=\frac{2\rho}{1-\rho^2}\sum_{i=1}^2 X_iY_i .
$$

The optimal count rule for the symmetric prior minimizes $pP_a(x)+(1-p)N_a(x)$, $p=1/(1+e^{-L})$. The equal first action leaves the physical posterior unchanged, and its past utility factor is common to the alternatives. Minimization therefore precedes averaging over the observed training sample. Interchanging heads 1 and 2 and heads 3 and 4 changes the sign of $z$ at fixed cost. Choosing mirror actions for opposite $L$ makes the two ex ante risks equal, so the Bayes rule is minimax. The probability of $L=0$ is zero. A fixed policy index within a tied cost/exposure class has the same moment.

**Strict gain with an explicit fallback.** Consider only moving one block between heads 3 and 4. For $x\in[0,\pi]$ let $\delta=4/(M\sqrt{20})$, $g_+=D(x)-e^{2/M^2}D(x-\delta)$ and $r_-=e^{2/M^2}D(x+\delta)-D(x)$. Reflect the action for negative phases. If $0<g_+<r_-$ and $|L|>\log(r_-/g_+)$, take the direction favored by $L$. Otherwise retain equal shares.

Under $s=+1$, rotating each pair to normalized sum and difference gives
$L=\rho\chi^2_2/(1-\rho)-\rho\widetilde\chi^2_2/(1+\rho)$ with independent terms. Consequently for $t\ge0$,

$$
\Pr_+(L>t)=.7e^{-3t/4},\qquad \Pr_+(L<-t)=.3e^{-7t/4}.
$$

At the threshold the reduction in conditional moment averaged over training samples equals $.4g_+(g_+/r_-)^{3/4}>0$. By symmetry the result holds in the other world. For $M=8,x=1.2$, the three quantities $D(x),e^{2/M^2}D(x-\delta),e^{2/M^2}D(x+\delta)$ lie respectively in $(.832,.833),(.798,.799),(.923,.924)$. These coarse inequalities also follow by bounding $\sqrt{20}$ between 4.47213 and 4.47214 and using degree-18 Taylor bounds for cosine and exponential at zero. By continuity the gain holds on a phase interval of positive probability. The full posterior count rule can only improve the prior-averaged moment and equalizes the two risks. This proves a strict improvement in both worlds before charging calibration cost. A single realized training sample can still choose the wrong sign.

**Integration without training Monte Carlo.** At fixed $x$, positive $L$ contributes density $.525 e^{-3L/4}$ under the positive world. For negative $L$ reflect the actions. Its density then contributes $.525e^{-7|L|/4}$ multiplying the opposite moment. With $y=e^{-|L|}$ the total moment becomes

$$
.525\int_0^1 y^{-1/4}\min_{a\in\mathcal A_M}\{P_a(x)+yN_a(x)\}\,dy .
$$

For a line active on $[l,r]$ the contribution is $.7P_a(r^{3/4}-l^{3/4})+.3N_a(r^{7/4}-l^{7/4})$. The most-likely-sign plug-in instead minimizes $P_a$ for every $y$. It pays for its mistakes with probability .3. Finally integrate over the wrapped $N(0,1/2)$ phase and apply $1/2-\tfrac12\log[\mathrm{moment}/(1-\epsilon)^2]$. This averages exponential moments **before** taking logs.

## 5. Numerical checks and deployment consequences

Run [control_check.py](control_check.py) with Python 3.10+, NumPy and SciPy. Keep assertions enabled. The program includes the online function `choose_second` for the two-observation rule. [Saved outputs](control_results.json) include 22 grid solves and four calibration integrations.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B control_check.py
~~~

Known sign, optimizing every step of (2), utility higher is better. These are floating-point estimates with 8,192 phase nodes.

| Intervals | 4 blocks | 8 blocks | 16 blocks | 32 blocks |
|---:|---:|---:|---:|---:|
| 1 | .239940 | .239940 | .239940 | .239940 |
| 2 | .242122 | .250157 | .252632 | .253018 |
| 4 | .245364 | .255787 | .259181 | .259875 |
| 16 | .248274 | .260134 | .264144 | .265026 |
| 64 | .249041 | .261262 | .265389 | .266304 |

The finite-difference PDE residual was below $4\times10^{-8}$. Each Gaussian increment is binned to its nearest phase node, with tail clipping beyond ten standard deviations. Circular correlation uses FFT and is checked against direct sums. For $J$ nodes an exact-arithmetic root discretization bound is
$n[G\pi/J+(e^{2G\pi}-1)\Phi(-10)]$.
Indeed translation and entropic aggregation preserve the Lipschitz constant $G$. Nearest rounding changes utility by at most $G\pi/J$. The clipped tail has mass at most $2\Phi(-10)$ and the ratio of largest to smallest future moment is at most $e^{2G\pi}$. The log perturbation bound and nonexpansion give the result. This conservative bound is .010712 at the finest time resolution in the table. Independently, (3) bounds the *actual integer optimum* within .007277 of the continuous value at 64 intervals and 32 blocks. Neither bound includes floating-point roundoff.

Under the two-probe training experiment the first decision is fixed equal and the second is optimized. The opposite-sign column uses a deliberately reversed sign. The posterior column integrates the complete menu. All entries use the same ex ante objective.

| Blocks | Equal | Known sign | Opposite sign | Most likely sign | Posterior | One-block gate |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | .239940 | .242122 | .193333 | .226979 | .240036 | .240036 |
| 8 | .239940 | .250157 | .195701 | .233189 | .241567 | .241544 |
| 16 | .239940 | .252632 | .201076 | .236599 | .242600 | .242004 |
| 32 | .239940 | .253018 | .199438 | .236332 | .242970 | .241520 |

The phase integral uses adaptive quadrature over the circle after summing wraps from $-3$ through 3, with omitted Gaussian mass below $10^{-100}$. The largest estimated quadrature error in moment units was below $2\times10^{-10}$, a numerical diagnostic. Independent 65,536-node Bellman solves for 4 and 8 blocks choose equal first counts at the origin and agree with the known-sign integral to within $10^{-7}$.

The [native HIA implementation](runtime/posterior.md) proves a further reduction for the eight-block posterior problem. Only five count vectors need to be compared for any phase and any posterior. The native selector checks the posterior and signed gains, scores the actions and returns the four counts. Its quantization analysis is separate from approximation of a real generator.

**Engineering implications.** Measure conditional cross moments between head improvements and the next observable state increment. Equal-share aggregates can erase the very term driving control. An experimental design must span feasible contrasts. For this one-sign model, two independent standardized pairs suffice for the stated ex ante comparison. In a deployment using one controller across many requests, validate across independent calibrations and report variation across calibrations. A guarantee for expected moments across calibrations does not imply a guarantee conditional on one fitted model.

If calibration costs $c_p$ utility units per probe and a per-request objective allocates that bill evenly across $R$ uses, the eight-block posterior gain survives only if $2c_p/R$ plus any extra online cost is below approximately .001626. A hard per-path budget must also reserve the expense before inference. For a different joint objective over the whole deployment one must retain the common calibration uncertainty across requests.

For Hepta, a learned stem can propose phase and uncertainty, a separate critic can estimate the registered cross moments, and the count rule can provide targets for a fast selector. The host must reject unaffordable masks and stale observations. If instrumented work shows variance scales with time shares rather than squared exposures, or phase changes are endogenous to reallocations, fit the action-conditioned joint transition and recompute its Bellman rule. The analytic solution is a reference for testing the implementation. It provides no measured foundation-model quality improvement.

### Background

- R. C. Merton, [Optimum Consumption and Portfolio Rules in a Continuous-Time Model](https://doi.org/10.1016/0022-0531%2871%2990038-X), *Journal of Economic Theory* 3, 373–413, 1971.
- D. Duffie and L. G. Epstein, [Stochastic Differential Utility](https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf), *Econometrica* 60, 353–394, 1992.
- R. A. Howard and J. E. Matheson, [Risk-Sensitive Markov Decision Processes](https://doi.org/10.1287/mnsc.18.7.356), *Management Science* 18, 356–369, 1972.
