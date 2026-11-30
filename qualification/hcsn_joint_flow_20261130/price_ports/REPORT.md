# What two He–Xiong prices transmit through a neural layer

An individual surviving cell can encode two independent coordinates in an equity value and a separately issued American put. A population of cells with many possible margins generally needs more information to transmit its complete timing law. Both conclusions follow using the original finite-maturity rollover equity. This difference matters when a proposed direct edit receives a class label, a pair of observed prices, or an aggregate population readout.

## One cell and two independent input coordinates

Start with the verified stationary obstacle region. The discount rate, payout, volatility and maturity are strictly positive. The per-unit recovery satisfies $R=\alpha B/m\le\min(p,c/q)$, the candidate wall $B$ is positive and the running cash flow in log margin $x=\log(V/B)$ is $g(x)=\delta B e^x-(1-\pi)C+d(x,m)-p$. The original He–Xiong debt equation gives $d=cU+pT+RG$, where U is the discounted survival annuity, T the discounted terminal survival and G discounted first hit. The identity $G=1-qU-T$ gives $d=R+(c-qR)U+(p-R)T$. Both U and T increase with initial margin under pathwise coupling. Consequently $g$ increases strictly.

Write $D=\sigma^2/2$, $\mu=r-\delta-D$, and let $\eta>1$ and $-\gamma<0$ solve $Dk^2+\mu k-r=0$. The growth restriction and the two equity contact conditions in the paper imply $\int_0^\infty e^{-\eta y}g(y)dy=0$. Strict monotonicity of g forces $g(0)<0$, a single sign change, and $J(x)=\int_x^\infty e^{-\eta y}g(y)dy>0$ for $x>0$. Factoring the second-order equation gives

$$
E'_0(x)+\gamma E_0(x)=e^{\eta x}J(x)/D>0.
$$

Here the prime differentiates the log-margin input. The endogenous wall and the finite-maturity equity come from He and Xiong. We use the repository's additional perpetual put with strike $B_0(1+1/\gamma)$ and continuation price $Q_0(x)=(B_0/\gamma)e^{-\gamma x}$, which exercises at this same wall. A put of this kind is a supplementary contract. The paper also supplies the distinct finite-horizon hit probability F and the discounted hit transform G. [He and Xiong, Journal of Finance, 2012](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

Allow a common currency multiplier $s>0$ on principal and coupon together. All nonmonetary parameters stay fixed. By homogeneity the two quotes at margin x are $E=sE_0(x)$ and $Q=sQ_0(x)$. At fixed s the possible pairs lie on a single curve. If x and $\ell=\log s$ can both vary, the Jacobian determinant is

