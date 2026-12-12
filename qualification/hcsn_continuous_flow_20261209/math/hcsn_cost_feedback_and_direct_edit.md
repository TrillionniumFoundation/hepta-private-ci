# Cost feedback, differentiable boundary messages and direct boundary-target editing

This note defines a stationary-input neural block using the verified HX
cost-conditioned family. It is a mathematical architecture construction,
not a claim that a changing input stream has the same stationary optimal
control value. The exact generator and running cash flow stay fixed.

## 1. A domain on which all transmitted quantities are differentiable

Choose a compact cost interval `[K_l,K_h]` strictly inside `(0,Kmax)`.
For active observations restrict the log input to a compact set satisfying
`x >= c(K_l)+d_min`, with d_min>0. Thus the entire declared cost interval
keeps the observation strictly above the intervention threshold. Let

\[
\kappa(z)=K_l+(K_h-K_l)\operatorname{sigmoid}(z),
\quad \Delta K=K_h-K_l.
\]

Use the optimized active continuation value U(K,x), event-count channel
N(K,x), and physical neural boundary `b_n(K)=b0 exp(c(K))`. They satisfy

\[
U_K=-N,\quad
c_K=-\frac{\gamma}{\rho Q},\quad
(b_n)_K=b_n c_K,
\]

\[
\boxed{N_K=-\frac{\gamma^2N}{\rho^2Q}<0,}
\quad \rho=1-se^{-\gamma(a-c)}.
\]

The last identity follows from `N_c=gamma N/rho`. It applies to active
observations held fixed in the original log coordinate, not to an initial
state crossing the intervention boundary. These derivatives are bounded
on the chosen compact domain.

## 2. A consistent restoring/risk feedback without changing the generator

For fixed external features h, define the neuron's stationary cost by

\[
\boxed{
K=G(K)=\kappa(w^Th+\beta+g_EU(K,x)-g_NN(K,x)),
\quad g_E,g_N\ge0.}
\]

High continuation value raises the intervention cost and lowers the
intervention boundary; high event risk reduces the cost and raises the
boundary. This gives the proposed restoring and regenerative roles an
explicit controller interpretation. It does not insert the old prices
into a different drift and then reuse their old pricing equations.

Since `U_K=-N` and `N_K<0`,

\[
G_K=\kappa'(z)[-g_EN-g_NN_K].
\]

The value feedback contributes a negative slope; the risk feedback can
contribute a positive slope. Multiple stationary solutions are possible
in principle outside a uniqueness domain, but are not established merely
by these signs.

Let `N_max` and `M_N` be upper bounds for N and |N_K| on the declared
domain. A sufficient contraction condition is

\[
q_*:=\frac{\Delta K}{4}(g_EN_{\max}+g_NM_N)<1.
\]

G maps the closed cost interval into itself and is a contraction there.
Banach's theorem gives one and only one fixed point for every allowed h,x.
The bound is deliberately sufficient and can be conservative. It makes
explicit which feedback gains remain trainable without losing uniqueness.

The implicit derivatives are

\[
K_w=\frac{\kappa'(z)h}{1-G_K},\quad
K_\beta=\frac{\kappa'(z)}{1-G_K},\quad
K_{g_E}=\frac{\kappa'(z)U}{1-G_K},\quad
K_{g_N}=-\frac{\kappa'(z)N}{1-G_K}.
\]

If x also depends on the external input, its explicit chain through U_x
and N_x must be added. Derivatives of financial parameters require their
own complete frozen-family chain; they are not supplied by holding f fixed.

## 3. Boundary messages and full stationary event flow

A feedforward layer may transmit b_n, a safety margin, or the declared
U/N/activity observations to the next layer. Each block is C1 on its
admitted domain, so a finite composition supports ordinary chain-rule BP.
There is no 0/1 step in the inter-layer boundary message. This says nothing
about the costs of training a useful representation.

For x>c the exact fixed-generator firing density is

\[
j_K(t)=\sum_{n\tau<t}
h(x+na-(n+1)c(K),t-n\tau),
\]

where h(z,t) is the one-episode first-passage density. Its cost derivative is

\[
\boxed{
\partial_Kj_K(t)
=-c_K\sum_{n\tau<t}(n+1)
\partial_z h(x+na-(n+1)c,t-n\tau).}
\]

The cumulative event-count formula uses the corresponding first-passage
CDF and the same `(n+1)` factor. The factor records the initial distance
and every reset distance, all of which change with the threshold. Keeping
only the initial-distance derivative loses the complete birth history.
Positive initial/reset distances give a smooth zero-time extension of the
density and CDF at generation onset. An initial state at or below c has
an immediate-event atom and needs a separately defined interface.

For a recurrent stationary circuit, let G now be the vector controller and
J its complete cost Jacobian, including inter-cell boundary derivatives.
A declared invariant cost box and a bound `||J||<1` give the same existence
and uniqueness result. For a scalar loss the exact implicit adjoint solves

\[
(I-J)^T\lambda=\partial_K L,
\qquad
\frac{dL}{d\theta}=\partial_\theta L+
\lambda^T\partial_\theta G.
\]

This is a differentiable stationary circuit construction. It is not a
proof for arbitrary zero-delay population feedback, and it does not remove
time-history storage in an independently defined nonstationary model.

## 4. A constructive direct edit when internal boundary targets are supplied

Suppose each training record supplies a valid desired threshold c_s*,
features h_s and active state x_s. Convert it to `K_s*=K(c_s*)` strictly
inside `(K_l,K_h)`, so that its logit coordinate is finite. The endpoints
cannot be realized by finite controller coefficients. A positive margin
from these endpoints is needed to bound the inverse-logit conditioning.
Compute the exact U_s and N_s at that target. With the
feedback gains fixed inside the contraction domain, define

\[
z_s^*=\operatorname{logit}
\frac{K_s^*-K_l}{K_h-K_l},
\qquad
y_s=z_s^*-g_EU_s+g_NN_s.
\]

The parameter equation becomes linear:

\[
w^Th_s+\beta=y_s.
\]

Writing H for the design with a constant column and theta for `(w,beta)`,
all coefficients of this controller can be fitted without BP by

\[
\theta_\lambda=(H^TH+\lambda I)^{-1}H^Ty,
\qquad \lambda>0.
\]

All coefficients, including the constant term, are penalized in this
displayed ridge construction. It is distinct from the unpenalized CE bias
in the actual frozen-head experiment. Exact interpolation is possible
only with the appropriate rank and compatibility conditions; ridge does
not generally interpolate the supplied targets.

For an exact interpolation, K_s* is a fixed point of the edited controller.
Uniqueness then proves that the actual solved neuron realizes that target
boundary, rather than merely fitting an unrelated surrogate label.
For an approximate fit with scalar logit residual e_s, the contraction
estimate gives

\[
|K_\theta(h_s,x_s)-K_s^*|
\le\frac{\Delta K}{4(1-q_*)}|e_s|.
\]

Multiplying by a bound for |(b_n)_K| converts this into a physical-boundary
error bound. The estimate follows by evaluating the edited map at K_s*,
using the sigmoid Lipschitz constant, then applying the contraction
residual bound. In a feedforward graph, exact compatible internal targets
can be realized layer by layer; approximate errors require propagation
through the later layers' Lipschitz factors.

This provides a precise BP-free editing problem, with a realizability
condition and an output error bound. It does not supply the useful internal
targets from final task labels. Choosing those targets, preserving old
task behavior, controlling design conditioning and outperforming BP in
total training time remain separate learning problems. If recurrent
couplings are also edited, their contraction constraints must be enforced;
an unconstrained ridge solve does not automatically preserve them.
