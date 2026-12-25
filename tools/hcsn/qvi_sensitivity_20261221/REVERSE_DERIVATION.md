# HCSNQ001 discrete adjoint

The reference forward computation is the unchanged
`codex-rs/hepta-neuron/src/hcsn_qvi.rs`. `reverse.rs` reuses
`Linearization.primal.trace` and differentiates its actual discrete update.
It does not discretize a separately derived continuous adjoint.

## One cell and one time step

Write the boundary, active masses, remaining-age masses and escaped mass as
\(b,m,a,e\). Let \(w(b)\) be the normalized cubic B3 deposit, \(h=DT\),
\(\Delta=SPACING\), \(D=\sigma^2/2\), and \(\kappa=2D/\Delta^2\).
The stored boundary velocity and transport rates are

\[
v=\lambda\{LOW+SPAN\,\operatorname{sigmoid}(d)-b\},\qquad
r=D/\Delta^2+(\mu-v)/(2\Delta),\quad
\ell=D/\Delta^2-(\mu-v)/(2\Delta).
\]

The active transport matrix \(P(v)\) includes the stay probability and the
interior left/right transfers. At the lower/upper ends the outgoing rate is
\(\kappa\), independent of velocity. The full update is

\[
\begin{aligned}
b^+&=b+hv, & m^+&=P(v)m+a_0w(b^+),\\
a_k^+&=a_{k+1}\quad(0\le k<A-1), & a_{A-1}^+&=h\kappa m_0,\\
e^+&=e+h\kappa m_{M-1}.&&
\end{aligned}
\]

The reset coordinate is **the new boundary**. For any incoming cotangent,
define

\[
\beta=\bar b^++a_0\langle\bar m^+,w'(b^+)\rangle,\qquad
\bar v=h\beta+\langle\bar m^+,P'(v)m\rangle.
\]

The transport contribution to \(\bar v\) expands to

\[
\frac{h}{2\Delta}\left[
\sum_{j=1}^{M-1}m_j(\bar m^+_{j-1}-\bar m^+_j)
-\sum_{j=0}^{M-2}m_j(\bar m^+_{j+1}-\bar m^+_j)
\right].
\]

There are no derivatives of the fixed end-killing rates. The other pullbacks
are

\[
\begin{aligned}
\bar a_0&\mathrel{+}=\langle\bar m^+,w(b^+)\rangle,
&\bar a_{k+1}&\mathrel{+}=\bar a_k^+,\\
\bar m&\mathrel{+}=P(v)^\top\bar m^+
 +h\kappa\bar a^+_{A-1}\,\mathbf e_0
 +h\kappa\bar e^+\,\mathbf e_{M-1},
&\bar e&\mathrel{+}=\bar e^+,\\
\bar b&\mathrel{+}=\beta-\lambda\bar v,
&\bar d&=\lambda SPAN\,\operatorname{sigmoid}'(d)\bar v.
\end{aligned}
\]

The drive pullback then reaches input weights, inputs, bias, lower-layer
boundaries, self feedback and the signed Call/Risk gains. Observation
pullbacks include both the mass coefficients and their boundary dependence.
In particular, the waiting-phase Call value and regenerated Risk amplitude
depend on the current boundary. Dropping those derivatives, the velocity
dependence of transport, or \(w'(b^+)\) would give an incomplete gradient.

## Readout and initial state

The mean-boundary feature contributes its cotangent at every time step;
the final-boundary feature contributes only at the last state. The affine
readout produces the 90 head-parameter gradients directly and initializes
those eight feature cotangents.

Initially \(m_0=w(b_0)\) and
\(b_0=LOW+SPAN\operatorname{sigmoid}(p_{68+c})\). After the reverse sweep,

\[
\bar p_{68+c}=SPAN\operatorname{sigmoid}'(p_{68+c})
\left\{\bar b_0+\langle\bar m_0,w'(b_0)\rangle\right\}.
\]

Thus initial-boundary learning also includes the initial probability
deposit. `deposit_derivative` differentiates the stored normalization and
uses the smooth cubic basis, including support changes at B3 knots.

## Complexity and verification boundary

There is one backwards traversal of the retained primal trace. For fixed
topology, its work is \(O(T\,CELLS\,(ACTIVE+AGE))\), with constant-size
adjoint state and a \(T\times5\) input-gradient output. The original
retained trace still uses \(O(T)\) memory. No parameter-basis JVP is called
by `vjp`; a larger trainable topology would also contribute its connection
count to the per-step work.

`verify_reverse.rs` checks all 166 parameter coordinates, 15 input
coordinates across first/middle/final time steps, and one dense joint
parameter/input direction, on the teacher, raw, folded and knot fixtures.
It compares with JVP contractions and with two central-difference step sizes
of the **original forward scalar loss**. The dense direction is the adjoint
identity \(\langle c,J\delta\rangle=\langle J^\top c,\delta\rangle\).
These checks establish implementation sensitivity accuracy, not task
generalization, training speed against other architectures, or convergence
of the probability discretization. Reported derivative timings exclude
primal construction and are not end-to-end training timings.
