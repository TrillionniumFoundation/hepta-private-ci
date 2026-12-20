# Observation error and native parameter identification

2026-12-20. This derivation extends the fixed contract; it does not change the
native v1 estimator, its 38 qualification cases, or the owner evaluation gate.
All norms below are Euclidean norms and their induced operator norms.

Let theta=(lambda,omega), F=-lambda I+omega J, J(x,y)=(-y,x), with the existing
lambda in [1/4,2], omega in [-3,3], delta in [0,2]. In a common state basis write

    z-h-delta*v = X*theta+d,     X=[-delta*z, delta*Jz].

Here d is a residual of the discrete backward-Euler equation. It is zero for an
exact unquantized backward-Euler step, not for arbitrary samples of an ODE.
Orthogonality gives X_stack^T X_stack = D I, D=sum(delta^2 ||z||^2).
For D>0 the condition number is exactly one, but the absolute inverse gain is
1/sqrt(D). D=0 supplies no parameter information in this residual objective.

Suppose recorded values are h~=h+eta, z~=z+zeta, v~=v+xi, with exact delta.
Construct X~ and b~=z~-h~-delta*v~ from those recorded values. Direct expansion
gives the exact identity, without independence or zero-mean assumptions,

    e = b~-X~*theta = (I-delta*F)*zeta - eta - delta*xi + d.

If D~=sum(delta^2 ||z~||^2)>0, the continuous least-squares estimate obeys

    theta_hat-theta = X~_stack^T e_stack / D~,
    ||theta_hat-theta|| <= sqrt(sum ||e||^2) / sqrt(D~).

The proof uses ||X~_stack^T||=sqrt(D~). Both the design and the residual contain
zeta; zero-mean observation noise therefore does not imply unbiased estimation.
Given independently justified bounds ||eta_t||<=a_t, ||zeta_t||<=b_t,
||xi_t||<=c_t, ||d_t||<=q_t, define

    B_t = sqrt((1+2*delta_t)^2+(3*delta_t)^2) <= sqrt(61) < 8,
    E^2 = sum (B_t*b_t+a_t+delta_t*c_t+q_t)^2.

Then ||theta_hat-theta||<=E/sqrt(D~). Unknown measurement errors cannot simply
be set to zero. Timing error requires an additional residual bound.

Projection onto the parameter rectangle does not increase distance to a true
parameter in that rectangle. Nearest Q8 rounding contributes at most sqrt(2)/512.
Thus the actual clipped grid estimate obeys

    ||theta_grid-theta|| <= E/sqrt(D~) + sqrt(2)/512,
    D~ = D_integer / (256^2 * 2^48).

For the fixed teacher that takes the previous quantized state as its exact
starting state, computes rational backward Euler, then rounds only the next
state to Q24, one may use a=c=q=0 and b<=sqrt(2)/2^25. This is the local teacher
rounding model, not a noise model for real sensors or hidden states. Comparison
to an unquantized continuous trajectory must include prior-state and time errors.

For two parameters theta and theta' and the same h,v,delta, put
A_theta=I-delta*F_theta and z_theta=A_theta^-1(h+delta*v). The resolvent identity is

    z_theta' - z_theta = delta*A_theta'^-1*(F_theta'-F_theta)*z_theta.

Since ||F_theta'-F_theta||=||theta'-theta||, the next-state difference is bounded
by delta*||z_theta||*||theta'-theta||/(1+delta*lambda'). Two separately rounded
Q24 outputs add two rounding-error terms. Multistep prediction also propagates
prior-state error; this one-step inequality cannot replace held-out trajectories.

For a required parameter error tau>sqrt(2)/512, D~ >= E^2/(tau-sqrt(2)/512)^2
is sufficient for the bound above. It does not prove improvement over the old
model. Native v1 implements only D=0 HOLD, not this reliability threshold, noisy
state correction, or a fitted shrinkage coefficient. Any such implementation
must fix its measurement assumptions, integer scales and overflow bounds first.
Independent evaluation and complete costs remain necessary for adoption.
