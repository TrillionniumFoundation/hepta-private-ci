# From finite-maturity rollover to a differentiable oscillator

Two separate questions matter here. Can a continuous signal encode a first passage? Can a neuron with that signal generate recurrent crossings? The first follows from the killed diffusion. The second needs a feedback law and recovery state. This note gives an explicit construction, including a gain range where crossings follow from the equations.

The source is Z. He and W. Xiong, [Rollover Risk and Credit Risk](https://doi.org/10.1111/j.1540-6261.2012.01721.x), *Journal of Finance* 67(2), 391–430 (2012), [authors' copy](https://www.princeton.edu/~wxiong/papers/rollover.pdf). Equations (1)–(4), (6)–(8), (11)–(12) and Appendix (A1)–(A7) specify the financial model. Sections 1–2 below rederive its pricing functions via a killed resolvent. The two-drive readout, dynamics, stability and edit analysis in Sections 3–7 are proposals for this implementation.

## 1. One stationary source, several horizons

Use annualized rates $r,\delta>0$, volatility $\sigma>0$, liquidity premium $\lambda=\xi k\ge0$, recovery $\alpha\in[0,1]$, tax benefit $\pi\in[0,1)$ and maturity $m>0$. The total principal and annual coupon are $P>0$ and $C\ge0$. Write $p=P/m$, $c=C/m$, $R=r+\lambda$, $A=\sigma^2/2$, $\mu=r-\delta-A$ and $a=\mu/\sigma^2$. The bond has finite maturity. The stationary equity has no fixed terminal date.

For a fixed candidate barrier $B$ the log margin $x=\log(V/B)$ evolves under the pricing measure as $X_t=x+\mu t+\sigma W_t$. Let $\tau=\inf\{t\ge0:X_t\le0\}$. For $q\ge0$ set $z_q=\sqrt{a^2+q/A}$, $s=\sigma\sqrt m$. With $\Phi,\phi$ the standard normal CDF and density, write

$$
H_q(x)=\mathbb E_x[e^{-q\tau}\mathbf1_{\tau\le m}]
= e^{-(a+z_q)x}\Phi(z_q s-x/s)
 + e^{-(a-z_q)x}\Phi(-z_q s-x/s),\qquad x>0.
$$

Indeed the drifted Brownian first-passage density at $t$ is $x\exp[-(x+\mu t)^2/(2\sigma^2t)]/(\sigma\sqrt{2\pi t^3})$. Differentiating the right side with respect to $m$ gives this density times $e^{-qm}$, with zero limit as $m\downarrow0$. Set $H_q=1$ for $x\le0$. The paper's $F$ and $G$ in Eq. (8) at new issuance are $H_0$ and $H_R$. The bond earns coupons up to $\min(m,\tau)$, pays $p$ on survival, and recovers $\alpha B/m$ on hitting. Its price is therefore

$$
d_B(x,m)=c/R+D(1-H_0)+QH_R,\qquad
D=(p-c/R)e^{-Rm},\qquad Q=\alpha B/m-c/R .
$$

The running equity source and interior equation in log coordinates become

$$
f_B(x)=\delta B e^x-K-D H_0+Q H_R,\qquad
K=(1-\pi)C+(p-c/R)(1-e^{-Rm}),
$$

$$
(r-\mathcal L)E=f_B,\qquad
\mathcal L=A\partial_{xx}+\mu\partial_x,\qquad
E(0)=E_x(0+)=0,\qquad E(x)=O(e^x).
$$

Here $x=0$ means $V=B$, so $E_x(0+)=B E_V(B+)$. Both contact equations apply to equity. The first-passage probability has its own boundary condition.

## 2. An alternative closed form and the endogenous barrier

Let $\kappa=a+z_r>0$, $\eta=z_r-a>1$, $L_r(x)=e^{-\kappa x}=\mathbb E_x[e^{-r\tau}]$ and

$$
\mathcal R_r g(x)=\mathbb E_x\int_0^\tau e^{-rt}g(X_t)\,dt .
$$

The two characteristic exponents are $-\kappa$ and $\eta$. The growth condition excludes $e^{\eta x}$ and zero value fixes the other coefficient. Thus the killed solution is unique for a fixed $B$. Direct substitution gives $\mathcal R_r1=(1-L_r)/r$ and $\delta\mathcal R_r e^x=e^x-L_r$.

**Finite-maturity identity.** By the Markov property and Tonelli, $J_q=\mathcal R_r H_q$ integrates $e^{-rt-q(\tau-t)}$ from $(\tau-m)_+$ to $\tau$ on paths with finite $\tau$. Integrating first in $t$ yields

$$
J_q(x)=\frac{H_q+e^{(r-q)m}(L_r-H_r)-L_r}{r-q},\quad
J_r(x)=-\partial_q H_q\big|_{q=r}+m(L_r-H_r).
$$

If $U_+,U_-$ denote the two displayed terms in $H_q$, then $-\partial_q H_q=x(U_+-U_-)/(\sigma^2z_q)$ at $q=r$. The normal-density derivatives cancel. This resolves the zero-liquidity case without division by zero. Write $j_q=J_q'(0+)$. Combining the four pieces gives

$$
E(x)=B(e^x-L_r)-K(1-L_r)/r-DJ_0+QJ_R ,
$$

$$
\boxed{B=\frac{K\kappa/r+D j_0+(c/R)j_R}{1+\kappa+(\alpha/m)j_R}} .
$$

Each term in $E$ vanishes at zero. The equation for $B$ is exactly $E_x(0+)=0$. To recover Eq. (12) directly, the derivative of the killed Green kernel at the lower endpoint gives

$$
A j_q=\int_0^\infty e^{-\eta y}H_q(y)\,dy
     = b(z_q)+b(-z_q),\quad
b(v)=\frac{\Phi(vs)-e^{(z_r^2-v^2)s^2/2}\Phi(-z_rs)}{z_r+v}.
$$

The last equality follows by integrating each normal CDF term by parts. Use continuity at $v=-z_r$. This $b$ corresponds to the paper's uppercase $B(\cdot)$, with the separate factor $e^{-Rm}$ already in $D$. Since $A\kappa\eta=r$ and $A(1+\kappa)(\eta-1)=\delta$, multiplying the fraction by $A/A$ reproduces Eq. (12). The denominator is positive since $j_q>0$. The implementation requires positive $B$ and $f_B(0)<0$. The sufficient monotonicity conditions used below restrict the neural operating point further.

### Numerical evaluation

The factor $e^{-(a-z_q)x}$ can grow while its normal CDF tends to zero. The implementation uses $U_- = e^{-(x/s+a s)^2/2-qm}\operatorname{erfcx}((z_qs+x/s)/\sqrt 2)/2$ and a scaled tail for $e^{rm}(L_r-H_r)$. At very small $x$ it evaluates the fourth-order one-sided Taylor polynomial from the interior equation, starting with $E''(0+)=-f_B(0)/A$. For $0<|q-r|\le10^{-4}r$ it approximates the divided difference of $H$ by the Simpson average of its rate derivative. The equality case uses the analytic limit. These choices address local cancellation in float64. They give no uniform relative error guarantee for extreme rate, maturity, volatility or log-margin inputs. The theoretical dynamical statements refer to the mathematical functions.

## 3. Which quantities actually paste?

For $F=H_0$, the right derivative at zero is

$$
F'(0+)=-a-|a|\operatorname{erf}(|a|s/\sqrt2)-2\phi(|a|s)/s<0 .
$$

For negative $a$ the strict inequality follows from the Gaussian tail bound $t\Phi(-t)<\phi(t)$ for $t>0$. The left derivative of the immediate-stop extension is zero. Raw $F$ thus has a kink. A put-like signal can be built from independent copies $\tau_1,\tau_2$ with the same starting margin and coefficients. Define

$$
\mathcal C(x)=\frac{E(x)}{B+E(x)},\qquad
\mathcal P(x)=\Pr(\min(\tau_1,\tau_2)\le m)=1-(1-F(x))^2.
$$

Extend $E=0$ at and below contact. Then $\mathcal C(0)=0$, $\mathcal P(0)=1$, and both derivatives match zero. The two-drive interpretation assumes conditional independence. It is an explicit model choice. $\mathcal P$ is a probability, distinct from a traded put's price. Equity has a call-like continuation value. Both output derivatives vanish at contact, which is why a direct margin path through the state matters for training.

For the default coefficients in [hx_reference.py](hx_reference.py), $B\approx1.007850719$, $D>0$, $Q<0$, and $F'(0+)\approx-1.82560$. More generally, $D\ge0$ and $Q\le0$ imply $f_B'(x)>0$ by monotonicity of the discounted first-passage transforms. Differentiating the equity equation gives $E'=\mathcal R_r f_B'>0$ on $x>0$ because $E'(0+)=0$ and the differentiated closed form has growth $O(e^x)$. Thus $E\ge0$, $\mathcal C'\ge0$ and $\mathcal P'<0$ on the interior. These are sufficient inequalities for the following analysis.

## 4. Spontaneous oscillation and the loss of stability

Use the unforced single neuron with $d=.32$, $\beta=.8$, $\epsilon=.4$, $G>0$. Here $G$ is the neural gain and $u$ the recovery state (named `a` in code). Let $L(x)=x+\beta\mathcal C(x)$. The proposed dynamics are

$$
\dot x=L(d)-L(x)-G[\mathcal P(x)-\mathcal P(d)]+u,\qquad
\dot u=\epsilon\{G[\mathcal P(x)-\mathcal P(d)]-u\}.
$$

The first channel opposes displacements from $d$. A declining margin raises panic and decreases $x$ further. Recovery responds more slowly. At equilibrium those last two terms cancel. Since $L'\ge1$, the unique equilibrium is $(d,0)$. The trace and determinant of the linearization are

$$
T=-L'(d)-G\mathcal P'(d)-\epsilon,\qquad
\Delta=\epsilon L'(d)>0,\qquad
G_c=\frac{L'(d)+\epsilon}{-\mathcal P'(d)}.
$$

**Periodic limit sets.** For any finite initial state, $u$ remains bounded because the forcing lies in a bounded interval. The $-x$ leak and bounded channels then bound $x$. When $G>G_c$ the unique equilibrium is a hyperbolic source. A sufficiently small neighborhood has an outward-pointing Lyapunov level set, obtained from the stable reversed linearization. A nonstationary trajectory eventually exits it and cannot return. The Poincaré–Bendixson theorem implies every such trajectory has a periodic orbit as its omega-limit. This argument allows multiple cycles.

**Local bifurcation.** Eliminating $u$ gives

$$
\ddot x+\mathcal D(x)\dot x+\epsilon[L(x)-L(d)]=0,\quad
\mathcal D=L'+G\mathcal P'+\epsilon.
$$

At $G_c$, set $y=x-d$, $v=-\dot x/\omega$, $\omega=\sqrt{\Delta}$. The linear rotation is $(-\omega v,\omega y)$. The second component adds $\epsilon L''y^2/(2\omega)-\mathcal D'yv+\epsilon L'''y^3/(6\omega)-\mathcal D''y^2v/2$ through order three. The planar Hopf coefficient in these coordinates and original time is

$$
l_1=\frac{\mathcal D'L''/L'-\mathcal D''}{16}\bigg|_{d,G_c}.
$$

For example, this follows by integrating the radial equation over one turn. The cubic direct average is $-\mathcal D''/16$ and the quadratic angular-speed correction is $\mathcal D'L''/(16L')$. The quadratic radial self-interaction integrates to zero because its first-order average vanishes. All derivatives here are at $d>0$, in the analytic region. With the default parameters, $L'(d)\simeq1.66636$, $\mathcal P'(d)\simeq-1.53168$, $G_c\simeq1.34908$ and $l_1\simeq-1.59969$. The trace increases through zero. The negative coefficient gives the supercritical case with small attracting cycles just above onset. Those small cycles stay above zero.

