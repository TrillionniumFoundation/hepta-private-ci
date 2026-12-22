# Additional theory audit: controlled clocks and finite-error budgets

Prepared 2026-12-07. This is an intermediate research note for the root audit. It distinguishes the current repository results from the derivations added here. It is not a claim that a multimodal network or a general replacement for backpropagation has been established.

## 1. What the latest repository already establishes

I reviewed the exact text of `DERIVATION.md`, `FINITE_FLOW_GRAD.md`, and `STATE_CLOSURE.md` from `research/hcsn-rollover-audit-20261206-2eed`, commit `594175c2801328694e706738ce84b86462d2a581`. The following must be credited to that existing work, rather than presented as additions from this audit:

- A constant-drift Brownian reset problem with affine running reward, a fixed reset destination, an intervention cost, and deterministic refractory delay; a Lambert-W boundary solution; and QVI verification.
- A distinction between equity-style call excess, discounted first-hit risk, and discounted repeated-event count.
- Exact finite-time repeated count and rate as sums of first-passage kernels at shifted times and accumulated distances, with analytic JVP/VJP formulas.
- A proof that call/risk moments do not close an arbitrary population's future event flow; the active distribution and refractory-age measure are needed.
- Correct qualifications concerning initial refractory atoms, moving-boundary transport, singular reset conditioning, and the distinction between resolvents and exact physical-time semigroups.

The three notes are materially more rigorous than a proposal that merely replaces a binary spike with a continuously valued threshold. Their constant-generator restriction is necessary. Their finite-time count identity is consistent with the convolution identity for Brownian hitting times. The margin and reset gap being positive make a term flat, to all derivative orders, when its available elapsed time crosses zero; an integer change in the number of evaluated terms therefore need not cause a derivative jump.

The current `operators.py` is a different, finite-state recurrent population model. Its force changes the generator, it uses a backward-Euler resolvent, and it retains refractory queue entries. A theorem for the frozen Brownian reference is not automatically a theorem for this recurrent backend.

## 2. Original-paper facts that must remain accurate

The primary source is He and Xiong, *Rollover Risk and Credit Risk*, **Journal of Finance 67(2), 391–430 (2012)**, DOI `10.1111/j.1540-6261.2012.01721.x`:

- Author-hosted published PDF: <https://www.princeton.edu/~wxiong/papers/rollover.pdf>.
- Second author-hosted published PDF: <https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf>.

The baseline paper has a closed-form debt value, equity value, **and default boundary**: equations (8), (A7), and (12). It is incorrect to describe its original boundary as necessarily requiring numerical root finding. The original fundamental process is an exogenous GBM. Its values and risks do not themselves supply forces in that process. Adding those functions to the drift defines a new generator whose pricing and hitting equations must be re-derived.

The paper's rollover mechanism uses liquidity costs and the conflict between equity and maturing debt. A strategic creditor-run coordination mechanism belongs to a separate paper, He and Xiong, *Dynamic Debt Runs*, **Review of Financial Studies 25(6), 1799–1843 (2012)**, DOI `10.1093/rfs/hhs004`; author copy: <https://www.princeton.edu/~wxiong/papers/dynamic.pdf>.

First-passage risk is a barrier-event probability, not automatically a vanilla put. Equity smooth pasting does not make the risk curve globally smooth when extended by certain default below the boundary. Reset and recurrent regeneration are additional modeling choices.

### 2.1 Independent boundary check and an exact calibration subproblem

Here is an independent derivation convenient for auditing equation (12). Put

\[
D=\sigma^2/2,\quad \mu=r-\delta-D,\quad a=\mu/\sigma^2,
\quad z=\sqrt{a^2+2r/\sigma^2},\quad \eta=z-a>1,
\quad \widetilde z=\sqrt{a^2+2q/\sigma^2},\quad q=r+\ell,
\]

where \(\ell=\xi k\), \(p=P/m\), and \(c=C/m\). For log margin \(x=\log(V/B)>0\), use the first-hit CDF \(F_m(x)\) and discounted first-hit transform \(G_m(x)=\mathbb E_x[e^{-q\tau};\tau\le m]\). Define

\[
I_F=\int_0^\infty e^{-\eta x}F_m(x)\,dx,
\qquad I_G=\int_0^\infty e^{-\eta x}G_m(x)\,dx,
\quad A=e^{-qm}I_F.
\]

