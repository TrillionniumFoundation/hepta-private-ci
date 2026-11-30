# What can a first-passage assay identify in the He–Xiong pricing kernel?

A controlled absorbing diffusion allows direct calibration of its dimensionless drift and variance. Two measured cumulative first-passage probabilities suffice under either of two designs: two different known initial margins at one deadline, or one known initial margin at two deadlines. The second design needs just one initial condition and a three-category event count. Independently observable common-wall put prices at two margins provide the additional slope needed to separate the discount and payout rates. These are calibrations of a specified latent kernel under controlled observations. End-to-end task labels, a trained population classifier, and ordinary single-cell recordings do not automatically expose the required measurements.

The He–Xiong paper provides the endogenous default boundary, finite-horizon bond law and equity. The perpetual American put studied here is the explicit separately issued common-wall claim already present in the research runtime. The assay fixes its boundary over each first passage. State-dependent recurrent walls, population mixtures and post-event reset are further model components requiring their own identification arguments. [He and Xiong, *Journal of Finance*, 2012, equations (1)–(9)](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

## 1. Currency and time units in the finite-maturity contract

Let B denote the endogenous equity wall, P total principal, C the total coupon flow, m issue maturity, s the liquidity premium, and d(V,tau) the value of one unit of the continuum of bonds. Let b>0 scale currency and c>0 scale rates, with currency units and time units transformed together:

$$
(V,P,C,m,r,\delta,s,\sigma,\tau)\mapsto
(bV,bP,bcC,m/c,cr,c\delta,cs,\sqrt c\,\sigma,\tau/c).
$$

Recovery and tax fractions are fixed. In the paper, one bond unit has face p=P/m and annual coupon C/m. The entire capital structure contains m such units. Consequently p acquires factor bc and its coupon flow factor bc². The first-hit CDF and discounted first-hit transform are unchanged at the corresponding margin and maturity. This follows directly from Brownian time change: $X'_{t/c}$ has the same law as $X_t$ for $X_t=\log(V_t/B)$ and $B'=bB$. The discount factor also survives because $(cq)(t/c)=qt$ for $q=r+s$.

In the paper's bond formula, the per-unit coupon annuity, the face value and the recovery $\alpha B/m$ all scale by bc. Thus $d'(bV,\tau/c)=bc\,d(V,\tau)$. A new-issue credit shortfall per unit scales the same way. Integrating over the maturity continuum gives $D'(bV)=\int_0^{m/c}d'(bV,u)\,du=bD(V)$. Under pure change of time units the price of one maturity unit changes and the aggregate debt value stays fixed.

The equity cash flow $\delta V-(1-\mathrm{tax})C+d(V,m)-p$ scales by bc, and its time integral, after discount and stopping, scales by b. This transformation preserves the equity value-matching and smooth-pasting equations at $B'=bB$ and therefore the selected endogenous solution. The constructed put and its strike scale by b. The density of first arrival in physical time acquires factor c. Normalized probabilities and $Th(x,T)$ stay fixed after $T'=T/c$. In log contract coordinates $(r,\delta,\sigma,m,s,C,P)$ the infinitesimal symmetry directions are $(0,0,0,0,0,1,1)$ and $(1,1,1/2,-1,1,1,0)$. Their directional derivatives vanish for dimensionless quotes. The Euler derivatives of a raw currency-valued output have eigenweights (1,0), those of the per-tranche quote have eigenweights (1,1).

We tested the two pinned native pricing primitives, hashes recorded in native.py. All nine prespecified power-of-two transformations agreed exactly in binary64 on the five tested margins. Supplementary non-binary scale tests gave maximum scaled error 3.02e−13. The arbitrary-remaining-maturity tranche formula agrees with the native new-issue bond at m to 7.11e−15. Maturity-integrated debt agreed under non-binary rescaling to 8.38e−16 (scaled error). Raw Euler derivative maximum scaled errors were 3.49e−9 and 2.38e−9. A finite-difference Jacobian of the normalized wall, equity, put, strike, bond, credit shortfall and hit observables gave singular values 2.405, 1.052, 0.402, 0.0458, 0.00486, 1.31e−10 and 7.89e−11. The five local directions agree with the possible combinations $rm,\delta m,\sigma^2m,sm,Cm/P$ at fixed tax and recovery. This numerical rank applies to the multi-quote fixture, and end-task observability would require a separate proof.

## 2. Direct three-density and two-quote inverse

Fix a known positive initial margin x and an absorbing wall at zero, with $\mu=r-\delta-\sigma^2/2$, $a=\mu/\sigma^2$ and $v=\sigma^2T$. At a fixed physical time T, the instantaneous first-passage density satisfies

$$
\log[Th(x,T)/x]
  = -\tfrac12\log(2\pi v)-\tfrac12a^2v-a x-\frac{x^2}{2v}.
$$

At three different positive known margins solve the three-by-three Vandermonde system for $(c_0,c_1,c_2)$. A negative quadratic coefficient gives $a=-c_1$ and $v=-1/(2c_2)$. An exact law must also satisfy $c_0=-\log(2\pi v)/2-a^2v/2$. Three noisy points interpolate exactly even when that constraint fails, or when they imply nonpositive variance. The registered estimator records both possibilities. Its Jacobian with respect to the three log measurements has rows $-W_{1,:}$ and $2v^2W_{2,:}$, where W is the inverse Vandermonde, using zero-based row indices.

For the continuation-side put quote $Q(x)=B\exp(-\gamma x)/\gamma$, the log-price slope gives $\gamma=(\log Q(x_1)-\log Q(x_2))/(x_2-x_1)$. The common unknown multiplicative quote scale cancels. If the absolute put values use a calibrated currency unit, they also give $B=\gamma Q(x)e^{\gamma x}$. With independently known B, even a single absolute continuation-side quote determines positive gamma since $\gamma e^{\gamma x}=B/Q(x)$. The two-point slope does require that both quotes come from the same contract and strike. It does not apply to original-paper credit losses or two unrelated puts.

The continuation equation gives

$$
rT=v(\gamma^2/2-a\gamma), \qquad
\delta T=rT-av-v/2=\tfrac v2(\gamma+1)(\gamma-1-2a).
$$

For positive gamma and v the payout positivity condition is $\gamma>2a+1$; discount positivity also requires $\gamma>2a$. Thus positive inferred variance alone is insufficient. At the reference contract, truth is $a=0.634216,\ v=0.05290,\ \gamma=2.485378,\ rT=0.08,\ \delta T=0.02$. With exact probes, all five recovered values agree within 8.89e−16 at spread margins. The intercept residual is −3.34e−16. The analytic inverse Jacobian agrees with centered differences within 5.49e−9 after scaling each entry by one plus its magnitude. As the three starts move from (.07,.23,.43) to (.22,.23,.24), the Euclidean amplification of log-density errors into drift increases from 19.82 to 5,634.27.

## 3. Two binary crossing probabilities suffice

Write $F(x,s)$ for the probability of an event up to physical time $sT$. With $u=vs$, $z_1=-x/\sqrt u-a\sqrt u$ and $z_2=-x/\sqrt u+a\sqrt u$, the reflection formula of He–Xiong equation (9) gives

$$
F=\Phi(z_1)+e^{-2ax}\Phi(z_2),\quad
F_a=-2x e^{-2ax}\Phi(z_2),\quad
F_{\log v}=\frac{x}{\sqrt u}\phi(z_1)>0.
$$

The simplifications follow from $\phi(z_1)=e^{-2ax}\phi(z_2)$. The largest centered-difference error of the analytic derivative at negative, zero and positive drift was 1.25e−11. Define the slope of a constant-probability curve in the $(a,\log v)$ plane by

$$
R(x,u)=-F_a/F_{\log v}
       =2\sqrt u\,\Phi(z_2)/\phi(z_2)
       =2\int_0^\infty \exp\!\left[a y-\frac{xy+y^2/2}{u}\right]dy .
$$

It decreases strictly with x and increases strictly with u. For two measured probabilities, the observation Jacobian has determinant $L_1L_2(R_2-R_1)$, where $L_i=(F_i)_{\log v}>0$. A small determinant warns about noise amplification. The ratio also gives a global uniqueness result.

For $F(x_1,s_1)=p_1$ in (0,1), admissible $a$ ranges over $(-\infty,-\log p_1/(2x_1))$. At any such a there is exactly one v>0: F increases continuously from zero to the eventual hit probability $\min(1,e^{-2ax_1})$. Along this level curve the derivative of $F_2$ with respect to a equals $L_2(R_1-R_2)$. At its lower endpoint $a\to-\infty$, $|a|vs_1\to x_1$ and $vs_1\to0$. Indeed the drift must move the process the distance $x_1$ in the limit, since a smaller or larger distance bounded away from $x_1$ forces the limiting crossing probability to zero or one. At the upper endpoint the required variance tends to infinity and the event probabilities approach their eventual hit probabilities.

* **Two known margins and one deadline.** For $x_2>x_1$ and $s_2=s_1$, $F_2$ increases strictly from zero to $p_1^{x_2/x_1}$. There is a unique finite inverse exactly for $0<p_2<p_1^{x_2/x_1}$. The upper bound is more restrictive than $p_2<p_1$ and gives an observable consistency check.
* **One known margin and two deadlines.** For $x_2=x_1$ and $s_2>s_1$, $F_2$ decreases strictly from one to $p_1$. Every $0<p_1<p_2<1$ admits a unique pair $(a,v)$. A finite sample with zero events between deadlines gives equal empirical frequencies. This lies on a limiting boundary and the exact inverse refuses it.

two_cdf.py uses nested monotone scalar brackets and checks both probabilities in the forward direction. Neither scheme needs a neural network, a derivative of threshold events, or access to a hidden transport matrix. In fifteen exact fixtures per design with inward, zero and outward drift, maximum drift recovery errors were 9.24e−14 (two margins) and 1.17e−12 (two deadlines). These two theorems and their simulations supplement the registered quadratic/binned comparison. No literature-priority claim is made.

## 4. What finite event counts actually recover

We generated single first-passage events from an independent exact path-level sampling law. For outward drift a path can fail to hit forever; the hit probability is $e^{-2ax}$. Conditional on hitting, its time follows the same inverse-Gaussian law as the reflected inward drift. The estimator receives only counts before the early deadline, between the two deadlines, and not yet hit at the later deadline, plus independently noise-perturbed observable log put quotes. The simulation generated 96 independent cohorts with three starting margins, up to 4,096 paths per margin (1,179,648 independent first-passage samples). Smaller sample sizes and widths reuse paths within a cohort for paired comparisons. Across the three margins and six horizons the largest absolute binomial z discrepancy between the simulated cumulative proportions and the exact CDF was 2.16. The put log noise SD was 0.01 per quote. These are simulated observations of the specified diffusion, and no biological ground truth is implied.

The central-count plug-in treats mean density across the window as the instantaneous central density. Even infinite expected counts leave a width bias: the implied a is 0.6379 at width 0.10T, 0.6687 at 0.30T and 0.7899 at 0.60T, against truth 0.6342. Narrow windows reduce this bias and can leave almost no events. We compared the plug-in to the best of three bounded optimization starts for the exact integrated binomial likelihood using the *same central counts*. A second exact multinomial likelihood uses the early-hit category already available from the same sample. The likelihood formulas are exact; finite bounded numerical maximization does not guarantee uniqueness of every fitted optimum.

| Paths per margin | Width/T | Quadratic with positive v /96 | Physical r,δ among all 96, quadratic / same-count likelihood / full three-category likelihood | Median absolute a error, quadratic / same-count / three-category |
|---:|---:|---:|---:|---:|
| 64 | 0.10 | 7 | 7 / 64 / 52 | 0.441 / 2.366 / 1.320 |
| 64 | 0.30 | 56 | 34 / 51 / 54 | 4.129 / 0.780 / 0.852 |
| 64 | 0.60 | 66 | 46 / 54 / 56 | 4.034 / 0.690 / 0.696 |
| 512 | 0.10 | 71 | 49 / 51 / 53 | 4.259 / 0.596 / 0.401 |
| 512 | 0.30 | 87 | 53 / 52 / 57 | 2.371 / 0.368 / 0.264 |
| 512 | 0.60 | 93 | 48 / 57 / 59 | 1.770 / 0.237 / 0.222 |
| 4,096 | 0.10 | 95 | 50 / 56 / 71 | 1.475 / 0.275 / 0.144 |
| 4,096 | 0.30 | 96 | 57 / 72 / 75 | 0.866 / 0.123 / 0.102 |
| 4,096 | 0.60 | 96 | 49 / 82 / 87 | 0.522 / 0.085 / 0.067 |

Absolute a errors use each method's valid geometric fits. In particular the nominally smaller quadratic error at N=64 and width 0.10T represents only seven surviving cohorts; 78 contained an empty central cell and 11 yielded nonpositive variance. For this condition, 59/96 same-count likelihood fits reached a predeclared optimization boundary. Positivity of r and delta only checks physical plausibility. At N=4,096 and width 0.60T the three-category median absolute errors were 0.0665 in a, 0.0012 in v, 0.0081 in rT and 0.0117 in deltaT. A 0.0117 error is substantial compared with the true payout of 0.02. Every fit and failure is retained.

The simpler two-probe inverses show similar limits. With a single margin x=.23 and deadlines .7T and 1.3T, all 96 cohorts at N=4,096 gave feasible inverses, with median absolute errors 0.0884 in a and 0.00146 in v. At N=64 with the closer .95T and 1.05T deadlines, 29/96 cohorts had no event between the cutoffs. Under the two-margin design (.07,.43) with a 1.15T deadline, 3/96 empirical pairs at N=64 violated the feasible-curve inequality; at N=4,096 all were feasible, with median absolute errors 0.1551 and 0.00279. Comparing a two-margin design to a three-margin likelihood must account for their different numbers of trajectories.

## 5. What remains hidden

With the same Brownian log-margin law, the two original contracts $(r,\delta)=(.08,.02)$ and $(.105,.045)$ produced identical native crossing probabilities within 1.12e−16 at the tested known margins. Their put slopes differed (2.48538 and 2.72514), as did their absolute endogenous walls (67.4415 and 66.3729). Unobserved price channels therefore cannot be recovered from hitting counts alone. Differences in these walls could be directly measured in a different assay that exposes absolute asset and boundary coordinates.

For visible put prices and independent log noise of SD e, the slope noise SD is $\sqrt2 e/|x_2-x_1|$. With identical noise draws, changing the query spacing from 0.40 to 0.02 amplified the measured gamma RMSE exactly twentyfold, from 0.03082 to 0.61643. If the physical time unit T is known, rT and deltaT can be converted into physical rates; a clock reported only through normalized time cannot supply that conversion. Without calibration of x itself, replacing $x$ by $kx$, $a$ by $a/k$ and $v$ by $k^2v$ leaves all crossing probabilities invariant. In that reduced assay, only the dimensionless composites $ax$ and $v/x^2$ can be separated. The coupon, liquidity spread, tax, recovery and principal are also absent from first-passage observations at controlled relative margins. These inverses calibrate a contract-compatible kinetic layer only when the probes are observable. They do not replace representation learning, neural feedback fitting, or end-task evaluation.

## 6. Directly constructing and executing a price contract

The pure function in compile_contract.py accepts one calibrated starting margin, two physical deadlines, three measured counts, two absolute put quotes at known margins and an explicit nuisance-family template. It solves the two-deadline crossing inverse, obtains the put slope and checks the recovered physical rates. It obtains the observed currency wall from the quote intercept. The chosen template supplies maturity, spread, tax, recovery, and coupon/principal ratio. After provisional construction, scaling both principal and coupon by the ratio of observed to provisional wall makes the two absolute quotes agree. The remaining template choices are not identified by the supplied observations.

For an execution demonstration, we pooled the 96 independent N=4,096 cohorts for x=.23 to resolve small rate differences. In the resulting **393,216-path** calibration sample, 78,494 fired before .7T, 50,121 fired in the middle interval, and 264,601 had not fired by 1.3T. The two geometric-mean observed put quotes were 21.18714 and 7.83713. Both template families yielded physical rates r=.0817063, delta=.0226891, volatility .2295844 and wall 67.54691. Their maximum fitted probability residual was 1.67e−16 and their maximum absolute fitted quote residual was 7.11e−15. The largest cumulative-probability deviation on two additional unfitted starts was .001224. This pooled synthetic example is an implementation check, not a claim of 393,216 unique biological observations.

The two families produced different equity values (14.3592 and 15.3537) and new-issue tranche values (59.9680 and 46.1785) at the same relative margin. Both JSON contracts were instantiated through the installed public research wheel with exactly the same neural weight seed. For the same short input, their maximum logit difference was .02040. Each network retained bit-exact split streaming and a nonzero finite input gradient. This constructs an explicit counterexample to recovering a unique whole network from these price and first-passage probes. It also demonstrates what the directly calibrated parameters actually do when deployed.

## Reproduction

From this directory, run the commands below with NumPy and SciPy. The native source path points to the sibling audited runtime. The estimator can be rerun with measurements.json alone; native teacher code and its contract values are used solely in generation, provenance checks and evaluation. The total cost reported here concerns statistical identifiability on a small CPU simulation; training throughput was not benchmarked.

```bash
sha256sum -c SHA256SUMS
python generate.py ../runtime/src/hepta_continuous_spiking --out /tmp/replayed-measurements.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python fit.py --data /tmp/replayed-measurements.json --out /tmp/replayed-fits.json --jobs 4
python verify.py ../runtime/src/hepta_continuous_spiking --out /tmp/replayed-validation.json
python two_cdf.py --data /tmp/replayed-measurements.json --truth /tmp/replayed-validation.json --out /tmp/replayed-two-cdf.json
python demo.py ../runtime/src/hepta_continuous_spiking
python -I deploy_wheel.py ../runtime/dist/hepta_continuous_spiking-0.1.0-py3-none-any.whl
```