$$
Q s [E'_0(x)+\gamma E_0(x)]>0.
$$

There is also a global inverse. The ratio $H(x)=E_0(x)/Q_0(x)$ begins at zero and has strictly positive derivative by the displayed identity. It tends to infinity because the equity grows like $B_0 e^x$ and the put decays. For any $E,Q>0$ the solution is unique,

$$
x=H^{-1}(E/Q),\qquad \ell=\log (\gamma Q/B_0)+\gamma x.
$$

We compute the scalar monotone inverse numerically. At the wall $E_0(x)=-g(0)x^2/(2D)+o(x^2)$. The inverse sensitivity to the ratio therefore grows as $1/x$ close to contact. Once equity is zero, states on the exercise side with varying scale can generate the same two quotes. Changing only the principal while fixing the coupon produces a different contract family.

We repriced 24 contracts away from the Table I calibration, covering two volatilities, three maturities, two liquidity premia and two recoveries. At each of four margins and three scales we constructed a fresh native contract and recomputed both quotes. The maximum recovery error in x or log scale over these 288 tests was $3.55\times10^{-14}$. An independent collocation solver simultaneously estimated the unknown wall and integrated the full second-order equity boundary-value problem. The far Robin boundary neglects the finite-horizon Gaussian tail beyond the specified cap. Its largest wall relative error was $8.90\times10^{-11}$ and its largest equity error divided by $1+|E_{BVP}|$ was $1.88\times10^{-10}$. The structured Jacobian versus central difference had maximum scaled discrepancy $9.27\times10^{-9}$. At the baseline contract the condition number in the stated raw-price and $(x,\ell)$ units increased from 4.62 at x=.1 to 21.08 at .01, 209.80 at .001 and 2099.67 at .0001.

## Direct edits with observed price targets

Take fixed row keys H, a weight matrix W and two affine output coordinates $(\log x,\log s)=HW$. An anchor matrix A specifies old keys whose output pair must stay fixed. Let N have orthonormal columns spanning $\ker A$. Invert each target pair to obtain a matrix of desired log coordinates Z. An exact anchor-preserving edit exists precisely if $Z-HW$ belongs columnwise to the range of HN. The minimum-Frobenius-norm weight change is

$$
\Delta W=N(HN)^+(Z-HW).
$$

The inverse of the individual-cell quote establishes necessity as well as sufficiency for positive continuation-side targets. On seven new keys, seven retained anchors and a 19-dimensional design (12 unconstrained feature directions), inversion reached a maximum absolute raw-quote error of $4.23\times10^{-13}$ on wanted edits and $3.55\times10^{-13}$ on retained values. Unprotected keys moved by as much as 3.85 price units. A duplicated key with opposite target displacements has minimum Euclidean residual $\sqrt{2}$, recovered numerically. These conditions enforce retention on the requested anchor subspace.

For the same exact observations and initial weights we independently minimized the two raw-quote errors per key using Levenberg–Marquardt with the full analytic chain-rule Jacobian in the reachable anchor-preserving subspace. It used seven residual and five Jacobian evaluations. Both methods gave weights within $2.22\times10^{-14}$ of one another. Seven alternating-order same-process CPU timings, including construction of the anchor null space, gave medians 2.18 ms for inverse fitting and 5.76 ms for the full-Jacobian fit. These are local timings for a 7-key, noise-free calibratable update. The iterative comparator fits raw prices and uses second-order least-squares structure. Full model pretraining time and downstream encoder optimization require separate measurements.

**When the only observations are ordinary class labels.** Assign the same positive and negative price prototypes to each one-vs-rest class, with $x_+>x_-$. In latent log coordinates their targets are $u_-+(u_+-u_-)Y$, where Y is one-hot. The same ridge fit on the same keys is linear in the target. With an unpenalized intercept it reproduces each constant exactly. Thus at any query, log x has a common offset plus a positive factor times the ordinary ridge score for each class. Ranking by $E/Q=H(x)$ gives the same ordering. This theorem isolates the representational content of this particular target construction.

We used 64 raw pixel values and an intercept on the 1,797-record scikit-learn digits dataset. Five stratified repeated splits each used 1,257 training points and 540 test points with a fixed ridge penalty of 0.1. The native pair-price calculations and the ordinary one-hot ridge classifier agreed in all 2,700 held predictions, with 2,529 correct (93.67%, repeated points across splits). Full-price forward evaluation was performed for every test image and every class. The result applies to these fixed features, prototypes, score and objective. A network trained on sequence dynamics or carrying independent physical supervisory measurements has different information available.

## Minimal communication of a population's future first hits

Fix a known positive volatility and drift, a constant wall on the forecast horizon, and a live population supported on N distinct, known, positive margins $x_i$. The complete future first-hit CDF at horizon t is the mixture $p^\top F_t$. Equality at every horizon implies equality of discounted first-hit transforms at every $u>0$. For one atom this transform solves the bounded hitting ODE with unit boundary and equals

$$
L_u(x)=\mathbb{E}_x[e^{-u\tau};\tau<\infty]=e^{-\kappa(u)x},
\qquad \kappa(u)=(\mu+\sqrt{\mu^2+2\sigma^2 u})/\sigma^2.
$$

If two populations give identical time laws, the finite exponential sum $\sum_i(p_i-p'_i)e^{-\kappa x_i}$ vanishes for the open interval of attainable $\kappa$. Taking $\kappa\to\infty$, successively remove the smallest remaining atom to infer $p_i=p'_i$ for each i. The timing law therefore identifies the complete mass vector even when positive drift allows some paths to escape forever.

**Minimal dimension.** An instantaneous continuous encoder that permits exact reconstruction of this full curve for all populations on the N atoms must have at least $N-1$ real output coordinates. Exact restoration makes it injective on the interior of the probability simplex. An injection into fewer than $N-1$ coordinates would contradict invariance of domain after embedding the smaller codomain as a proper linear subspace of $\mathbb R^{N-1}$. For linear probes there is an elementary construction: append the total-mass row to the probe matrix and take a nonzero null vector if its rank is less than N. Its positive and negative parts have equal mass and form two indistinguishable probability laws after normalization. At some horizon the two first-hit predictions must differ by the exponential-sum argument. This extends to any unrestricted continuum of possible margins by selecting finitely many points. The conclusion concerns noiseless exact recovery with a memoryless continuous code over the whole simplex. A restricted subset of populations reachable by one encoder, a finite menu of future tasks, or a downstream layer with its own synchronized memory has weaker requirements.

**The bound is attained by particular probes.** Pick $h>\max(0,2\mu/\sigma^2)$, define $u_j=\sigma^2(jh)^2/2-\mu jh>0$, and measure the $N-1$ discounted hit transforms at those discounts. The resulting observations are $\sum_i p_i z_i^j$ for $j=1,\ldots,N-1$, $z_i=e^{-h x_i}$. Adding the known initial mass 1 as moment zero gives an invertible Vandermonde system. Its first row always represents mass, including for positive drift. In exact arithmetic these probes are sufficient.

If there are K distinct positive unknown atom locations and positive weights, $2K-1$ discounted probes and unit mass suffice. Two putative populations of this kind have a signed difference with at most 2K atoms. Vanishing moments of order 0 through $2K-1$ force zero coefficients by Vandermonde invertibility. Ordering the K locations makes a parameter set with interior dimension $2K-1$, so invariance of domain gives the matching necessity for continuous reconstruction. A Hankel generalized-eigenvalue problem followed by the known-node linear solve supplies the recovery algorithm. These constructions assume the full discounted quantities can be measured and the frozen future law is known.

**Conditioning limits.** On a uniform known grid the chosen Vandermonde condition numbers were 40.5 for three atoms, $2.93\times10^7$ for eight, $1.87\times10^{12}$ for twelve and $1.43\times10^{17}$ for sixteen. One $10^{-8}$-SD perturbation of discounted channels yielded negative unconstrained recovered masses for twelve and sixteen. In a four-unknown-atom example with separated locations, seven noiseless probes recovered margins within $5.06\times10^{-12}$. Of 100 noisy runs with five unknown atoms and nine discount probes, 31 gave infeasible or non-positive-definite moments, and the other 69 had median maximum margin error .095. The constructive dimension bound describes exact observability. Recovering many weights accurately requires more measurement design or regularization.

## How much disagreement can remain behind matched prices?

For a fixed finite margin grid let the rows of A be mass and any transmitted linear probes. For a query f giving hit probability at another time, the largest difference between two populations having identical sent quantities is

$$
\sup_{p,p'\in\Delta\, :\,Ap=Ap'} f^\top(p-p')
=2\inf_a\lVert f-A^\top a\rVert_\infty.
$$

Indeed a pair difference has $Ah=0$ and $\|h\|_1\le2$. Conversely, any such signed h has equal positive and negative mass no larger than one. Adding the same missing probability to both components gives actual populations. Linear-programming duality for the one-norm ball restricted to $\ker A$ gives the right-hand side. Half this difference is the minimax point-prediction error from those sensors over all populations and fibers: the two witnesses give the lower bound and the midpoint of the feasible interval given the reports attains it. Previously the repository studied a specified fiber and finite-volume next-tick outputs. Here we evaluate the largest continuous first-passage discrepancy across *all* pairs on the specified grid, compare it to best uniform approximation, and prove what full-horizon reconstruction requires.

The benchmark fixed 121 equally spaced active margins [.01,1.20] at the Table I contract. Both laws share the same wall, total mass and aggregate original equity and true put. Extra reported first-hit probabilities use the horizons shown. The entries are maximum differences at held forecast horizons over this grid.

| Supplied auxiliary hit horizons | Query .03 | Query .2 | Query .8 |
|---|---:|---:|---:|
| None | .507595 | .335495 | .150362 |
| .1 | .180388 | .078391 | .100878 |
| .01, .1 and 1 | .054397 | .033844 | .008615 |

For instance at .03, matching both prices leaves over 50 percentage points of possible disagreement, while the three extra times reduce the gap to 5.44 points. The saved witnesses give their nonzero atom positions and masses; primal and dual solves agree to displayed precision. Arbitrary amplitude or reachability constraints could shrink these grids' feasible population class. Each number addresses the defined hypothetical starting population and risk-neutral-kernel time. Biological or multimodal forecasting performance requires external labels and independently held units.

## Reproduction

Use the original pricing and same-wall put source files. Both scripts verify the upstream SHA-256 values before import. NumPy, SciPy, scikit-learn and threadpoolctl are required. From this directory set RUNTIME to the repository directory containing pricing.py and put_pricing.py and run

```sh
OPENBLAS_NUM_THREADS=1 python study.py "$RUNTIME" --out results.json
OPENBLAS_NUM_THREADS=1 python population.py "$RUNTIME" --out population.json
```

The JSON includes all parameter-grid errors, timings, split-level counts, optimal LP witnesses, raw and noisy moment-recovery diagnostics, and the source digest. Native quote source SHA-256 values are embedded in the scripts. The code provides small scientific fixtures. The upstream production service and native lifecycle are separate deliverables.