**Global decay at the default training gain.** For the default $a<0$ and $t=x/s\ge0$, $-F'\le2\phi(t+a s)/s$ and $1-F\le 2t\phi(0)$. Consequently $-\mathcal P'\le8\phi(0)\sup_{t\ge0}t\phi(t+a s)/s<1.88$, since the maximizing $t$ is $(\sqrt{(a s)^2+4}-a s)/2$. The same bound holds on the plateau. At $G=.65$ one has $\mathcal D\ge1.4-.65\cdot1.88>0$. The function

$$
\mathcal H=\tfrac12\dot x^2+\epsilon\int_d^x[L(y)-L(d)]\,dy
$$

is radially unbounded in $(x,\dot x)$ and satisfies $\dot{\mathcal H}=-\mathcal D\dot x^2$. The only invariant subset with zero dissipation is the equilibrium. LaSalle's invariance principle therefore gives global convergence under zero input and no recurrent coupling.

## 5. A sufficient gain for actual crossings

A stronger statement follows by bounding the descending speed. Assume on $[0,d]$ that $L'\le M$ and $\mathcal P(x)-\mathcal P(d)\ge p_*(d-x)$ for some $p_*>0$. Every nonconstant periodic orbit passes through $x=d$ downwards because integrating the second-order equation over one cycle gives mean $L(x)=L(d)$, and zero speed at $d$ would be the equilibrium. On this descent put $s_1=d-x$, $v(s_1)=-\dot x>0$, $J(s_1)=L(d)-L(d-s_1)$. Then

