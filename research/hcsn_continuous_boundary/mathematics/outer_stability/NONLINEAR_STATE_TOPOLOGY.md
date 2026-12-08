# Why full-law linear stability still needs a separate nonlinear argument

## A concrete obstruction to an immediate C1-semiflow shortcut

The weighted linear-state estimate in [FULL_LAW_LINEAR_STABILITY.md](FULL_LAW_LINEAR_STABILITY.md) does not automatically imply nonlinear stability by the usual differentiable-semiflow principle. In the weighted L1 topology used there, a simple short-time joint differentiability statement is actually false for the reset-law family. The following counterexample identifies the missing regularity rather than assuming it away.

Consider the fixed-boundary half-line process with active generator \(D\partial_{yy}+v\partial_y\), deterministic refractory delay \(\tau\), and release position \(g>0\). Write \(P_g(t)\) for its complete-law transition operator. Fix \(0<T<\tau\) and a stationary initial law \(\pi_{g_0}\) whose refractory density is the positive constant \(j_0\). Allow perturbations in the complete initial law's weighted L1 norm and in the release position \(g\), while retaining a positive reset gap.

For small \(\varepsilon>0\), put \(d_\varepsilon=\varepsilon^4\). Add a refractory packet of total mass \(\varepsilon\), supported in remaining ages

\[
 [T-d_\varepsilon,\ T-d_\varepsilon/2].
\]

Remove the same mass from a fixed smooth age density supported strictly inside \((T,\tau)\). Let this zero-total-mass perturbation be \(\eta_\varepsilon\). It has

\[
 \|\eta_\varepsilon\|_{\mathcal X}=2\varepsilon,
\]

and \(\pi_{g_0}+\eta_\varepsilon\) remains a nonnegative probability law for sufficiently small \(\varepsilon\). Only the height of the added packet grows; the topology imposes no L-infinity bound on it.

By time \(T\), the added packet has just released and diffused for durations between \(d_\varepsilon/2\) and \(d_\varepsilon\). Compare its laws under release positions \(g_0\) and \(g_0+\varepsilon\). Their diffusion width is \(O(\sqrt{d_\varepsilon})=O(\varepsilon^2)\), while their spatial displacement is \(\varepsilon\). Their active probability densities therefore become almost disjoint. More explicitly, use the test half-line with dividing point \(g_0+\varepsilon/2\). The constant drift displaces either packet by at most \(v d_\varepsilon=o(\varepsilon)\), and Gaussian tails across that divider are \(O(e^{-c/\varepsilon^2})\), uniformly over the packet's release times. Killing at the distant zero boundary contributes at most \(O(e^{-c'/\varepsilon^4})\) since the reset gap remains positive. Thus

\[
 \|(P_{g_0+\varepsilon}(T)-P_{g_0}(T))\eta_\varepsilon\|_{\mathcal X}
 \geq 2\varepsilon(1-o(1)). \tag{1}
\]

The removed smooth packet has not released by \(T\), and its remaining-age evolution is independent of \(g\), so it contributes exactly zero to this mixed difference. A second release from the new packet is impossible before \(T\), because another full refractory delay would be required; any immediate new hit is already covered by the exponentially small killing term.

Suppose the map

\[
 (g,p)\longmapsto P_g(T)p
\]

were jointly Frechet differentiable at \((g_0,\pi_{g_0})\) in \(\mathbb R\times\mathcal X\). Its derivative in \(p\) must be \(P_{g_0}(T)\), since the map is exactly linear in that argument. The derivative along \(g\) alone would give a remainder \(o(\varepsilon)\). Subtracting that one-parameter expansion from the asserted joint expansion would require

\[
 \|(P_{g_0+\varepsilon}(T)-P_{g_0}(T))\eta_\varepsilon\|_{\mathcal X}
 =o(\varepsilon+\|\eta_\varepsilon\|_{\mathcal X})=o(\varepsilon),
\]

contradicting (1). The construction uses admissible nonnegative, normalized initial laws, so restricting to probability states does not remove it.

## What follows, and what does not

This counterexample concerns joint strong-state differentiability for a prescribed constant-boundary family at a short time. It does **not** refute finite-dimensional neural-parameter differentiability along the fixed initialization used by the implemented network, the proved linearized full-state estimate, or the possibility of nonlinear local stability. It also does not on its own prove that the autonomous feedback flow fails the same differentiability property; that would require a separate argument controlling its boundary response.

It does show that a generic citation to a C1 flow on weighted L1 cannot substitute for the missing proof. A viable next route is to prove joint differentiability of a **fixed-time map after more than one refractory delay**: an initial age packet must then either have diffused for a positive interval or passed through a positive-gap hitting-time density, which can regularize the preceding obstruction. Another route is a stronger initial-density topology or a weaker transport-sensitive output norm, together with the corresponding linear stability bound. Each route must establish its actual nonlinear remainder estimate; none is supplied merely by the bounded stationary tangent vector \(S=(j/v)(\chi-\pi)\).

The positive result and the obstruction therefore fit together: the entire linearized scalar-neuron law is exponentially stable in a precise weighted space, while a nonlinear stability claim still needs an appropriately proved state topology and finite-time solution-map regularity.
