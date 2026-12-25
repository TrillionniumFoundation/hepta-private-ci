# Same-clock composition through actual free boundaries

This document concerns the separate finite-step operator in
[stack.py](stack.py). Each component follows the
[temporal law](../fixed_upper_temporal_20261222/THEORY.md) and
[closed-loop reverse](../fixed_upper_closed_loop_20261222/REVIEW.md).
These results concern the declared discrete model, not an exact continuous
moving-boundary PDE or a validated biological neuron.

## 1. Internal state and communication

For layer \(\ell\), write \(x_\ell\) for its three actual boundaries and
three active/FIFO population laws. With 16 active bins and four refractory
slots per cell, its ambient state dimension is \(3(1+16+4)=63\).
Preserving each cell's unit mass leaves a physical tangent dimension of 60.

The default outgoing message contains the three normalized actual
boundaries. This is three-dimensional communication between layers; it does
not reduce the internal probability law to three coordinates or to a scalar.

| Message contract | Width | Order |
| --- | ---: | --- |
| boundary | 3 | normalized actual boundaries |
| dual | 6 | actual population Call/Risk, cell-major |
| boundary_dual | 9 | all three boundaries followed by six cell-major Call/Risk values |

For fixed endpoints \(b_{\rm lo},b_{\rm hi}\), the boundary message is

\[
 m_i={b_i-b_{{\rm lo},i}\over b_{{\rm hi},i}-b_{{\rm lo},i}}.
\]

It lies in \([0,1]\) on the invariant state domain. The endpoints are fixed
configuration quantities, not learned parameters. This message is not clipped.

## 2. The same-clock causal map

Let \(x_{\ell,k}\) denote the state immediately before clock \(k\).
Let \(F_\ell\) include the cost equilibrium, actual-boundary relaxation,
ALE probability solve and FIFO transfer. Let \(G_\ell\) be the selected
message map on the updated actual state. At each clock,

\[
 u_{1,k}=u_k,\qquad
 x_{\ell,k+1}=F_\ell(x_{\ell,k},u_{\ell,k};\theta_\ell),
\]
\[
 m_{\ell,k}=G_\ell(x_{\ell,k+1}),\qquad
 u_{\ell+1,k}=m_{\ell,k}.
 \tag{1}
\]

Layers execute in increasing order within this clock. An upper layer uses
the lower post-step state at the same clock, not a lower-layer future
clock. There is no upper-to-lower feedback or simultaneous depth equilibrium.

Induction on time and layer proves that \(x_{\ell,k+1}\) depends only on
initial states and external inputs through clock \(k\). Changing a later
external input cannot alter any earlier output.

The implementation evaluates the complete first-layer sequence, then the
complete second-layer sequence, and so on. This is another valid topological
order of exactly the same directed graph as (1). Every cross-layer edge
connects the lower post-step state at \(k\) to the upper input at \(k\).
The availability of future lower outputs during offline evaluation creates
no dependency on those outputs in an earlier upper state.

Clocks agree in the current constructor. Different clocks would require an
explicit interpolation or scheduling contract and its derivatives.

## 3. Invariance and finite-horizon differentiability

For each layer, take the product of its admitted boundary intervals and
unit-mass nonnegative population simplices. For any finite input, an
admitted cost controller returns targets inside its cost box. Actual
boundaries update by a convex combination, and the population/FIFO map
preserves nonnegativity and total mass.

The product of these domains over a finite stack depth is invariant.
The first layer preserves its domain; its message is finite on that compact
domain; the next layer therefore preserves its domain. Induction completes
the argument. This establishes bounded physical states without an
incremental-contraction assumption.

On the admitted open extension, the cost-equilibrium implicit function,
B3 deposit, linear solve, actual-boundary observations and messages are C1.
Their finite composition is C1. Finite-horizon BP therefore applies to the
declared mathematical graph. The implementation uses converged
scalar/equilibrium solves and differentiates their mathematical equations,
not floating-point solver branches.

A global full-feedback contraction theorem does not follow from composition
alone. The existing default single-layer parameters did not satisfy the
conservative global sufficient bound. Product-domain invariance and finite-
horizon differentiability do not require that stronger property.

## 4. Actual-boundary message derivatives

Let \(R_\ell=\operatorname{diag}(1/(b_{\rm hi}-b_{\rm lo}))\), and let
\(S_b\) select actual boundary coordinates from a state. For boundary-only
communication,

\[
 G_\ell'=R_\ell S_b,\qquad
 \overline b_{\ell,k+1}\mathrel{+}=R_\ell^T\lambda_{\ell,k},
 \tag{2}
\]

where \(\lambda_{\ell,k}\) is a message cotangent. This seed attaches to the
post-step actual boundary, not directly to the instantaneous equilibrium
target.

For \(b^+=q b+\alpha t\), it has both paths

\[
 \overline b_{\rm old}\mathrel{+}=qR_\ell^T\lambda_{\ell,k},
 \qquad
 \overline t\mathrel{+}=\alpha R_\ell^T\lambda_{\ell,k}.
 \tag{3}
\]

The target seed then passes through the implicit cost controller into the
old population summary, inputs and controller parameters. Other state,
observation and event seeds add the usual generator and geometry terms
through the component VJP.

Holding the old state and input fixed, the direct parameter contribution is

