# Exact class comparisons for unequal physical states

**Result.** The response of a stationary HX output head need not preserve the ranking of a fixed linear score when the physical state depends on the candidate class. With shared gains, comparing two responses requires at most one evaluation of a common scalar function. It does not require either feedback root. In the saved PenDigits experiments, this analytic comparison reproduced every DYNAMIC winner. Replacing the response by its midpoint at fixed weights changed no validation or public winner, even though some lower-ranked pairs changed order.

The experiment described in [the class-state protocol](../label_geometry/PROTOCOL.md) uses the modified rates and volatility in [the label study](../label_boundary/PROTOCOL.md). In particular \(\gamma=1.5,\eta=2\). The numerical constants here belong to that family. The general stationary identities are stated in [the task-label analysis](../label_theory/THEORY.md).

## 1. Separate the static features from response dependence

For input \(z\in[0,1]^{16}\) let \(\mu_j\) be the mean of fit rows in class \(j\). When scoring a fit row omit that row from its own centroid. Define

\[
D_j=\|z-\mu_j\|^2/16,\qquad
x_j=0.03+0.001\,\operatorname{round}(100e^{-6D_j}),\quad
H_j=e^{-\gamma x_j}.
\]

No held-out label participates in this assignment. The centroid is a label-dependent statistic. Even without HX, a comparison of distances to fixed centroids cancels the common \(\|z\|^2\) term, giving a linear nearest-centroid classifier. Here the subsequent radial transform and rounding create an additional frozen feature per class. The resulting state is constant on each quantization shell. Its derivative with respect to coordinates or learned centroids vanishes almost everywhere and is undefined at jumps. The experiment cannot establish end-to-end differentiation through this code path. Omitting rounding would change the model and need a new evaluation.

