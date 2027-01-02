# An exact finite-generation formula for a restricted HCSN renewal operator

This is a derivation of a classical Brownian first-passage consequence and a
computational specialization, not a claim to have invented a new stochastic
identity. The semigroup branch already has the time-domain finite sum and a Torch
implementation with fixed refractory time. This independent implementation adds
explicit rate/count derivatives, including refractory delay, and checks the
complete renewal sensitivity rather than claiming novelty for the sum itself.

Let H_z be the first hitting time of zero by z + mu t + sigma W_t, z > 0.
For s > 0, its possibly defective Laplace transform is

    E[exp(-s H_z); H_z < infinity] = exp[-kappa(s) z],
    kappa(s) = (mu + sqrt(mu^2 + 2 sigma^2 s)) / sigma^2.

The strong Markov property, spatial homogeneity and the identical generator in
successive episodes give H_x + H_a^(1) + ... + H_a^(n) equal in distribution to
H_(x+n*a), including its probability of being infinite. The (n+1)-th event time
is n*tau plus this sum. Thus for t >= 0,

    j(t) = sum_(n>=0, n*tau<t) h(x0+n*a, t-n*tau),
    M(t) = sum_(n>=0, n*tau<t) F(x0+n*a, t-n*tau),

where h is the inverse-Gaussian hitting density and F its CDF. Positive tau makes
the sum finite on every finite horizon. M is expected cumulative event count,
not a probability. For mu > 0, each H is defective, correctly representing
escape to infinity. A finite-time path has at most floor(t/tau)+1 events.

With u>0 and z>0,

    h(z,u) = z/(sigma sqrt(2*pi*u^3))
             * exp[-(z+mu*u)^2/(2 sigma^2 u)],
    F(z,u) = Phi(-(z+mu*u)/(sigma sqrt(u)))
             + exp(-2*mu*z/sigma^2)
               * Phi((mu*u-z)/(sigma sqrt(u))).

Both are extended by zero for u<=0. For a strictly positive gap, these extensions
and all their finite-order parameter/time derivatives are flat at u=0. Hence
crossing t=n*tau adds a zero term with zero derivative: differentiating the
finite sum locally introduces no delta contribution or floor derivative.

For each term z=x0+n*a, u=t-n*tau, the density derivatives are

    h_z = h*(1/z - (z+mu*u)/(sigma^2*u)),
    h_mu = -h*(z+mu*u)/sigma^2,
    h_sigma = h*(-1/sigma + (z+mu*u)^2/(sigma^3*u)),
    h_u = h*(-3/(2*u) + z^2/(2*sigma^2*u^2)
                    - mu^2/(2*sigma^2)).

The parameter derivatives sum h_z, n*h_z, -n*h_u, h_mu or h_sigma as appropriate.
For cumulative count, let A=exp(-2*mu*z/sigma^2)*Phi(v),
v=(mu*u-z)/(sigma sqrt(u)), and phi be the normal density at
q=-(z+mu*u)/(sigma sqrt(u)). The stable derivatives are

    F_z = -2*phi/(sigma*sqrt(u)) - 2*mu*A/sigma^2,
    F_mu = -2*z*A/sigma^2,
    F_sigma = 2*z*phi/(sigma^2*sqrt(u)) + 4*mu*z*A/sigma^3,
    F_u = h.

Evaluate A through log_ndtr(v)-2*mu*z/sigma^2 to avoid multiplying an overflow
by an underflow. This does not make all relative derivative cancellation
impossible; the qualification reports the actual errors.

In particular, dM/dtau = -sum n*h <= 0: longer refractory time decreases the
expected number of events for this fixed process. The sign of dj/dtau need not
be constant at every instant because event mass moves in time. This distinction
is useful when testing a learned delay. Every generation depends on all prior
renewals; a causal-recursion derivative which omits earlier-birth sensitivity
does not equal these sums.

For M output times and G=floor(T/tau)+1 possible generations, direct evaluation
costs O(M*G) and stores O(M) accumulated output. It replaces a time-grid history
loop for this model. As tau tends to zero, G grows; the formula does not imply
constant-cost continuous-time dynamics for arbitrary parameter families.
Linear scaling in sample count holds at fixed physical horizon and delay. If
the physical horizon grows at fixed sampling step, G also grows and the direct
formula can have quadratic sequence-length cost.

An analytic kernel can be used as a feature inside a learned architecture. Its
direct evaluation is distinct from learning the feature parameters, deciding
the boundary, or fitting an entire multimodal network. If b, mu, sigma or reset
law changes within an episode, the additive law generally fails and the audited
moving-boundary Volterra/adjoint machinery remains necessary.
