# Independent physical error-bound review: direct gain editing

**No blocking error found in the reviewed physical derivation and source
mapping.** This is a static review, not a numerical qualification. It does not
repeat the separate QP geometry/KKT review. No candidate, oracle or numerical
library was imported, and no fit or forward evaluation was executed.

## Reviewed identities

| Source | SHA-256 |
|---|---|
| THEORY.md | 5228fe0fe2202140b4363dde785691f9b275edc7faacab13880b90e195187b15 |
| PROTOCOL.md | 2cab000ac365119b79a27828eb586a6724f8a62700a2e1ae7b3f586444a24024 |
| feedback.py | ac52f950a91630ba722a6770ea945c9adc9101e74d15569209b546445cc65800 |
| oracle_physical.py | abe833e68a7a00ff88214a851561bea79859dc50308c42a4fc46dbd4940ef780 |
| qualify.py | 949add5447fd18ecb2a5765b9e91e1dc8f00810c2b6b1458781efce0cb22995b |

All paths above are relative to hx_direct_gain_edit/. The qualifier explicitly
uses an 80-digit context for the physical portion.

## Exact and numerical maps

The exact map T uses the independently reconstructed full HX shape and actual
stored binary64 cost window, feature row, linear coefficients and materialized
gains. G_num uses the unchanged float64 stationary inverse/price interface.
The candidate recomputes its actual fields at every outer iterate; it does not
substitute target fields. The independent controller works in threshold
coordinates without using the candidate inverse or numerical root as its
oracle initial guess. The exact contraction is not assigned to G_num.

On the negative interval,
\[
Q(c)=(1+\gamma)b_0e^c+\eta(\eta+\gamma)B_+e^{\eta c}.
\]
The first positive term is bounded below at c_l. A negative second coefficient
is most negative at c_h; a nonnegative coefficient may be omitted in the lower
bound. This proves q_raw, subject to its required positive value. Since rho
decreases with c, rho(c_h)>0 supplies the stated N, |N_K| and |B_K| bounds.

The independent routine checks the final returned Q_min/N_max/M_N/M_b in their
correct one-sided directions. The float rho intermediate is not advertised as
outward rounded. Both the exact binary sigmoid upper sum and the rounded
upper endpoint used by the numerical Brent solver are checked inside the
same padded exact cost domain.

## Actual binary-gain contraction

For the stored positive gains,
\[
q_{\rm mat}=(\Delta_K/4)(g_EN_{\max}+g_NM_N)
\]
is independently evaluated from exact binary inputs. The nextafter safeguard
is explicitly checked to give q_safe>=q_mat and q_safe<1. The proof therefore
uses materialized gains, not just the ideal normalized-gain budget or smaller
sampled slopes. The analytical domain bounds and sigmoid inclusion establish
an invariant interval and a unique exact fixed point.

The constants are checked at high precision; no interval enclosure for all
transcendental evaluation is claimed. This limitation is correctly explicit.

## Common coefficient for K_hat and K_eff

Let k_star be the exact cost at the supplied target, k_hat the returned cost,
k_eff=K_exact(c_ret), and g=G_num(k_hat). Define
\[
\epsilon_r=|k_{\rm eff}-k_{\rm hat}|,\quad
\epsilon_f=|T(k_{\rm eff})-g|,\quad r_f=|k_{\rm hat}-g|.
\]
The exact target residual obeys
\[
R_*=|T(k_*)-k_*|
 \le L_\kappa|e_{\rm true}|
 \le L_\kappa(|e_{\rm design}|+|\delta_e|).
\]
The source keeps delta_e, including target construction and materialization
discrepancies, rather than assuming a perfect numerical identity.

For k_eff,
\[
|k_{\rm eff}-k_*|\le\epsilon_r+r_f+\epsilon_f
 +q_{\rm safe}|k_{\rm eff}-k_*|+R_*.
\]
For k_hat,
\[
|k_{\rm hat}-k_*|\le r_f+\epsilon_f
 +q_{\rm safe}\epsilon_r+q_{\rm safe}|k_{\rm hat}-k_*|+R_*.
\]
Thus the tight eps_ret coefficient is one for k_eff and q_safe for k_hat.
The common coefficient one is conservative because 0<=q_safe<1:
\[
E_{\rm cost}=
\frac{L_\kappa(|e_{\rm design}|+|\delta_e|)
+\epsilon_r+\epsilon_f+r_f}{1-q_{\rm safe}}.
\]
No contraction property of G_num is used. The qualifier checks that target,
returned, effective and independent reference costs all stay in the verified
wide domain, which is necessary for these bounds.

## Physical boundary and independent root

By definition, B(k_eff)=b0_exact exp(c_ret). Hence
\[
|B_{\rm ret}-B(k_*)|
 \le |B_{\rm ret}-b_{0,\rm exact}e^{c_{\rm ret}}|
      +M_b|k_{\rm eff}-k_*|.
\]
The extra term includes exponential and product materialization as well as
boundary rounding. It is correctly not limited to the error in b0.

For the independent approximate root k_tilde with residual
r_oracle=|k_tilde-T(k_tilde)|,
\[
|k_{\rm tilde}-k_*|
 \le [L_\kappa|e_{\rm true}|+r_{\rm oracle}]/(1-q_{\rm safe}).
\]
The qualifier retains this residual term, the independent bracket signs and
convergence, and a direct numerical comparison with the returned root.
Positive ridge target error is not mislabeled as a root-solver failure.

Separate gates constrain inverse, forward, boundary and design discrepancies.
A large aggregate bound alone cannot qualify an inaccurate implementation.

## Scope retained

The physical argument is correct conditional on the declared domain and its
checks succeeding; this review does not predeclare numerical success.
Supplied internal thresholds remain an assumption. There is no task-label
target construction, generalization, BP speed comparison, financial-shape
edit or arbitrary recurrent-network guarantee. Only the normalized-gain
runtime is covered; exported raw softmax coordinates do not qualify an
external network adapter.