$$
v(s_1)=v(0)+G[\mathcal P(d-s_1)-\mathcal P(d)]-J(s_1)-\epsilon s_1
-\epsilon\int_0^{s_1}\frac{J(t)}{v(t)}\,dt .
$$

Before a first contact with the line $v=b s_1$, $J(t)/v(t)\le M/b$. At any claimed first contact,

$$
v(s_1)\ge v(0)+(G p_*-M-\epsilon-\epsilon M/b)s_1 .
$$

With $b=\sqrt{\epsilon M}$, the condition $G p_*>(\sqrt M+\sqrt\epsilon)^2$ precludes that contact. Thus the descending leg reaches $x=0$ with negative velocity. A periodic return requires an upward crossing too. At a zero-velocity touch of $x=0$, $\ddot x=\epsilon L(d)>0$, so that touch cannot carry a path from negative to positive $x$.

The following elementary bounds apply to the default model. For $0\le x\le d$, $\mu<0$ and $f_B(x)\le f_B(d)<0$. Hence $E''\ge -f_B(d)/A$, so $E/B\ge c_*x^2$ with $c_*=-f_B(d)/(2AB)$. Solving the initial-value equation with source $-f_B/A$ by convolution with $e^{-ax}\sinh(z_r x)/z_r$, whose derivative is positive, gives

