# Continuous boundary flow, bistability and trainability

This is an analytic study of the **boundary-control subsystem with the other drive terms held fixed**. It is derived from the actual `Model::step` law in `codex-rs/hepta-neuron/src/hcsn_qvi.rs`, source SHA256 `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28`. It does not freeze those terms in the running model, change the population law, or claim a bifurcation of the complete renewal network. No model execution is required for the following calculations.

## 1. Exact normalized control equation

Let `a=LOW`, `S=SPAN`, `rho=RELAXATION`, and define

\[
s=2(b-a)/S-1\in[-1,1].
\]

The actual drive contains `parameters[44+cell] * s`. Denote this self coefficient by \(k\) and hold the remaining input, lower-cell messages, bias and Call/Risk contributions at a constant total \(u\). Then

\[
\dot b=\rho\{a+S\sigma(ks+u)-b\}
\quad\Longleftrightarrow\quad
\dot s=\rho\{\tanh((ks+u)/2)-s\}.                       \tag{1}
\]

The interval remains invariant: the vector field points inward at both endpoints for finite \(k,u\). The registered Euler update is the convex combination

\[
s_{n+1}=(1-\eta)s_n+\eta\tanh((ks_n+u)/2),
\qquad \eta=\rho\,dt=0.01875.
\]

Thus a continuous signal can have distinct stable operating regimes without inserting a Heaviside step into the messages.

## 2. A precise critical point and stable branches

At \(u=0\), equilibria satisfy \(s=\tanh(ks/2)\). For \(k\le2\), the only equilibrium is zero. For \(k<2\), it is asymptotically stable. At \(k=2\), the linear term vanishes and

\[
\dot s=-\rho s^3/3+O(s^5),
\]

so convergence remains attractive but is not exponential near zero.

For \(k>2\), zero is unstable and there are exactly two further equilibria \(\pm s_*\), both stable. To see uniqueness on the positive side, \(\tanh(ks/2)-s\) has positive derivative at zero, negative value at one, and strictly negative second derivative on \((0,1)\). It crosses zero exactly once after its maximum. Its derivative at that crossing is negative. Symmetry gives the negative branch.

The local amplitude follows from the cubic expansion:

\[
s_*^2=12(k-2)/k^3+O((k-2)^2),\qquad k\downarrow2.
\]

An explicit potential is

\[
U(s)=\rho\left\{\frac{s^2}{2}-\frac{2}{k}
\log\cosh((ks+u)/2)\right\},\qquad \dot s=-U'(s),
\]

with the \(k=0\) case taken directly from (1). This establishes the scalar gradient-flow structure, not a potential for the coupled population dynamics.

For \(k>2\), stationary input-response branches are described exactly by

\[
u(s)=2\operatorname{atanh}(s)-ks.
\]

The folds occur at \(s_f=\pm\sqrt{1-2/k}\), with corresponding inputs \(u_f=u(s_f)\). Between these two fold inputs there are three scalar equilibria. Outside them there is one. The outer branches are stable and the central branch is unstable. This gives a concrete conditional hysteresis mechanism.

## 3. Smooth dynamics do not imply well-conditioned stationary gradients

At the symmetric stable equilibrium, implicit differentiation gives

\[
\left.\frac{\partial s_*}{\partial u}\right|_{s=u=0}
=\frac{1}{2-k},\qquad k<2.
\]

This response diverges as \(k\uparrow2\), although the vector field is analytic. The missing implicit-function condition at the critical point is the actual reason; value matching and smooth pasting of local financial fields do not supply it.

For a **finite** horizon \(T\), start from \(s(0)=0\) independently of \(u\). Along \(u=0\), the exact input sensitivity is

\[
z(T)=\frac{\partial s(T)}{\partial u}
=\begin{cases}
\dfrac{\exp[\rho(k/2-1)T]-1}{k-2},&k\ne2,\\[4pt]
\rho T/2,&k=2.
\end{cases}                                                     \tag{2}
\]

The apparent singularity at \(k=2\) is removable for finite \(T\). For \(k>2\), however, sensitivity on the symmetric unstable trajectory grows exponentially with the horizon. Finite-horizon differentiability, stationary branch differentiability and useful training conditioning are three different properties.

The exact Euler sensitivity on the zero trajectory is equally explicit:

\[
z_n=\begin{cases}
\dfrac{[1+\eta(k/2-1)]^n-1}{k-2},&k\ne2,\\[4pt]
n\eta/2,&k=2.
\end{cases}
\]

For continuous time and constant \(u\), any \(k<2\) gives a scalar contraction rate at least \(\rho[1-\max(k,0)/2]\). This statement does not include dynamic Call/Risk state feedback or cross-cell terms. An invariant bounded state alone is insufficient to extend it to the complete network or arbitrary Euler step.

## 4. Relationship to the saved raw model

The stored raw checkpoint in the v3 archive has self coefficients

```
[2.690248489379883, 3.371171236038208, 2.6359381675720215,
 1.5587453842163086, -1.4836505651474, 4.229549407958984,
 2.955023765563965, 1.404245138168335]
```

Five of eight exceed the scalar critical value 2. This means a proof relying on every scalar self term being globally contractive cannot apply directly to this raw checkpoint. It does **not** prove that any particular cell is at a critical point or on an unstable trajectory: the real \(u\) includes time-varying input, other cells and population-dependent phase values.

The values come from `RAW_RESULTS.zip: inverse_output/raw_parameters.json` in `tools/hcsn/reachable_inverse_20261221`, archive SHA256 `f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73`. This read is arithmetic on a saved checkpoint, not a new trajectory or stability experiment.

## 5. What this resolves for the proposed network

“Phase-space transitions” can be made a precise mathematical statement for the boundary controller: a pitchfork at zero input, fold curves at nonzero input, critical slowing and finite-horizon sensitivities all follow from the actual control form. These are potential mechanisms for persistent internal states and tunable responsiveness.

Spiking remains a separate population-law object: first-passage flux, refractory transport and reinjection determine repeated firing. Establishing a full-network bifurcation or an advantage in event-based learning requires the coupled law and its stability spectrum. Replacing binary messages by continuous boundaries makes ordinary differentiation available; it does not remove critical conditioning, recurrence credit assignment or the requirement that an edited model improve on a fresh autonomous trajectory.
