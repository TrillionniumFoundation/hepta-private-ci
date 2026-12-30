# Sharp conditional moment bounds for output portfolios — V2

SOURCE_ONLY: analytical development only. No numerical solve, model run, training, native call, or modification of the frozen ten-plan experiment.

Let delta>0, rho>lambda>=0, beta>=0, M>0 and beta*M<=1. Define
\(h(u)=(1+\rho\delta)u+\lambda\delta\log\cosh u\), \(f=h^{-1}\), and
\[
F(\mu,m)=\mu-\beta\delta(\sqrt{1+(m-\mu^2)/\delta}-1).
\]
For Y in [-M,0], the exact moment region is
\[
-M\le\mu\le0,\quad \mu^2\le m\le-M\mu. \tag{1}
\]
Parameters, score, prices, time grid and finite feasible plan catalog remain fixed.

## Exact feasible intersection

Intersect externally supplied moment intervals with [-M,0] and [0,M^2], retaining the names [muL,muU] and [mL,mU]. An inverted interval is infeasible. Set
\[
a=\max\{\mu_L,-M,-\sqrt{m_U}\},\qquad
b=\min\{\mu_U,0,-m_L/M\}.
\]
The intersection is nonempty iff a<=b. Its sections are exactly
\[
a\le\mu\le b,\quad \max(m_L,\mu^2)\le m\le\min(m_U,-M\mu). \tag{2}
\]
Indeed, mu^2<=mU gives the lower bound on mu, while mL<=-M*mu gives its upper bound. Within [-M,0], mu^2<=-M*mu, so these conditions are sufficient.

Every pair in (1) is attainable. For mu=0, m=0 and Y=0. Otherwise use probability mu^2/m at Y=m/mu and remaining probability at zero. Both the support and probabilities are valid, and the two moments equal mu and m. This construction proves sharpness of moment information; it does not claim actual model emissions have two atoms.

## Sharp risk bounds

For \(s=\sqrt{1+(m-\mu^2)/\delta}\ge1\),
\[
F_\mu=1+\beta\mu/s\ge1-\beta M\ge0,\qquad F_m=-\beta/(2s)\le0.
\]
The exact extrema over (2) are
\[
F_-=F(a,\min(m_U,-Ma)),\qquad
F_+=F(b,\max(m_L,b^2)). \tag{3}
\]
For fixed mu, monotonicity in m picks the upper boundary for the minimum and the lower boundary for the maximum. Along constant-m boundary pieces, the derivative is F_mu>=0. Along m=-M*mu it is \(1+\beta(\mu+M/2)/s\ge1-\beta M/2>0\); along m=mu^2, F=mu. Both boundary functions are continuous and nondecreasing. Hence their extrema occur at a and b as asserted. The preceding two-atom construction makes these extrema attainable.

With deterministic terminal cost c, the sharp utility interval is
\[
[f(F_--c),f(F_+-c)]. \tag{4}
\]
Some corners of the original rectangle violate variance or support constraints, so simply evaluating four corners is incorrect. Equations (3)-(4) are real-arithmetic statements. A floating implementation still needs outward rounding or the existing qualified root enclosures; ordinary float results are not rigorous bounds.

## Empty cells and time propagation

With no calibration data and only Y in [-M,0], use [-M,0] for the mean and [0,M^2] for the second moment. Equation (3) gives [-M,0] for F. The two extremes have zero variance but different means. Replacing an empty cell by a zero-variance empirical atom has not identified its unknown mean. The frozen experiment retains its unsupported outcome; a new independent method can report the wide information interval without rewriting old results.

For each fixed plan p, propagate (4) separately through \(z_i=f(z_{i+1}-c_i)\). Since h'>0, this yields [L_p,U_p]. If costs have bounds [c_i^-,c_i^+], use upper costs for the lower value and lower costs for the upper value. This remains valid without independence of cost errors, although unattainable joint endpoints may make it conservative. Account for the external setup in the same way.

If \(J_p\in[L_p,U_p]\) and \(\hat p\in\arg\max_pL_p\), then
\[
\max_pJ_p-J_{\hat p}\le\max_pU_p-L_{\hat p}
 \le\max_p(U_p-L_p). \tag{5}
\]
The first inequality uses the enclosures; the second uses \(L_{\hat p}=\max_pL_p\). Approximate lower-bound maximization within epsilon adds epsilon to the right side. Include numerical root error exactly once, either in the intervals or separately.