The killed resolvent's inward derivative at zero is \(e^{-\eta x}/D\). Therefore smooth pasting is equivalent to the scalar cash-flow integral being zero. Rearranging it gives

\[
B=\frac{H/\eta+(p-c/q)A+(c/q)I_G}
 {\delta/(\eta-1)+(\alpha/m)I_G},
\qquad
H=(1-\pi)C+(1-e^{-qm})(p-c/q).
\]

The integrals have elementary Gaussian-CDF evaluations. Let \(u=\sigma\sqrt m\),

\[
b(w)=\frac{e^{-qm}[\Phi(wu)-e^{rm}\Phi(-zu)]}{z+w},
\quad
\mathcal B(w)=\frac{\Phi(wu)-e^{(z^2-w^2)u^2/2}\Phi(-zu)}{z+w}.
\]

Then \(A=b(-a)+b(a)\) and \(I_G=\mathcal B(-\widetilde z)+\mathcal B(\widetilde z)\). A critical removable singularity when liquidity is zero is

\[
\mathcal B(-z)=u\varphi(zu)-zu^2\Phi(-zu).
\]

The minus sign is required. Also, \(\delta/(\eta-1)=D(z+a+1)\) gives a nonsingular expression near zero payout. These limiting forms should be qualified rather than hidden by arbitrary denominator clipping.

With the paper's displayed baseline \(r=.08,\delta=.02,\sigma=.23,m=1,\alpha=.6,\pi=.27,C=6.39,P=61.68\), I independently compared the closed integrals against SciPy quadrature. For liquidity \(\ell=0,.01,.02,.04\), the boundaries were respectively

\[
65.0484029360,\quad67.4415153906,\quad69.8180548807,\quad74.5218309923.
\]

The maximum smooth-pasting integral residual was \(1.07\times10^{-14}\); the maximum discounted-kernel integral discrepancy was \(4.45\times10^{-16}\). This checks the formula and zero-liquidity limit, not any neural task.

At fixed \((r,\delta,\sigma,m,\alpha,\pi,\ell)\), the boundary is exactly linear in the two debt quantities:

\[
B=a_C C+a_P P,
\]

with denominator \(Z=\delta/(\eta-1)+\alpha I_G/m\),

\[
a_P=\frac{(1-e^{-qm})/\eta+A}{mZ}>0,
\]

\[
a_C=\frac{(1-\pi)/\eta+
 [I_G-A-(1-e^{-qm})/\eta]/(mq)}{Z}.
\]

Thus a target boundary has the exact one-step calibration \(P_*=(B_*-a_C C)/a_P\), whenever the resulting parameters are admissible. This is a genuine gradient-free solution of a local parameter-editing problem. It says nothing by itself about the loss of a network whose other observables also change. Homogeneity gives \(B(sC,sP)=sB(C,P)\) and leaves normalized margin risk unchanged if \(V\) also scales by \(s\); an absolute scale must be anchored for identifiability.

## 3. A new exactly controlled family

### Proposition A: deterministic operational clocks

Let \(X_s\) be a fixed reference process with generator \(L_0\), its full reset state included, and let \(c(t)>0\) be a known deterministic clock speed. Define

\[
A(t)=\int_0^t c(v)\,dv,\qquad Y_t=X_{A(t)}.
\]

Then the physical generator is \(L_t=c(t)L_0\). For the Brownian active state,

\[
dY_t=c(t)\mu_0dt+\sqrt{c(t)}\sigma_0dW_t.
\]

If refractory duration is fixed in **operational time** at \(d_0\), and \(M_0\), \(j_0\) denote the reference expected count and rate, then

\[
M(t)=M_0(A(t)),\qquad j(t)=c(t)j_0(A(t)).
\]

Proof: the increasing time change preserves the ordering and identity of threshold hits. Each event time \(s_k\) of the reference corresponds to the physical time \(A^{-1}(s_k)\). Taking expectations gives the count identity; differentiation gives the rate. Release after an event at time \(t_k\) occurs when \(A(t)-A(t_k)=d_0\).

For a fixed finite generator \(K\),

\[
P(t,s)=\exp\{[A(t)-A(s)]K\}
\]

has exact composition. Refining packets while preserving the same integrated operational clock therefore preserves the exact state. Positive time-varying speed is a nontrivial controlled family that stays within the analytic model; arbitrary additive call/put drift does not.