$$
\frac{E'(x)}{B}\le\frac{-f_B(0)}{AB}e^{-ax}\frac{\sinh(z_r x)}{z_r}.
$$

Divide by $(1+c_*x^2)^2$ to bound $\mathcal C'$. This bound increases up to $d$, since $3 c_* d^2<1$ and both $e^{-ax}$ and $\sinh(z_r x)/x$ increase. Evaluating at $d$ gives $M\simeq2.08648<2.12$.

For $a<0$, $F'=-2\phi(x/s+a s)/s-2a U_-$ and $F''=2x\phi(x/s+a s)/s^3-2aF'$. On this interval $\phi(x/s+a s)$ is smallest at $d$ and $x\phi(x/s+a s)$ is largest there, as $d^2/s^2<1$. With $\phi_d=\phi(d/s+a s)$,

$$
-F'\ge 2\phi_d/s-2|a|=:u_*>0,\quad
F''\le 2d\phi_d/s^3=:v_*,\quad
1-F\le 2d\phi(0)/s=:w_* .
$$

Thus $-\mathcal P''\ge2(u_*^2-w_*v_*)>0.45$. Concavity yields $p_*=(1-\mathcal P(d))/d\simeq0.91554>0.90$. Even the rounded outward bounds imply $G=5$ suffices, and the same proof applies to every larger gain. This conservative sufficient condition leaves room for lower-gain crossing orbits.

### Computer-assisted crossing proof at the encoder's excitable gain

**Claim.** For the default financial coefficients, every unforced continuous single-cell trajectory other than the equilibrium approaches a periodic orbit crossing $x=0$ in both directions for every $G\in[1.79,1.81]$. This claim concerns the mathematical channel functions. The verification uses no trajectories, interpolation tables or differential-equation discretization.

[The integer verifier](hx_crossing.py) supplies a 32-vertex polygon $K$ in the $(x,u)$ plane with coordinates in millionths. The vertices were chosen by sampling an auxiliary oscillator with additional damping. Their origin plays no role in the proof. Write $z_0=(d,0)$ and take $Z=(X,U)$ on any edge of $K-z_0$. With consecutive vertices $(x_i,u_i),(x_j,u_j)$ in these relative coordinates, the unnormalized outward normal is $n=(u_i-u_j,x_j-x_i)$. The verifier checks $n\cdot Z>0$ edgewise and a single clockwise winding by counting positive-to-negative horizontal-coordinate transitions. These imply strict angular ordering over one full turn, so the polygon is simple and star-shaped about $z_0$. Its leftmost vertex has absolute $x=-.014850$.

For $0<t\le1$ set $y=d+tX$. Let $c_y,p_y$ denote the secant slopes of $\mathcal C,\mathcal P$ from $d$ to $y$, using derivatives at equality. Write $f_G$ for the two-dimensional vector field in Section 4. Direct cancellation of $t$ gives

$$
\frac{n\cdot f_G(z_0+tZ)}{t}=
 n_1[U-(1+\beta c_y+G p_y)X]+n_2\epsilon[G p_yX-U].
$$

For each side of $d$, partition the distance $|y-d|$ into closed bins $[a_0,b_0]$. Monotonicity from Section 3 bounds both channel values by endpoint evaluations. Interval division then bounds the secants whenever $a_0>0$. On bins touching zero use the mean-value theorem with interval derivatives. For side $\nu\in\{-1,1\}$ a feasible edge point must satisfy $\nu X\ge a_0$. For *fixed* secants and gain the displayed expression is affine along the part of the edge cut out by this inequality. It suffices to lower-bound the two clipped endpoints over the full secant and gain intervals. The code bisects any unresolved bin and fails if the prescribed resolution is exhausted.

Run `python3 hx_crossing.py` with the Python standard library. All comparisons use integer arithmetic on intervals with denominator $10^{20}$. The code bounds square roots by integer square roots and uses Machin's formula with a bounded alternating remainder for $\pi$. It evaluates the exponential and Gaussian CDF by monotonicity at interval endpoints. On $|z|\le3$ the degree-40 exponential remainder is at most $2\cdot3^{41}/41!$. The integrated Gaussian series through term 40 has remainder at most $3(9/2)^{41}/(83\cdot41!)$. Both are smaller than one unit in the last place, included explicitly. All calls check this domain. The resulting 1,598 bins give the uniform lower bound $49057179140689/10^{20}>0$ on the displayed normalized outward component.

Because $n\cdot Z$ is positive and constant on each edge, the radial scale $t$ of the homothetic copy containing a moving point on its boundary obeys $\dot t\ge c_0t$ for a uniform $c_0>0$ up to scale one. At vertices the estimate holds on both incident edges. The piecewise linear radial coordinate is locally Lipschitz, so the almost-everywhere inequality suffices. A nonstationary trajectory inside $K$ must exit it in finite time, and the strictly outward field prevents reentry. A limit set cannot touch its boundary either, by invariance under small backward flow. Boundedness and Poincaré–Bendixson now give a periodic orbit outside $K$. Every periodic orbit of a planar field encloses a stationary point by the index theorem. The only one is $z_0$, so the entire connected polygon lies inside the orbit. In particular its minimum margin is strictly below $-.014850$ and its maximum is positive. The velocity argument above rules out a stationary sign change at contact.

## 6. Continuous and sampled evidence

Run `python3 hx_reference.py` and `python3 hx_dynamics.py` with NumPy and SciPy. The former checks the paper's Eq. (12) wherever the separate quotients are regular, an independent killed Green integral, contact derivatives, homogeneity, zero liquidity, and Eq. (11) by finite differences. The latter uses DOP853 at relative tolerance $10^{-9}$ from $(x,u)=(.35,0)$ with the reference formulas. For oscillatory runs the section is a downward return through $d$. The reported periods come from consecutive section times. The script also checks the recovery-coordinate return error and period change.

| Gain | Last observed period | Last minimum | Last maximum | Continuous outcome in this run |
|---:|---:|---:|---:|---|
| 0.65 | — | — | — | Decay to equilibrium |
| 1.45 | 7.90387 | 0.10033 | 0.54015 | Subthreshold cycle |
| 1.80 | 8.84500 | −0.14867 | 0.81848 | Repeated crossings |
| 5.00 | 13.12954 | −1.83442 | 2.45425 | Repeated crossings |

The period and amplitude estimates are numerical. At gains 1.8 and 5 the crossing property also follows from the respective arguments in Section 5. The contact operation is a plateau in the channels while $x$ continues through zero. This state-based recovery is a neural design choice. A financial path would stop at its first hit.

For an isolated forward Euler update with step $h$, the characteristic matrix is $I+hJ$. The two-dimensional Schur inequalities reduce to $h^2\Delta>0$, $4+2hT+h^2\Delta>0$, and $T+h\Delta<0$. At $h=.38$ the second inequality holds for all $G\ge0$ and the third gives $G<1.18372$ for local stability with the analytic channels. A passive low-pass readout at rate $.65$ adds a triangular eigenvalue $.35$. Recurrent coupling, exogenous input and interpolation change the map. The continuous proof does not automatically apply to the trained discrete network.

### A separate return proof for the sampled excitable neuron

At $G=1.8$ and $h=.38$, use the exact Hermite polynomials on the encoder's positive grid of width $1/1024$ and the constant plateau on the negative half-line. The following result concerns the two state coordinates $(x,u)$ with no recurrent feedback. Allow an arbitrary additive perturbation bounded by $10^{-7}$ in each coordinate after every step. A single drive $v=10/57$ at the equilibrium gives the nominal first state $(.35,0)$ because $h\cdot .45\cdot 10/57=.03$. Use zero drive thereafter.

[The sampled interval verifier](hx_sampled.py) proves that this initially perturbed state enters

$$
\mathcal R=[-.38,-.21]\times[-.30,-.05]
$$

after 35 further steps. Every path from this rectangle reaches $x>.4$ at offset 14, then lies in $\mathcal R$ again at a selected offset in $\{23,24,25\}$. Induction gives infinitely many sign changes. This is a return bound, which does not require an exact integer period.

The verification uses monotonicity of each step. On an interval of width $w$ with endpoint values $y_0,y_1$ and slopes $s_0,s_1$, the derivative of the Hermite interpolant has quadratic Bernstein coefficients $s_0,3(y_1-y_0)/w-s_0-s_1,s_1$. The verifier checks all three coefficients of $\mathcal P'$ are nonpositive, and all three for $1-h(1+\beta\mathcal C'+G\mathcal P')$ are positive on each of the 1,012 relevant intervals. Hence the next $x$ increases with both arguments. The next $u$ decreases weakly with $x$ and increases with $u$. Opposite corners suffice for coordinate-wise enclosures. Add the perturbation box at every step. The verifier propagates an $8\times100$ cover of $\mathcal R$. It checks the entire reachable range remains within the verified table or the plateau. Of the 800 boxes, 218 are verified at offset 23, 385 at 24 and 197 at 25.

Run `python3 hx_sampled.py --compare`. The return proof uses integer intervals, with no dependency on the floating-point encoder. The optional comparison interprets the locally built float64 spline coefficients as exact dyadic numbers. The sum of the absolute coefficient differences in normalized knot coordinates bounds the polynomial error on each interval. Here the maximum of those bounds across both channels was $1.686162\times10^{-14}$. This comparison concerns the stored polynomials before floating-point evaluation. The additive disturbance bound specifies how much total step error the proof can tolerate. Coupling or persistent stimuli beyond that bound call for a separate analysis.

## 7. Boundary propagation, gradients and exact local edits

The barrier is homogeneous of degree one in $(P,C)$ and so is $E$ at fixed $x$. Scaling both by $e^b$ gives $B=B_0e^b$. The dimensionless channels are unchanged at fixed $x$, while at fixed $V$ the log margin shifts by $-b$. The sampled encoder transmits the filtered deviation $b_{t+1}=(1-\rho)b_t+\rho(x_{t+1}-d)$, encoded as $m_t^{\rm wire}=b_t/.25$. This use of the stationary solution as an instantaneous map defines a neural dynamical system. The exact moving-boundary hitting law for an arbitrary future barrier would require the future barrier path.

The derivatives of $x$ with respect to $\log V$ and $b$ are $1$ and $-1$. The channel derivatives are continuous even at zero. A finite rollout of the mathematical cell therefore has an ordinary chain rule through the state, the channel readout and the boundary wire. Existence of this gradient does not control products of Jacobians over long trajectories.

For a **separate** frozen-feature log-scale block, let $H$ stack feature rows, $b=Hw$ and $x=\log V-\log B_0-Hw$. Desired margins $x^*$ can be written exactly by the minimum-norm edit $\Delta w=H^+(x-x^*)$ iff $x-x^*\in\operatorname{col}(H)$. To preserve protected rows $H_0$ exactly, take $N=I-H_0^+H_0$ and $\Delta w=N(HN)^+(x-x^*)$. Feasibility becomes membership in $\operatorname{col}(HN)$. These statements follow by projecting the target residual onto the reachable column space and restricting the update to $\ker H_0$. For desired two-drive panic $p^*\in(0,1)$ one may first invert $F(x^*)=1-\sqrt{1-p^*}$ uniquely. The inverse becomes ill-conditioned at saturation. If the edit changes upstream states or later feature rows, the static projection guarantee applies only to the frozen design. A whole-network learning claim needs separate evidence on held-out trajectories, quality and elapsed time.