This result compares only the declared catalog. It does not cover missing delivery schedules, other models, different output counts or policies that adapt after new observations. A known-value STOP or known-image-copy baseline can be included if its full cost and feasibility are represented. A conservative choice of that baseline indicates the available information and prices, not universal failure of generation.

## Independent capture calibration

Fix C past-information cells and K plans before inspecting calibration outcomes. Calibration captures are iid from the same target joint law of past inputs and future outcomes. Conditional on the complete fixed-partition membership vector, the n_c>0 captures in cell c are independent draws from that same cell-conditional law. Let their sample moments be muHat_cp and mHat_cp. The four future frames of one capture remain one joint sample. Different candidate plans may share captures; no independence across plans or modalities is required. The trained model and all score, partition and candidate choices must be independent of these calibration outcomes, or an appropriate uniform selection-aware guarantee must replace the fixed-model argument.

With
\[
t_c=\sqrt{\log(4CK/\alpha)/(2n_c)},
\]
bounded-variable Hoeffding and a union bound give simultaneous probability at least 1-alpha that
\[
|\mu_{cp}-\widehat\mu_{cp}|\le Mt_c,\qquad
|m_{cp}-\widehat m_{cp}|\le M^2t_c. \tag{6}
\]
For completeness, the second derivative of the log moment-generating function is the variance under exponential tilting. The tilted law has the same range of length R; its variance is at most R^2/4 because its mean minimizes squared distance and the midpoint gives squared distance at most R^2/4. Integrating twice from zero gives the centered exponential-moment bound exp(s^2 R^2/8). Multiplication across independent samples and optimizing the Chernoff parameter yields each two-sided failure probability at most 2 exp(-2n t^2). Applying this to Y (R=M) and Y^2 (R=M^2), and summing over at most C*K pairs, gives (6). With random cell counts, condition on the complete membership vector. Identically distributed sampling can be weakened to independent captures whose conditional first and second moments are each the same target mu_cp and m_cp. Independence alone with heterogeneous conditional moments only concentrates around their average expectations; it does not identify the claimed target law.

Intersect the intervals in (6) with the support region, then use (2)-(4). These are exact extrema for the resulting moment information rather than a first-order error approximation. The existing 21 training captures also contributed to decoder training; this proof does not assign them independent calibration status. The independence of different captures is a mathematical condition, not a property established merely by a dataset name or by using only one window.

## Cell-conditional versus input-conditional laws

Equation (6) concerns \(E[Y_p\mid X\in c]\), whereas a request x generally needs \(E[Y_p\mid X=x]\). Sharing the same brightness/motion bin does not make these distributions identical. If both the policy and objective are defined at cell level, (6) addresses that problem. Pointwise claims need additional bounds on within-cell heterogeneity, for example
\[
|\mu_p(x)-\mu_{cp}|\le\eta_{1p}(x),\qquad
|m_p(x)-m_{cp}|\le\eta_{2p}(x). \tag{7}
\]
Add these two quantities to the respective radii in (6), then intersect with support.

A sufficient condition is an established Wasserstein-1 bound
\(W_1(P_p(\cdot\mid x),P_p(\cdot\mid c))\le e_p(x)\).
A coupling gives mean difference at most e_p(x), and second-moment difference at most 2M e_p(x), since y and y^2 have Lipschitz constants 1 and 2M on [-M,0]. Thus eta_1=e and eta_2=2M e are valid. This is a conditional implication. Two hand-crafted features, empirical means or source hash agreement do not supply that Wasserstein bound.

Without (7), a sufficient-statistic theorem or another qualified conditional-model guarantee, the supported claim is a cell-level empirical decision. Full-support ambiguity remains valid but can be uninformative. A richer encoder, persistent E_t+C, or more accurate native roots alone does not close this statistical gap.

## Integration boundary

The current immutable collector/scorer produces actual paired video errors and separate 21/7/6 splits. The frozen selector must continue to consume only its original training bank and preserve unsupported cells, failures, native work fees and full baseline comparisons. Nothing here changes that run.

A future moment-robust version must bind model generation, score, interval provenance, effective capture count and any pointwise error assumptions. New weights require actual new outputs and moment estimation, not relabelled hashes. The deterministic feasibility intersection and endpoints in (3) can reuse the qualified h-inverse, but floating enclosures need separate verification. Independent calibration and pointwise model-error control remain unverified for current natural inputs.

HIA may implement version, authority and budget checks and numerical operators supported by its backend. It does not supply independent samples, conditional-law identification or global neural-network parameter optimization.