\[
 {\partial m_{\ell,k}\over\partial\theta_\ell}
 =R_\ell\alpha\,{\partial t_{\ell,k}\over\partial\theta_\ell}.
 \tag{4}
\]

This is not the complete sequence derivative: parameter effects on earlier
populations and boundaries also propagate through temporal recurrence.

Dual messages additionally use the actual population observation derivative,
including active and refractory fields and their boundary derivatives.
A differentiable population message does not make the specified
single-trajectory reset jump continuous.

## 5. Reverse through depth and time

The next layer's complete sequence reverse supplies a cotangent for its
input at every clock, including effects on its later states and losses.
The layer below combines this with any external message loss seed:

\[
 \lambda_{\ell,k}
 =\lambda_{\ell,k}^{\rm external}+\overline u_{\ell+1,k}.
 \tag{5}
\]

Before reversing a component step, add \(G_\ell'^T\lambda_{\ell,k}\) and
the local observation derivative to the state cotangent carried from the
next time step. Event losses remain separate because an event is a
transition output, rather than solely an observation of the new state.

For a combined state seed \(a_{\ell,k+1}\), one-step partials
\(A=F_x\), \(B=F_u\), \(T=F_\theta\) give

\[
 p_{\ell,k}=A^Ta_{\ell,k+1},\qquad
 \overline u_{\ell,k}=B^Ta_{\ell,k+1},\qquad
 \overline\theta_\ell\mathrel{+}=T^Ta_{\ell,k+1}.
 \tag{6}
\]

The component VJP includes the specified direct observation/event terms.
Parameters shared across clocks receive their sum over all clocks.
Initial-state cotangents are returned for a future initializer owner.

The implementation follows a reverse topological order: descending layers,
then descending clocks inside each layer. It reconstructs a one-step
Sequence from the retained forward trace, puts the normalized-boundary
cotangent into the terminal state seed, and passes the dual components
through the observation seed. The returned old-state cotangent becomes
the next reverse clock's carry.

Thus lower-layer parameter gradients include both its own temporal memory
and the upper layers' complete message paths. No additional manual
derivative through the scalar boundary inverse belongs outside the
component VJP.

## 6. A stationary stack and its local Jacobian

Suppose a constant external input admits a joint stationary state. One can
characterize equilibria recursively: find the first layer's equilibrium at
that input, evaluate its constant message, find the second layer's
equilibrium at that message, and continue. This construction presupposes
the required conditional equilibria; it is not a global existence or
uniqueness proof.

At a joint equilibrium define

\[
 A_\ell=F_{\ell,x},\quad B_\ell=F_{\ell,u},\quad
 C_\ell=G_\ell',\quad D_\ell=B_\ell C_{\ell-1}\quad(\ell>1),
 \tag{7}
\]

where each derivative is evaluated at its own actual stationary state and
incoming message. Holding the external input fixed,

\[
 \delta x_1^+=A_1\delta x_1,\qquad
 \delta x_\ell^+=A_\ell\delta x_\ell+D_\ell\delta x_{\ell-1}^+.
 \tag{8}
\]

The complete one-step Jacobian is block lower triangular. Its diagonal
blocks are \(A_\ell\), its blocks above the diagonal vanish, and

\[
 J_{\ell k}=D_\ell D_{\ell-1}\cdots D_{k+1}A_k,\qquad k<\ell.
 \tag{9}
\]

The \(A_k\) factor is essential: the message uses a lower updated state,
not its old state.

Each component preserves each cell's mass for every input. Consequently
\(A_\ell\) preserves the zero-mass tangent space and the columns of
\(B_\ell\) have zero mass. With orthonormal per-layer tangent bases
\(E_\ell\) and \(E=\operatorname{blockdiag}(E_\ell)\), the projected
Jacobian \(J_T=E^TJE\) is also block lower triangular, with diagonal

\[
 A_{\ell,T}=E_\ell^TA_\ell E_\ell.
\]

Its characteristic polynomial factors:

\[
 \det(zI-J_T)=\prod_\ell\det(zI-A_{\ell,T}),
 \qquad
 \rho(J_T)=\max_\ell\rho(A_{\ell,T}).
 \tag{10}
\]

This is an exact algebraic property of the causal cascade. It does not
allow spectra to be taken from different inputs or states. Upper layers
receive their actual stationary messages, usually not zero. A single-layer
zero-input numerical spectrum cannot simply be copied to all layers.

If the exact conditional tangent radii at an exact joint fixed point are
below one, the finite-depth C1 stack is locally asymptotically stable on
its conserved-mass manifold. Floating-point spectra and residuals provide
numerical evidence, not a validated or global stability proof.

The lower off-diagonal blocks still influence transient amplification and
conditioning. Repeated or nearby eigenvalues can produce polynomial factors
in matrix powers. Depth can increase transient state or gradient growth
even while (10) lies inside the unit disk. No depth-independent contraction
or gradient bound follows from the spectrum union.

## 7. Scope

Boundary-only communication gives a concrete differentiable path through
the actual free boundary while retaining each layer's probability law,
reset and refractory memory. It establishes a composable finite-step
network operator and its reverse.

It does not establish scalar-state neuron dynamics, biological equivalence,
multimodal pretraining capability, global token mixing, superior accuracy,
lower training time, energy savings, or replacement of BP by weight editing.
Those require separate methods and measurements. The composition also does
not resolve continuum-gradient limits or stability of arbitrary trained
parameters.
