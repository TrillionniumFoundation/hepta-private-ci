# He–Xiong operators for a continuous spiking cell

Zhiguo He and Wei Xiong, “Rollover Risk and Credit Risk,” *The Journal of Finance* 67(2), 391–430 (2012). Equations (5)–(12) and Appendix A specify the reference model. Table I and Figure 2 give the calibration. [Author PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf) · [DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)

## Source model and closed-form evaluation

Let $B>0$ be the endogenous boundary, $x=\log(V/B)$ and $T_B$ the first passage of $x+\mu t+\sigma W_t$ to zero, with $\mu=r-\delta-\sigma^2/2$. Let $q=r+\xi k$ and $s=\sigma\sqrt t$. The cumulative mass $F$ and its discounted counterpart $G$ are $M_0$ and $M_q$, where for $x>0$

$$
M_j(x,t)=\sum_{\epsilon\in\{-,+\}}e^{k_\epsilon x}
 \Phi((v_\epsilon-x)/s),\quad
u_j=\sqrt{\mu^2+2\sigma^2j},\quad
(k_+,v_+)=((u_j-\mu)/\sigma^2,-u_j t),\quad
(k_-,v_-)=((-u_j-\mu)/\sigma^2,u_j t).
$$

Here $M_j=\mathbb E[e^{-jT_B}\mathbf1_{T_B\le t}]$. Write $p=P/m$, $c=C/m$, $a=c/q$, $h=(p-a)e^{-qm}$ and $K=(1-\pi)C+p$. The bond is $d(x,m)=a+h(1-F)+(\alpha B/m-a)G$. A monetary put-like loss is the default-free bond value at the **same** discount rate minus $d$, which gives $hF+(a-\alpha B/m)G$. Its sign depends on recovery and financial parameters. The equity solves the linear equation

$$D E''+\mu E'-rE=-f_B(x),\qquad
D=\sigma^2/2,\quad f_B(x)=\delta B e^x+d(x,m)-K.$$

It has zero value and slope at $x=0$ and grows at most linearly in $V$. Let $\eta>1$ and $n<0$ be the roots of $Dk^2+\mu k-r=0$ for $r,\delta>0$. Variation of constants with zero initial data gives the combination of homogeneous modes. Excluding the faster-than-$V$ mode yields

$$\int_0^\infty e^{-\eta y}f_B(y)\,dy=0.$$

For $J_j=\int_0^\infty e^{-\eta y}M_j(y,m)dy$, $B$ therefore has the explicit value

$$B=\frac{(K-a-h)/\eta+hJ_0+aJ_q}
{\delta/(\eta-1)+(\alpha/m)J_q}.$$

The denominator is strictly positive on the domain used here. The model requires a positive numerator for its interior boundary. With that $B$, set $U=e^{\eta x}\int_x^\infty e^{-\eta y} f_B(y)dy$ and $L=e^{nx}\int_0^x e^{-ny} f_B(y)dy$. The equity and its log-margin gradient are

$$E(x)=\frac{U+L}{D(\eta-n)},\qquad E'(x)=\frac{\eta U+nL}{D(\eta-n)}.$$

All displayed integrals evaluate in elementary functions and the normal CDF. For a term $e^{ky}\Phi((v-y)/s)$ the elementary half-line transform is

$$I(w,v,s)=\int_0^\infty e^{-wy}\Phi((v-y)/s)dy=
\frac{\Phi(v/s)-e^{-wv+w^2s^2/2}\Phi(v/s-ws)}{w}.$$

Integration by parts gives this identity. At $w=0$ its limit is $v\Phi(v/s)+s\phi(v/s)$. Shift the lower limit to evaluate both the tail and interval transforms. The reference uses a local moment expansion near $w=0$. It targets ordinary float64 calibration ranges and has no uniform overflow or relative-error bound over unbounded trainable inputs.

## Boundary information and differentiability

At fixed structural parameters, $B$ is constant across samples. A useful feature is the signed margin $x$. If the preceding layer determines $V$ and $B$ then $dx=dV/V-dB/B$. Scaling $V,C,P$ by the same positive number scales $B,E,d$ by that number and leaves $x,F,G,E/B$ unchanged. A neuron using only normalized outputs has a scale redundancy whenever all three quantities can be freely rescaled.

Zero extension gives globally $C^1$ equity. The inward value is quadratic to leading order, $E(x)=-f_B(0)x^2/(2D)+o(x^2)$; its gradient is correspondingly small. Conversely, $F=1$ in the stopped region. Its right margin derivative at zero is

$$F'(0+)=-\frac{2\phi(z)}{\sigma\sqrt t}-\frac{2\mu}{\sigma^2}\Phi(z),\qquad z=\mu\sqrt t/\sigma.$$