**Scope.** A fixed physical refractory duration is generally different from a fixed operational duration. Random clocks correlated with individual path noise do not justify substituting a random \(A(t)\) into an unconditional reference CDF. A deterministic population controller can generate a deterministic clock conditional on the supplied input, but its clock equation still must be solved. A single input-only integrated clock also loses ordering information: input histories with the same integral have the same final state. This is a tractable module, not a proof of unrestricted sequence representation.

### Proposition B: moving affine coordinates without changing the reference law

Let \(a(t)\) and \(s(t)>0\) be differentiable deterministic functions and put

\[
Y_t=a(t)+s(t)X_{A(t)}.
\]

Then

\[
dY_t=\left[\dot a(t)+\frac{\dot s(t)}{s(t)}(Y_t-a(t))
                 +s(t)c(t)\mu_0\right]dt
        +s(t)\sqrt{c(t)}\sigma_0dW_t.
\]

The boundary and reset point are \(b_t=a(t)+s(t)b_0\) and \(r_t=a(t)+s(t)r_0\). Values are obtained in the coordinate \((y-a(t))/s(t)\). To preserve the reference QVI, use discount rate \(c(t)r_0^{\rm discount}\), running reward \(c(t)g_0((y-a)/s)\), and the operational refractory rule. Applying Itô's formula cancels the coordinate-velocity terms and reduces the HJB to the original one multiplied by \(c(t)\).

For the infinite-horizon value interpretation, require \(A(t)\to\infty\) as \(t\to\infty\), as well as the usual discounted integrability condition; a clock with finite total operational time instead gives a finite operational horizon. This supplies a solvable time-dependent boundary family. Moving the physical boundary independently while leaving the physical process unchanged is a different problem. It requires swept-mass transport and, for general boundaries, a new hitting law. A coordinate change cannot be counted as extra neural dynamics by itself.

### Proposition B2: exact restricted-family population closure

The controlled-clock construction supplies a concrete exception to the general
moment-closure obstruction. For cell \(i\), fix its full reference reset
semigroup \(P_i(s)\), initial law \(\nu_{i,0}\), and a vector of observable
functions \(z_i(s)\) evaluated on \(P_i(s)\nu_{i,0}\). Choose initial active
point starts for the smooth finite-renewal observables supplied by the new
device kernel. Consider the coupled deterministic clock system

\[
\dot A_i(t)=c_i\bigl(u(t),z_1(A_1(t)),\ldots,z_N(A_N(t))\bigr),
\quad A_i(0)=0,
\quad 0<c_{\min}\le c_i\le c_{\max}.
\]

Assume the clock map is Lipschitz in its clock-state arguments on finite
horizons. Bounded sigmoid-controlled speeds and smooth reference observables
on \([0,c_{\max}T]\) give one sufficient construction. Then the clock ODE has
a unique global solution, and

\[
\nu_i(t)=P_i(A_i(t))\nu_{i,0}
\]

is the exact full active-plus-operational-age law for

\[
\partial_t\nu_i=c_i(t)L_i^*\nu_i.
\]

For a test function in the reference generator's domain, the weak derivative
of \(\langle f,P_i(A_i(t))\nu_{i,0}\rangle\) is the reference derivative
times \(\dot A_i\), which proves the equation. Bounded speed excludes a
finite-time clock explosion. The full law remains on a known one-parameter
semigroup orbit, so one clock scalar per cell represents it exactly; arbitrary
population laws do not lie on that orbit. This is not closure by call/risk
moments and does not contradict `STATE_CLOSURE.md`.

Refractory probability is a bounded full-state observable. Operational event
rate is also available from the reference flux. Expected cumulative count may
be carried as its known additive functional \(M_i(A_i)\); if a Markov-state
formulation uses it for control, include the cumulative counter in the
reference augmented state. Coupling to physical rate \(c_i j_i^0(A_i)\)
inside the speed definition can create an instantaneous algebraic loop;
using reference rate/probability, a causal delay, or a separately proved
contractive algebraic solve avoids that ambiguity.

This exact restricted family suggests a smaller trainable dynamical model:
integrate \(N\) coupled clock coordinates and decode the full-law observables
with the finite-renewal kernel. It does **not** allow arbitrary independent
changes of drift, diffusion and physical refractory duration. Its clock ODE
still needs numerical integration and network-level optimization, and its
sequence capacity and task quality remain empirical questions. An affine
coordinate conjugacy can additionally expose a moving physical boundary,
provided the compensating coordinate-velocity drift is retained.

## 4. Nondimensionalization and time-unit covariance

