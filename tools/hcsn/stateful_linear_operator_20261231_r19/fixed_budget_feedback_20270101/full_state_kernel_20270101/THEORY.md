# Fixed-dual two-cell full-state kernel qualification

## Model and sufficient state

Keep the original absolute endpoint, two known independent passive cells,
constant parameters, deterministic reset/refractory rules, quadratic matched
drift energy, and a fixed finite dual. The terminal cost depends on complete
counts through the original pair potential and on the cumulative resource
event. At an intermediate time the state retains phase, active coordinate or
refractory age, both new counts, and therefore the accumulated resource.

The paid cost is the potential difference C(N_s)-C(N_0). The future is Markov
given this complete state. Thus the optimal prefix likelihood ratio is a
function of the retained state alone:

R(S_s) = exp(-paid_cost/lambda) H_delta(s,S_s) / H_delta(0,S_0).

Consequently the passive and controlled conditional prefix path laws given
S_s coincide. The relative entropy of the complete prefix law equals the
relative entropy of this mixed discrete/continuous one-step state kernel.
This sufficiency fails for omitted counts, omitted ages, hidden physical
parameters, or unrecorded timing/path costs without further augmentation.

## Independent passive kernel

Write f_beta(d,t)=d exp(-(d-beta*t)^2/(4 D t))/sqrt(4 pi D t^3)
for t>0, and zero for t<=0. Write

K_beta(t,x,y) = exp(-beta*(y-x)/(2D)-beta^2*t/(4D)) /
sqrt(4 pi D t) * [exp(-(y-x)^2/(4Dt))-exp(-(y+x)^2/(4Dt))].

For an initially active cell, let s be the split time. The active, zero-new-hit
layer has density K_beta(s,x,y). For n>=1 new hits and an active state, put
t=s-n*h and d=x+(n-1)*a. For t>0 the layer density is

exp(beta*(d+a-y)/(2D)-beta^2*t/(4D))/sqrt(4 pi D t)
* [exp(-(d+abs(y-a))^2/(4Dt))-exp(-(d+y+a)^2/(4Dt))].

Its derivation is the convolution integral from 0 to t of
f_beta(d,u) K_beta(t-u,a,y) du: the Laplace transform of the first-passage
density multiplies each image resolvent by exp((beta-sqrt(beta^2+4Dq))*d/(2D)),
which shifts the two image distances by d. This also proves positivity and
identifies the exact count layer. The formula has different analytic branches
at y=a, which are integrated separately.

The refractory layer with n>=1 new hits and age z has density
f_beta(x+(n-1)*a, s-(n-1)*h-z), 0<=z<h. The positive-time condition determines
the exact finite age support. Initial refractory age z0 introduces the
deterministic initial wait d0=h-z0. If s<d0, keep the age atom z0+s with count
zero; if s=d0, keep the active reset atom a with count zero. If s>d0, apply
the active formulas with x=a and time s-d0. These are real physical waits.

The two-cell passive kernel is the product of these count-labelled layers and
atoms. It is not the product of unlabelled marginal phase densities.

## Controlled kernel and original objective

Let P_step denote the complete passive kernel and Q_step=R P_step. Then

integral Q_step = 1,
integral q_delta(S) Q_step(dS) = q_delta(S_0).

Let J_delta=V_delta-delta*q_delta be the original-cost continuation value.
The chain rule for relative entropy, together with prefix-state sufficiency,
gives the original-objective decomposition

E_Q[paid_cost + J_delta(S_s)] + lambda KL(Q_step || P_step) = J_delta(S_0).

An explicit check is also available: lambda*log R=-paid_cost+
lambda*log H_current-lambda*log H_root, so the summed integrand equals
V_delta(root)-delta*q_delta(current). Therefore the objective identity is
mathematically linked to the mass/risk tower; it is not a third independent
learning or task-performance experiment. The driver nevertheless records
paid cost, continuation value and step KL separately and uses candidate
continuation outputs under an independently constructed physical kernel.

## Tail control and finite numerical scope

For y>=U>=a, the n>=1 active-layer tail is bounded by

exp(beta*d/D) NormalSurvival((U+d-a+beta*t)/sqrt(2Dt)).

This follows by dropping the subtracted image. For n=0, drop the absorbing
image and use NormalSurvival((U-x+beta*s)/sqrt(2Ds)). Sum the finite active
layers; age integrals and atoms are not truncated. For the two-cell product,
the passive omitted mass is at most the sum of the two marginal tail bounds.
If F_min is the minimum total terminal cost plus dual penalty on the complete
root count grid, R<=exp(-F_min/lambda)/H_root. Multiplying gives a controlled
omitted-mass bound. The combined original-objective tail is bounded by this
mass bound times max(abs(V_delta(root)),abs(V_delta(root)-delta)).

These are analytic inequalities. Their reported numerical values are ordinary
floating/high-precision evaluations, not outward-rounded interval bounds.
Gauss quadrature convergence and finite node comparisons do not establish
uniform floating error over all states. This qualification samples no random
paths and proves neither a strong SDE solution nor pathwise uniqueness.

## Version 2 finite numerical protocol

The failed V1 record is retained unchanged. Its third panel exceeded the fixed integrated-risk tolerance at Gauss order 20, despite every candidate call succeeding and agreeing pointwise with the independent continuation. V2 retains every model parameter and tolerance, and changes only that panel to orders 20/48/64 with candidate evaluation at 48. Physical densities and finite continuation products use `numpy.longdouble`; a strictly positive first-passage CDF that underflows in binary64 is evaluated with 75-digit mpmath and retained in longdouble. Positive quantities outside that range reject execution. These changes extend numerical resolution; they are not a proof of an error bound for Gauss quadrature or a change to candidate admission.