The slope is strictly negative for $t,\sigma>0$ by the Gaussian Mills inequality. Thus the saturated probability is continuous and piecewise differentiable, with a kink at zero. Real-valued signals support ordinary BP on the smooth pieces; deterministic mass on the threshold or repeated saturation matters. A signed margin residual preserves a direct input gradient. Alternatively define $R_2=1-(1-F)^2$. This equals the probability that at least one of **two independent copies** hits by $t$. Both one-sided slopes are zero at the boundary, giving a globally $C^1$ probability-valued panic channel, with reduced local gradient. Independence and redefining the event are explicit modeling choices.

## Repeated spikes from a renewal law

A single absorbing process defaults once. For a repeated-spike cell, restart the diffusion at positive log-margin $b$ after each hit and insert an absolute refractory interval $\Delta>0$. Keep $B,\mu,\sigma$ constant over the readout window and assume independent new Brownian increments after each reset. The Laplace transform of a first-passage time over distance $x$ is $\exp[-x(\mu+\sqrt{\mu^2+2\sigma^2z})/\sigma^2]$ for $z>0$, including missing mass when drift is away from the boundary. Independent passage times for distances $x$ and $b$ convolve to the first-passage law for $x+b$. Counting the possible successive events gives

$$\mathbb E N_T=\sum_{j=0}^{\lfloor T/\Delta\rfloor} F(x+jb,T-j\Delta).$$

The $j=0$ term is the single-spike probability. At $T-j\Delta=0$ with positive distance the contribution is zero. This readout retains finite-time information about multiple spikes. For input-dependent coefficients it applies within a fixed-coefficient window. Concatenating such probabilities across changing windows requires propagation of the surviving state and renewal population. Re-evaluating the single-window law independently at each token defines a different model.

## A design with restoring and regenerative dynamics

A valuation is a static function of state. To obtain a concrete phase portrait, introduce a slow log-margin $x$ with normalized balance

$$\dot x=u-H(x),\qquad H(x)=\lambda x+\kappa E(x)/B+\gamma R_2(x,1).$$