Let \(a_j=w_j^\top f(z)\) include an intercept. For normalized cost \(v\in[0,1]\), define \(c=c(K_l+\Delta v)\), \(Q=E''+\gamma E'\), \(\rho=1-s e^{-\gamma(a_0-c)}\), with reset distance \(a_0\) and discount \(s\). The active fields satisfy

\[
U=E(x_j)+H_j\frac{e^{\gamma c}E'(c)}{\gamma},\qquad
N=H_j\frac{e^{\gamma c}}{\rho}.
\]

Thus \(B_j(v)=(\alpha_E U,-\alpha_N N)=b_j-H_jD(v)\), where

\[
b_j=(\alpha_E E(x_j),0),\qquad
D(v)=\left(-\frac{\alpha_E e^{\gamma c}E'(c)}{\gamma},
             \frac{\alpha_N e^{\gamma c}}{\rho}\right).
\]

The vector \(D(v)\) is unrelated to the centroid distance \(D_j\). The two entries are positive, since \(E'(0)=0\) and \((e^{\gamma c}E'(c))'=e^{\gamma c}Q>0\) on the negative branch. For common normalized gains \(u\) put

\[
A_j=a_j+\alpha_E u_E E(x_j),\quad \tau(v)=u^\top D(v),\quad
S_j(v)=A_j-H_j\tau(v)-\ell(v),\qquad \ell=\operatorname{logit}.
\]

The feedback root \(r_j\) is the unique zero of \(S_j\) in \((0,1)\). Its logit \(z_j=\ell(r_j)\) satisfies \(z_j=A_j-H_j T(z_j)\) with \(T(z)=\tau(\sigma(z))\). The vector input \(z\) and the scalar logit \(z_j\) are distinguished by context. Larger normalized cost means a lower physical threshold. This experiment ranks costs, so the largest cost wins.

At any fixed cut \(t\), the score \(A_j-H_j\tau(t)\) uses only the two static columns \(E(x_j),H_j\) beyond the dictionary score. Their coefficients are tied to the gains. The only new dependence in the scalar steady-state decision is the evaluation of \(\tau\) at a moving argument. The system has no observed time evolution in this experiment. A sufficiently flexible static feature map can itself implement the comparison rule below.

## 2. Global monotonicity and interpolation bounds in this family

Write \(K_c=-\rho Q/\gamma\), so \(c'(v)=-\Delta\gamma/(\rho Q)\). For the given rates

\[
Q(c)=2.5b_0 e^c+7D_+e^{2c},\quad D_+>0,\quad 1<Q_c/Q<2.
\]

Define the three positive functions

\[
P=\frac{\Delta\alpha_E e^{\gamma c}}{\rho},\qquad
R=\frac{\alpha_N}{\alpha_E}\frac{\gamma^2}{\rho^2Q},\qquad
\Lambda=\frac{\Delta\gamma^2}{\rho^2Q}.
\]

Then \(D_E'=P,\ D_N'=-PR,\ \tau'=P(u_E-u_NR)\). On the padded branch \([-0.018,-0.002]\), the lower bounds \(Q(-0.018)>1367,\ \rho(-0.002)>0.268\) give \(R\le0.056020<1/14\) using the unrounded constants. Every feasible gain in the original triangle has \(u_E/u_N\ge1/14\). The FY gain box lies inside this triangle. Thus **\(\tau\) increases strictly** throughout the cost range, including when the risk gain is larger. The channel signs by themselves would not guarantee this for another financial configuration.

Consequently \(S_j'(v)=-H_j\tau'(v)-1/[v(1-v)]<-4\) for every interior \(v\). At fixed \(x_j\), the response increases with \(A_j\). At fixed affine score \(a_j\), it also increases with \(x_j\) on the 101 registered observations because \(E(x_j)\) increases and \(H_j\) decreases. The numerical check of the finite grid found a minimum adjacent increase of \(0.04086758\) in \(E\). If one candidate has at least as high an affine score and as close a centroid, it cannot lose to the other. A strict increase in the score or state gives strict preference. Equal affine scores reduce the choice to the nearest quantized centroid, with possible bin ties.

For error control, direct differentiation gives \(P'=-P\Lambda\) and

\[
\frac{R'}R=\left(\frac{2\gamma(1-\rho)}{\rho}-\frac{Q_c}{Q}\right)c'(v).
\]

Here \(\rho<0.29\), so the bracket is positive and \(|R'|\le2\Lambda R\). Thus

\[
|\tau''|\le P\Lambda(u_E+u_NR)
\le \frac{\Delta\alpha_E}{\rho_{\min}}\frac{\Delta\gamma^2}{\rho_{\min}^2 Q_{\min}}\frac{15}{16}
<0.107.
\]

The linear interpolation error on \(m\) equal intervals is bounded by \(\sup|\tau''|/(8m^2)\), by the two-node interpolation remainder. At \(m=4096\), the computed upper estimate using unrounded constants is \(7.724\times10^{-10}\). The pairwise score error from interpolation is at most this quantity times \(|H_i-H_j|\le0.133163\), or \(1.03\times10^{-10}\). These bounds assume exact nodes. Node inversion, score rounding and floating-point comparisons are additional error sources. The independent replay below is a numerical consistency check.

## 3. Compare two true roots with one scalar lookup

Let \(\Delta A=A_i-A_j\) and \(\Delta H=H_i-H_j\). The elementary sign test is

\[
r_i\ge r_j\iff S_i(r_j)\ge0
\iff\Delta A-\Delta H\tau(r_j)\ge0.
\]

When \(\Delta H=0\) this is simply \(\Delta A\ge0\). Otherwise introduce

\[
z_*=\frac{H_i A_j-H_j A_i}{H_i-H_j}
=A_j-H_j\frac{\Delta A}{\Delta H},\qquad v_*=\sigma(z_*).
\]

Since \(A_j-H_j\tau(r_j)=\ell(r_j)\),

\[
S_i(r_j)=\frac{\Delta H}{H_j}(\ell(r_j)-z_*),\qquad
S_j(v_*)=\frac{H_j}{\Delta H}(\Delta A-\Delta H\tau(v_*)).
\]

The sign of \(\ell(r_j)-z_*\) equals the sign of \(S_j(v_*)\). The factors involving \(\Delta H\) cancel in the sign, even when negative. Therefore

\[
\boxed{\operatorname{sign}(r_i-r_j)
=\operatorname{sign}\left(\Delta A-\Delta H\tau(\sigma(z_*))\right).}
\]

This proof needs unique decreasing residuals and common \(\tau\). It remains valid beyond the strictly increasing \(\tau\) regime, provided those residual assumptions still hold.

**Screening.** Because \(\tau\) increases in the audited family, compute the two endpoint differences \(\Delta A-\Delta H\tau(0)\) and \(\Delta A-\Delta H\tau(1)\). If both have the same strict sign, return it. Otherwise form the pivot only when \(\Delta H\ne0\). This avoids division by nearly equal states in unambiguous cases. Inside the possible crossover region \(\Delta A/\Delta H\) is bounded by the endpoint values of \(\tau\), up to guard tolerance. A comparison within an error allowance should be refined with higher precision or direct scalar roots. The exact ordering is transitive. Floating-point code should treat ties consistently, keeping the first index on equality as in this replay.

**Cost.** With \(C\) classes, a sequential tournament uses \(C-1\) comparisons and constant extra state per sample once the class scores are available. A balanced reduction has \(O(\log C)\) parallel depth. All pairs take \(C(C-1)/2\) comparisons and comparison sorting takes \(O(C\log C)\). The table requires \(m+1\) offline scalar cost inversions and \(O(m)\) storage. The separate state table needs 101 equity values. Each class needs a centroid distance costing \(O(16)\) and a dictionary dot product, in addition to constructing the dictionary itself. This shortcut computes decision order. Probabilities, FY training gradients, physical messages and calibrated margins generally still need roots. There is no wall-time benchmark here.

## 4. Decision geometry, degeneracy and the strongest static midpoint test

For a pair with fixed states, the tie curve in adjusted score space is

\[
(A_i,A_j)=(z+H_i T(z),z+H_j T(z)).
\]

The slope \(dA_i/dA_j=(1+H_iT')/(1+H_jT')\) tends to 1 at both extremes and differs from 1 at finite \(z\) for unequal states. Thus this boundary is curved in the two adjusted scores. In particular the slope is not monotone on the whole line. The epigraph describing preference for \(i\) is generally nonconvex. The affine cut inequalities of the earlier study are sufficient for uniquely separated heads and do not describe this entire region.

For all classes, set \(M(t)=\max_j(A_j-H_j t)\). It is the convex upper envelope of lines with negative slopes. The winning logit is the unique solution of \(z=M(T(z))\), since the right side is decreasing and bounded. An active line at this solution gives a winner. A class dominated over the entire range \([\tau(0),\tau(1)]\) can be removed. When all affine scores are shifted by the same bias \(b\), the winning logit increases and the active envelope slopes can only increase, so winning \(H_j\) can only decrease, up to ties. There are at most \(C-1\) strict changes of the winning line.

A fixed additive score is invariant in ranking to such a common shift. The feedback comparison depends on the shifted pivot \(z_*+b\). For unequal states, a shift changes the winner of that pair exactly once over the whole real line when \(\Delta A/\Delta H\) lies strictly between the two values \(\tau(0),\tau(1)\). Otherwise one candidate wins at every finite shift. Equal states or a constant \(\tau\) collapse the rule to a static score. Common response across classes also results if class gains are proportional to one common vector and the *effective* multipliers \(H_j\) times the proportionality factors are identical. Generic unequal gains do not permit the shared formula.

To quantify the strongest possible discrepancy, compare at a fixed value \(s\) of the scalar response term. If the static scores \(A_j-H_js\) rank a pair differently from their roots, then

\[
|\Delta A-\Delta Hs|
\le|\Delta H|\max\{|\tau(0)-s|,|\tau(1)-s|\},
\quad
|r_i-r_j|\le\frac{|\Delta H|}{4}
\max\{|\tau(0)-s|,|\tau(1)-s|\}.
\]

Indeed the signed residual difference at \(r_j\) has the opposite sign to the static difference. Both magnitudes are bounded by the size of the omitted term \(\Delta H(\tau(r_j)-s)\). The second result then follows from \(|S_i'|\ge4\). These bounds extend to the top-two candidates when the two classifiers select different winners. The minimax constant for this residual approximation is \(s=(\tau(0)+\tau(1))/2\), which equalizes the two endpoint errors. The commonly used midpoint \(s=\tau(0.5)\) need not be exactly minimax.

All four fitted FY models happened to share \(u=(1/16,7/16)\) across all ten classes. This equality was checked in the archived arrays, although the training protocol allowed separate gains. At these gains \(\tau(0),\tau(0.5),\tau(1)\) equal \(0.573392,0.603467,0.633190\) approximately. Across all 101 state bins a midpoint reversal therefore requires a static margin no larger than \(0.004005\) and a root gap no larger than \(0.001002\). State variation breaks the exact equivalence but gives little room to change a confident prediction. The gain saturation theorem in the earlier fixed-state note does not force these fitted values, because both the states and the regularization scheme differ here.

**Bayes decision.** For independent fixed-gain FY heads with attainable conditional class probabilities \(p_j\), the ideal adjusted score is \(A_j=\ell(p_j)+H_j\tau(p_j)\). The true roots then give the Bayes top-1 decision under equal misclassification costs. The midpoint scores are \(\ell(p_j)+H_j(\tau(p_j)-\tau(0.5))\). If one probability exceeds 0.5 the midpoint sign separates it from all others. Multiclass probabilities below 0.5 lack that guarantee. This population statement does not establish calibration of the fitted scores. For a simplex-coupled model with a shared normalizing offset, that offset must be subtracted from every score in the pivot formula. The common-shift example below concerns independent heads.

## 5. Reproduced counterexamples

For a synthetic normalized vector \(z=(0,0,1,1)\) repeated four times, take centroids \(1-z,z\). Their codes are 0 and 100. With \(u=(0.25,0.25)\) choose \(A_j=0.65H_j+b\). The midpoint favors class 0 for both biases. Independent physical bisection gives

| Common bias \(b\) | Root 0 | Root 1 | True winner |
|---:|---:|---:|---:|
| −2 | 0.13648570 | 0.13404256 | 0 |
| +2 | 0.87051342 | 0.87194411 | 1 |

The nonlinear term can therefore change the winner at fixed prototype states even though the two logits were shifted equally. This rules out a fixed *additive* state-only correction uniformly over those shifts. It does not rule out a general static nonlinear classifier.

For a calibrated example, add centroids \(0.5z,0.7z\), giving codes \(0,100,47,76\). Prescribe the valid posterior \(p=(0.301,0.300,0.200,0.199)\) and use the ideal scores from Section 4. Physical bisection recovers those four probabilities. The two leading midpoint scores are \(-0.910654,-0.906220\), which rank classes 0 and 1 in the wrong order. The shortcut recovers class 0. Both examples are mathematical constructions, disjoint from the data below.

## 6. Independent replay of the saved class-state experiment

The [review protocol](PROTOCOL.md), [audit code](audit.py) and [full results](RESULT.json) cover the original four data files and all 16 class-state models. No fit was rerun. The input files, study archive and source manifest are pinned by SHA-256. The analysis reconstructed the 192 fit centers, fit-only standardization, the leave-one-out class means, all 109,920 quantized candidate states and the earlier BCE and RIDGE comparisons. The observed codes ranged from 7 to 99. The smallest distance to a half-integer rounding threshold was \(5.79\times10^{-7}\). The first execution encountered a broadcasting error while evaluating the independent replay logits. The correction added the missing sample axis to the class gains before aggregation. The completed script produced byte-identical JSON on a repeat run.

For the eight equilibrium models, the audit used direct bisection on the physical log threshold and the full exponential form of the cost equation. Maximum absolute discrepancies across all models were \(1.91\times10^{-13}\) in responses and \(1.03\times10^{-15}\) in thresholds. Maximum physical cost residual was \(1.54\times10^{-13}\). All top-1 decisions, split totals and 264 recorded paired comparisons matched. The largest first-order diagnostic was \(4.21\times10^{-8}\). These use weight-gradient norms, box-projected gain gradients or triangle variational inequalities as appropriate. They are diagnostics of different quantities. The dynamic gain gradients were recomputed by ten-point quadrature in the physical coordinate.

The following counts pool **four dictionaries on the same rows**. They are repeated model decisions, not independent data points. The shortcut used only reconstructed affine scores, candidate states, shared gains and a precomputed scalar table. Neither the saved roots nor the bisection output enters its comparison path.

| Split | Rows per dictionary | Tournament comparisons | Interior lookups | All pairs | Midpoint pair reversals | Midpoint top-1 changes | Shortcut top-1 changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fit | 5,995 | 215,820 | 15 | 1,079,100 | 82 | 1 | 0 |
| Validation | 1,499 | 53,964 | 2 | 269,820 | 17 | 0 | 0 |
| Public regression | 3,498 | 125,928 | 6 | 629,640 | 46 | 0 | 0 |
| Total model decisions | 43,968 | 395,712 | 23 | 1,978,560 | 145 | 1 | 0 |

All 1,978,560 unordered pair comparisons matched the independently computed response ordering, with no ties. The smallest magnitude returned by the comparison test, including endpoint screening, was \(7.02\times10^{-7}\). Of the full-pair tests, 295 needed the interior table. Once the two endpoint values and static scores were available, the nine-comparison winner tournament needed only 23 such lookups in total. This is an operation count conditional on the saved parameters and the order of tournament comparisons.

In the only DYNAMIC top-1 disagreement with its own midpoint, global zero-based fit row 6149 in the raw dictionary had true label 1. The midpoint chose 1. The feedback root for class 5 was 0.27180605 against 0.27178807 for class 1, changing a correct prediction to an error. The raw DIRECT arm also shared gains and passed the comparison test. Its midpoint selected label 8 correctly on validation row 4955, while feedback switched the winner to class 0. The other three DIRECT models had genuinely heterogeneous gains. Their true scores were replayed without applying the common-gain shortcut.

Three controls answer different questions.

* Removing the entire state correction from each trained DYNAMIC model changes the public winner on 9, 4, 3 and 4 rows respectively. This includes the static centroid information.
* Holding DYNAMIC weights fixed and replacing the state correction by its midpoint changes no validation or public winner. This isolates dependence on the feedback root during deployment.
* Re-fitting static models permits changes to both the optimization objective and the learned coefficients. The recorded independent STATIC fits used the same gain box. FREE used unconstrained static coefficients. They measure a different comparison from the fixed-weight intervention.

| Dictionary | Validation correct, DYNAMIC and STATIC | Public DYNAMIC | Public STATIC | Public FREE | Public DIRECT |
|---|---:|---:|---:|---:|---:|
| Raw | 1,391 | 3,069 | 3,070 | 3,074 | 2,882 |
| RBF | 1,462 | 3,335 | 3,335 | 3,341 | 3,333 |
| Hit | 1,459 | 3,332 | 3,331 | 3,334 | 3,273 |
| Renewal | 1,461 | 3,337 | 3,338 | 3,342 | 3,316 |

For all four dictionaries, DYNAMIC and the independently fitted STATIC arm agreed on every validation winner. Public correct-count changes against STATIC were −1, 0, +1 and −1. The FREE static control had more public correct predictions than DYNAMIC for each dictionary. The held-out evidence therefore supports an exact, efficient comparison rule for the fitted family. It provides no consistent classification advantage from feedback on this task. These counts do not measure probability calibration gains, training speed or end-to-end encoder learning. The public split is historical regression evidence and should not be used to choose new hyperparameters.

## 7. Supplement for arbitrary feasible per-class gains

The following extension was evaluated separately after the primary audit. It removes the assumption that every class has the same gains. It still needs the stationary negative branch and its monotonicity properties. Use

\[
A_j=a_j+\alpha_E u_{jE}E(x_j),\quad
m_j=H_j u_j,\qquad F(v)=\Delta A-(m_i-m_j)^\top D(v).
\]

As before \(\operatorname{sign}(r_i-r_j)=\operatorname{sign}F(r_j)\). Let \(\delta=m_i-m_j\). Section 2 yields

\[
F'(v)=-P(v)\,[\delta_E-R(v)\delta_N].
\]

Unless \(\delta=0\), strict decrease of \(R\) gives at most one interior turning point. Consequently \(F\) has at most two isolated zeros. If \(\delta=0\), compare \(\Delta A\) directly. The two components of \(D\) move in opposite directions. Bounds obtained from their separate endpoint ranges safely discard pairs with a constant sign. Simply checking the *combined* endpoint signs is unsafe for heterogeneous gains.

To see why, fix a common state \(H_i=H_j=H\), take \(u_j=(1/8,1/8)\), and set \(u_i=u_j+(R(1/2),1)/4\), which remains in the FY box. Then \(F'\) is strictly positive below \(1/2\) and strictly negative above it. Choose \(\Delta A\) so that \(F(1/2)>0\) is smaller than both drops from its peak to its endpoints. Now \(F(0)<0\) and \(F(1)<0\) despite two strict interior crossings. A common shift of the two logits leaves \(F\) fixed and moves \(r_j\) continuously from zero to one, so the winner can switch twice. The shared-gain result allows only one such switch.

For a known crossing \(t\) of \(F\), the sign of \(S_j(t)\) determines whether \(r_j\) lies to its left or right. Thus the interval containing \(r_j\) and the corresponding sign of \(F\) can be recovered from at most two crossing tests, without solving for a feedback root. An exact tie occurs when both vanish. For this family \(\gamma=1.5,\eta=2\), putting \(y=e^{c/2}\) and multiplying by \(\rho=1-s e^{-\gamma a_0}y^3>0\) even makes the crossing equation polynomial of degree at most ten. The replay uses a table with a separate error allowance.

### Table implementation and error budget

Interpolate the two \(D\) columns linearly on \(M=4096\) intervals. Consecutive secant ratios

\[
\bar R_k=-\frac{D_N(v_{k+1})-D_N(v_k)}
                  {D_E(v_{k+1})-D_E(v_k)}
\]

are strictly decreasing. Each is a positive-weighted average of the decreasing \(R\) over that interval with weights \(P\). The interpolated \(\widetilde F\) therefore has at most two monotone stretches. A binary search in the precomputed ratios locates the split. On each stretch a binary search identifies the segment of a sign-changing crossing, with linear interpolation giving its location. The value of \(\widetilde S_j\) there determines whether that crossing has been passed. Start with the initial sign and switch once per passed sign change. This costs \(O(\log M)\) per ambiguous comparison, apart from the constant-time component-range check. Flat contacts or floating-point ambiguity need a guard or fallback.

Write \(e=\sup|\tau''|/(8M^2)\), uniformly over eligible gains. Since \(H_j\le1\), each residual differs from its interpolant by at most \(e\). The decreasing slope has magnitude at least 4 for each true and interpolated residual. Thus \(|r_j-\widetilde r_j|\le e/4\). If \(L_D\) bounds the largest interpolated slope of \(D_E\), then every interpolated single-head feedback term has slope magnitude at most \(L_D\). In particular

\[
|F(r_j)-\widetilde F(\widetilde r_j)|\le 2e+2L_D e/4.
\]

The estimated interpolation contribution in the replay is \(2.144\times10^{-9}\) using the saved secant maximum 1.551653. The comparison uses a guard \(g=10^{-8}\). It runs the crossing test for both \(\widetilde F-g\) and \(\widetilde F+g\) and returns a direction only if both tests agree away from sensitive crossings. Otherwise the result is uncertain and the diagnostic fails. This covers deterministic interpolation truncation under exact nodes. The numerical replay is independent evidence for the remaining arithmetic, not an outward-rounded interval proof.

### Supplemental replay

Run after the base audit using the original data directory.

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B geometry_review/heterogeneous.py DATA_DIR

The [supplementary code](heterogeneous.py) computes comparisons before independently solving the equilibria for checking. It reads states validated by the base audit. The [supplementary JSON](HETEROGENEOUS_RESULT.json) was reproduced byte for byte. The counts below refer to the generic comparison and overlap the primary shared-gain replay.

| Scope | Model decisions | Tournament comparisons | Comparisons needing further checks | All unordered pairs | Wrong or uncertain pairs |
|---|---:|---:|---:|---:|---:|
| Three heterogeneous DIRECT arms | 32,976 | 296,784 | 2,993 | 1,483,920 | 0 |
| Four DIRECT arms | 43,968 | 395,712 | 3,106 | 1,978,560 | 0 |
| Four DYNAMIC arms | 43,968 | 395,712 | 55 | 1,978,560 | 0 |
| All eight equilibrium arms | 87,936 | 791,424 | 3,161 | 3,957,120 | 0 |

All eight models reproduced every top-1 decision. For common gains the specialized procedure in Section 3 can often skip more work, because it uses the sharper range of the combined scalar term. This supplement changes only the procedure used to recover the ranking.