Choose the positive reset gap \(g\) as the distance scale and \(g^2/D\) as the time scale. Define

\[
\zeta=x/g,\quad t_*=Dt/g^2,\quad \nu=\mu g/D,
\quad r_*=rg^2/D,\quad d_*=Dd/g^2.
\]

Then the active equation is \(d\zeta=\nu\,dt_*+\sqrt2\,dW_{t_*}\), the reset gap is one, and

\[
F_*(t_*;\zeta)=
\Phi\left(\frac{-\zeta-\nu t_*}{\sqrt{2t_*}}\right)
+e^{-\nu\zeta}\Phi\left(\frac{-\zeta+\nu t_*}{\sqrt{2t_*}}\right).
\]

The dimensionless exponential coefficient is

\[
\beta g=\tfrac12(\nu+\sqrt{\nu^2+4r_*}).
\]

The normalized call excess is

\[
\frac{rC}{\kappa g}=\zeta-
 \frac{1-e^{-(\beta g)\zeta}}{\beta g}.
\]

Count is dimensionless; physical rate is \(D/g^2\) times dimensionless rate. Reporting or fitting rate features without their units can create artificial sensitivity under a time-unit change.

Under a change of time unit \(t'=qt\), use

\[
\mu'=\mu/q,\quad D'=D/q,\quad r'=r/q,\quad d'=qd,
\quad\kappa'=\kappa/q,\quad c_{\rm reward}'=c_{\rm reward}/q.
\]

The reference boundary and value are invariant, the corresponding first-hit/count predictions agree, and physical rate changes by \(1/q\). This is **unit covariance**, not numerical mesh convergence. Refining an internal step at fixed physical parameters remains a numerical approximation problem. The repository's canonical clock adapter establishes only equality of compatible external packetizations at one fixed internal mesh.

## 5. A new gain bound for the actual finite-state backend

This section applies directly to the rates and resolvent in the inspected `operators.py`, with fixed geometry and the declared refractory queue.

### Lemma 1: uniformly bounded generator sensitivity

Let \(B(z)=z/(e^z-1)\), with its continuous extension at zero. Then

\[
-1\le B'(z)\le0,\qquad B'(z)+B'(-z)=-1.
\]

The second identity follows by differentiating \(B(-z)=B(z)+z\). For the first, the numerator of \(B'\) is \(e^z(1-z)-1\le0\); the identity then supplies the lower bound. The value at zero is \(-1/2\).

Write the spatial interval as \(\Delta x\) and the upper extent as \(L\). In the implementation,

\[
z(u)=[v_0-(D/L)u-f(x)]\Delta x/D,
\quad k_+(u)=\frac D{\Delta x^2}B[-z(u)],
\quad k_-(u)=\frac D{\Delta x^2}B[z(u)].
\]

Their derivatives have opposite signs and

\[
|k_+'(u)|+|k_-'(u)|=\frac D{\Delta xL}.
\]

Consequently the killed column generator satisfies

\[
\|\partial_uK(u)\|_1\le\frac{2D}{\Delta xL}.
\]

Removing an outward upper-boundary transition cannot increase this bound. The result holds independently of the shape of the frozen financial force and uniformly over the drive.

### Lemma 2: a complete probability step

For \(R_h(u)=(I-hK(u))^{-1}\),

\[
\partial_uR_h=hR_h(\partial_uK)R_h.
\]

Both resolvents are nonnegative contractions in the induced one-norm. For an active probability subvector \(p\) with mass at most one, the active derivative norm is at most \(h\|\partial_uK\|_1\). The exiting event mass is \({\bf1}^Tp-{\bf1}^TR_hp\), so its derivative has magnitude at most the active derivative norm. Counting both the active vector and the new refractory entry gives

\[
\|\partial_u\operatorname{Step}_h(p,\mathrm{age};u)\|_1
\le \frac{4hD}{\Delta xL}.
\]

At fixed drive, the full step including queue shift and reset is column stochastic. Thus probability conservation controls the fixed-drive step, while the displayed derivative controls how feedback can amplify a perturbation.

### Proposition C: finite-horizon feedback sensitivity

Let the map from full probability state to recurrent drive have one-norm Lipschitz constant \(L_U\). The final tanh drive clip in the implementation has Lipschitz constant at most one and does not enlarge it. For two trajectories at the same internal mesh with the same external input,

\[
\|p_n-\widetilde p_n\|_1
\le\left(1+\frac{4hD L_U}{\Delta xL}\right)^n
 \|p_0-\widetilde p_0\|_1
\le e^{4DT L_U/(\Delta xL)}\|p_0-\widetilde p_0\|_1.
\]

The proof splits a one-step difference into a fixed-drive state difference and a same-state drive difference, applies the preceding lemma, and iterates. This is a conservative finite-horizon bound, not a contraction theorem, an error estimate between different-dimensional queues, or a guarantee of task accuracy.

There is a computable improvement over a crude matrix norm. Let \(f_k\in\mathbb R^3\) be the feature row of state \(k\), and let \(w_{ij}\in\mathbb R^3\) be the recurrent weights from cell \(j\)'s three features to cell \(i\). Set \(a_{ijk}=w_{ij}^Tf_k\). Because each cell's state perturbation has zero total mass,

\[
L_U\le\max_j\frac12\sum_i
 \left[\max_k a_{ijk}-\min_k a_{ijk}\right].
\]

This follows by splitting each zero-mass perturbation into equal positive and negative masses. It is unchanged by constant offsets of a cell's feature table, and can be evaluated from a frozen checkpoint without fitting labels.

For a declared permitted amplification \(A_{\max}>1\) over horizon \(T\), the sufficient recurrent guardrail is

\[
L_U\le\frac{\Delta xL}{4DT}\log A_{\max}.
\]

It may be conservative enough to limit useful memory. That tradeoff must be measured rather than removed from the statement.

The companion `check_theory_bounds.py` evaluated this result against the actual FP64 backend, without reading task labels or held-out results: eight probability-model arms, 31 drives per arm, and six stored recurrent checkpoints. The largest centered-finite-difference generator derivative divided by the bound was 1.00000000298, within finite-difference error; the largest full-step derivative ratio was 0.18110. For the actual six financial-map checkpoints, the one-second initial-state amplification upper bound is 25.21–50.43; for polynomial-map checkpoints it is 27.29–79.81. These are conservative mathematical upper bounds, not observed amplification factors. Three hundred random time-unit transformations also preserved the first-hit CDF to a maximum absolute discrepancy of \(5.0\times10^{-16}\). Full diagnostic rows are in `theory_bounds_results.json`.

## 6. Raw-feature readout constraints solve the observed amplification issue directly

The existing head uses normalized features \(z=(\phi-m)/s\) and \(\widehat y=w^Tz+b\). Its sensitivity to raw feature perturbations is governed by \(a=w/s\), not by \(w\). Penalizing only \(\|w\|_2\) does not bound \(\|a\|_2\) when training standard deviations are small.

### Proposition D: an enforceable deterministic readout budget

For a raw head \(\widehat y=a^T\phi+b\) with \(\|a\|_2\le B\),

\[
|\widehat y(\phi+\delta\phi)-\widehat y(\phi)|
\le B\|\delta\phi\|_2.
\]

For paired examples with unchanged targets and
\(E_\phi=(n^{-1}\sum_i\|\delta\phi_i\|_2^2)^{1/2}\), this implies

\[
\operatorname{RMS}(\delta\widehat y)\le BE_\phi,
\qquad
\sqrt{\operatorname{MSE}_{\rm shifted}}
\le\sqrt{\operatorname{MSE}_{\rm reference}}+BE_\phi.
\]

These are finite-data deterministic statements. A distribution-wide conclusion requires a justified distribution-wide feature perturbation bound. The equations do not imply label invariance for transformations, such as amplitude scaling, that also alter the target.

An anisotropic version uses \(a^TQa\le B^2\) and \(\delta\phi^TQ^{-1}\delta\phi\le\epsilon^2\), giving \(|\delta\widehat y|\le B\epsilon\). Estimating \(Q\) on training-only mesh differences is possible, but a positive isotropic floor is required to control directions not present in that calibration set.

### Exact constrained least squares

Center the raw training features and labels, obtaining \(X_c,y_c\). Solve

\[
\min_a n^{-1}\|X_ca-y_c\|_2^2
\quad\text{subject to}\quad a^TQa\le B^2,
\quad b=\overline y-a^T\overline\phi.
\]

The KKT solution is

\[
a(\lambda)=(X_c^TX_c/n+\lambda Q)^{-1}X_c^Ty_c/n.
\]

Use \(\lambda=0\) if a minimum-norm unconstrained solution is feasible; otherwise the active constraint determines a positive scalar \(\lambda\). For \(Q=I\), an SVD of \(X_c/\sqrt n\) evaluates the solution without squaring the condition number, and \(\|a(\lambda)\|_2\) decreases monotonically. A bracketed scalar solve is exact for this convex head problem up to a specified tolerance. It is not hidden-layer learning.

Finite caps must remain distinct from an uncapped control. Select and freeze any cap using training/validation data before fresh evaluation. Multiview versions of the same latent target are correlated observations, not independent target samples. After serialization, measure the actual stored coefficient norm. Storing FP32 raw coefficients and, if necessary, shrinking them radially preserves the intended cap more directly than recomputing \(w_{32}/s_{32}\).

Floating-point arithmetic supplies an additional error. Under ordinary round-to-nearest arithmetic without overflow, a conservative dot-product error bound is

\[
\gamma_{2d+2}\left(\sum_j|a_j\phi_j|+|b|\right),
\quad \gamma_k=ku/(1-ku),\quad u=2^{-24}\text{ for FP32}.
\]

This numerical term must be added when using the exact-real-arithmetic sensitivity theorem to interpret actual predictions. A norm constraint does not prevent cancellation in a large intercept.

### Connecting numerical propagation to the head

For two probability states of equal mass, with feature rows of diameter
\(D_F=\max_{i,j}\|f_i-f_j\|_2\),

\[
\|\delta\phi\|_2\le\tfrac12D_F\|\delta p\|_1,
\qquad |\delta\widehat y|\le\tfrac12BD_F\|\delta p\|_1.
\]

The bound follows from positive/negative parts of the zero-mass signed measure. It is insensitive to constant feature offsets. For a **fixed full Markov generator** \(K\), the backward-Euler versus exact-semigroup state error satisfies

\[
\|R_h^{T/h}p-e^{TK}p\|_1
\le\tfrac12Th\|K^2\|_1\|p\|_1.
\]

One proof writes \(R_h=\int_0^\infty e^{-s}e^{shK}ds\), Taylor-expands around \(s=1\), uses contraction of the semigroup, and notes that an exponential random variable of mean one has variance one. A telescoping sum gives the global bound. Combining it with the readout bound yields a numerical output budget. It does not apply unchanged to the existing feedback-dependent generator and a refractory queue whose dimension changes with the mesh.

## 7. Specific conclusions and work that remains

1. The original-paper mathematical mapping is viable as an analytic module. The original paper genuinely offers an explicit boundary; it does not supply a recurrent regenerative neural process by itself.
2. The latest branch already resolves important reference-model reset and differentiation questions. Its remaining population and moving-boundary limits are real, not omissions to conceal.
3. The new controlled-clock/conjugate family keeps exact laws under an explicitly limited class of time-dependent controls. It provides a well-defined alternative to changing the drift and silently reusing the old formula.
4. The generator derivative bound applies to the current finite-state backend and gives a concrete recurrence sensitivity diagnostic and possible guardrail.
5. The raw-feature norm constraint is a new, exact, gradient-free head-fitting subproblem with a literal perturbation bound. Whether it improves fresh task performance is an experiment, and its total cost includes feature extraction and validation.
6. None of these steps establishes superior multimodal scaling, superior performance to a properly trained Transformer, or replacement of all global credit assignment by local parameter inversion.

## Primary literature for positioning

- He and Xiong, *Rollover Risk and Credit Risk*, Journal of Finance, 2012, DOI above; source for the original corporate-debt free-boundary model.
- He and Xiong, *Dynamic Debt Runs*, Review of Financial Studies, 2012, DOI above; source for strategic creditor-run coordination, which should not be conflated with the JF mechanism.
- Wunderlich and Pehle, *Event-based backpropagation can compute exact gradients for spiking neural networks*, Scientific Reports, 2021, DOI `10.1038/s41598-021-91786-z`; <https://pmc.ncbi.nlm.nih.gov/articles/PMC8213775/>. Exact event gradients already exist for appropriate hard-threshold SNNs. An argument that every conventional SNN necessarily lacks usable gradients is inaccurate.
- Brunel et al., Physical Review Letters 86, 2186–2189, 2001; author-hosted PDF <https://www.columbia.edu/cu/neurotheory/Larry/BrunelPRL01.pdf>. Probability-flux firing and reinjection at reset have longstanding neural-model precedents. The novelty burden lies in the specific endogenous-boundary control, coupled operators, qualification, and useful task behavior, not in probability flux alone.