With positive coefficients, rising equity subtracts an increasing correction. A falling reserve raises panic and pushes the reserve farther down. Local instability at a root requires $\gamma[-R'_2(x)]>\lambda+\kappa E'(x)/B$. For the rounded published Table I parameters with $\lambda=1$, $\kappa=0.1$ and $\gamma=0.6$, stationary turning points occur at margins $0.06075817,0.32187052$ and drive values $0.62853377,0.50943692$. At $u=0.615$ there are equilibria at $0.01805386,0.10986569,0.51445766$. Their linearized flow eigenvalues are $-0.66605127,+0.50080342,-0.95389789$. This is numerical evidence for two stable states separated by an unstable one in the specified deterministic design. Learned coefficients or external feedback need their own stability analysis. A static block and its feedback realization have different semantics. The constant-coefficient renewal formula refers to a different stochastic realization from this slow feedback ODE.

## Reproduction

Run `python verify_reference.py` with NumPy and SciPy. Using the paper’s rounded Table I inputs, the implementation reproduces the published 330 and 499.6 basis-point spreads to 0.36 and 0.18 basis points. At baseline, the right derivative of the raw probability is approximately $-4.1401$ while the left slope is zero. The exact equity gradient agrees with central differences to $3.35\times10^{-7}$ maximum absolute error on 100 positive margins. The renewal check draws conditional inverse-Gaussian times directly, including the non-hitting probability. At initial margin 0.04, reset margin 0.06, refractory interval 0.07 and horizon 1, the exact expected counts are 2.5930, 2.3025 and 2.0848 at three drifts. All three lie within two Monte Carlo standard errors of independent 200,000-path estimates. Full values, seed and standard error are in `reference_results.json`.

## Propagating changing boundaries across inputs

Suppose the coefficients take two known constant values over durations $t_1,t_2$, with log-boundary jump $b=\log(B_2/B_1)$ at the switch. Here the stochastic path of $V$ continues when the headroom coordinate changes. In first-period coordinates the absorbing transition density on $x,y>0$ is the ordinary Gaussian transition density multiplied by its conditional Brownian-bridge survival probability,

$$K_1(x,y)=\frac{\exp[-(y-x-\mu_1t_1)^2/(2\sigma_1^2t_1)]}{\sigma_1\sqrt{2\pi t_1}}
\left(1-e^{-2xy/(\sigma_1^2t_1)}\right).$$

Write $S_2=1-F_2$. Integrating over the surviving state gives the probability of at least one crossing throughout the two windows,

$$P_{12}=1-\int_{\max(0,b)}^\infty K_1(x,y)S_2(y-b,t_2)\,dy.$$

Conditional on the other coefficients, its boundary sensitivity is $\partial_bP_{12}=\int_{\max(0,b)}^\infty K_1(x,y)S_2'(y-b,t_2)dy$. The moving-limit term vanishes because $S_2(0,t_2)=0$. If changing a layer's parameters changes both the boundary and the second-period transition law, differentiate both dependencies. Iterating the killed transition operator generalizes this survivor calculation to a specified schedule of deterministic piecewise coefficients. With resets, the population that hits supplies an additional source at the reset location and corresponding refractory exit times.

Run `python verify_moving_boundary.py`. The constant-coefficient case agrees with the unsplit one-year crossing probability to $10^{-12}$. At initial margin $0.24$, Table I volatility, windows 0.45 and 0.55, and an imposed upward boundary jump of 0.18 log units, the continuous-path crossing probability is 0.603442. Treating the surviving population as though its margin were the initial value gives 0.728053. The derivative of the former with respect to the jump is 2.14049. An independent 300,000-path simulation with exact Brownian-bridge conditioning estimates 0.603877 (Monte Carlo SE 0.000782). Four other constant or changing cases and finite-difference gradient checks appear in `moving_boundary_results.json`. This test concerns first passage over two windows. State propagation has computation and memory costs when deployed over a long schedule.

## Exactly attainable edits of the two financial readouts

Use $z(x)=(E(x)/B,L(x)/p)$ with monetary loss $L=d_{\mathrm{df},q}(m)-d(x,m)$, and hold the structural parameters fixed. Suppose $R=\alpha B/m<\min(p,c/q)$ and $t=m>0$. Conditional on first passage at $s\le m$, the time-zero loss equals $(a-R)e^{-qs}+(p-a)e^{-qm}$, where $a=c/q$. Consequently

$$L(x)=(p-R)e^{-qm}F(x,m)+(a-R)q\int_0^m e^{-qs}F(x,s)\,ds.$$

Both coefficients are positive. For each horizon $F(x,s)$ strictly decreases in positive $x$. Differentiating the reflected-normal expression gives a strict negative derivative. When $\mu<0$ the only positive term is strictly smaller than the first negative term by the upper Mills bound. This proves $L'(x)<0$, $L(0)=d_{\mathrm{df},q}(m)-R$ and $L(\infty)=0$. Since $d'=-L'>0$, the source in the equity ODE has $f'_B(x)>0$. Differentiating the equity equation gives $(r-\mathcal L)E'=f'_B$, $E'(0)=0$. Its killed resolvent is positive, and the large-margin growth condition discards the growing homogeneous mode. Hence $E'>0$ on the continuation region.

**Scalar compatibility.** For an interior target loss $\ell^*$ in normalized units there is exactly one $x^*=(L/p)^{-1}(\ell^*)$. A requested pair $(a^*,\ell^*)$ is attainable exactly when $a^*=E(x^*)/B$. On any compact positive interval with $-(L/p)'\ge\beta>0$, the inverse changes by at most $|\delta\ell|/\beta$. For the positive drift of Table I, $m=1$ and $x\in[0.1,0.65]$ one explicit lower bound is

$$\beta=\frac{(p-R)e^{-qm}}p\frac{2}{\sigma\sqrt m}
\phi\!\left(\frac{0.65+\mu m}{\sigma\sqrt m}\right)=0.01317248.$$

It follows by retaining the first negative normal-density term in $F'(x,m)$ and the positive terminal coefficient in $L$. The guarantee weakens on intervals far from the boundary.

**Multiple queries with protected keys.** Let columns of $H$ be edit features, columns of $K_p$ be features whose preactivations must be preserved, and let the desired margin changes computed from the target pairs be the row vector $s$. Let $P_\perp=I-K_pK_p^+$ and $A=P_\perp H$. A protected weight change exists exactly when $s=sA^+A$. Indeed, protection is equivalent to $\Delta w=\Delta wP_\perp$, so the target equations reduce to $\Delta wA=s$. The minimum-Euclidean-norm protected solution is $\Delta w=sA^+P_\perp$. For multiple independent cells the same result applies row by row with Frobenius norm. This direct solution assumes known local targets, frozen input keys and fixed readout parameters.

**Numerical examples.** Run `python verify_native_pair_edits.py`. Two target pairs imply margins $0.18,0.61$ with two other keys protected. The exact edit achieves maximum target error $1.46\times10^{-14}$ and protected-output change $7.22\times10^{-16}$. With one margin initially $0.30$, asking for a normalized equity increase of $0.12$ at fixed debt loss $0.05215560$ produces an incompatible pair. The least achievable maximum-coordinate error is $0.01964489$. To verify this value, strict monotonicity brackets the optimum between the two individual inverse margins. Within that interval the equity error decreases and the loss error increases, so their equality gives the global minimax solution. A separate failure uses two individually feasible pairs on keys whose projections after protection coincide. Requested margin changes $+0.18,-0.08$ can be approximated by $+0.05,+0.05$ under protection, leaving exact minimal Euclidean residual $0.26/\sqrt2=0.18384776$. These are deterministic tests of representability and interference. They measure neither deep hidden-layer target generation nor end-to-end training time.
