# What a call/risk pair can and cannot summarize

Fix one admissible constant-coefficient reset neuron with boundary b. In the
active region write x=y-b>0, H(x)=exp(-beta*x) and
C(x)=kappa/r * [x-(1-H(x))/beta]. Here C is the nonnegative excess value
U(b+x)-U(b), while the operator's `value` output is U itself and can be negative.
At a fixed boundary, keeping mass, expected C and expected H is equivalent to
keeping the three integrals of 1, x and exp(-beta*x).

These moments do not specify a population's future spike flow. For constant
drift mu, noise sigma and a horizon t shorter than the refractory delay, its
expected spike count is the integral of the first-passage CDF

F(t;x) = Phi((-x-mu*t)/(sigma*sqrt(t)))
       + exp(-2*mu*x/sigma^2) Phi((-x+mu*t)/(sigma*sqrt(t))).

As x grows, F has Gaussian rather than exponential tails. It therefore cannot
be a linear combination of 1, x and exp(-beta*x) on all x>0: vanishing at
infinity first forces the coefficients of 1 and x to zero, and the faster tail
then forces the exponential coefficient to zero, contradicting F>0.

There consequently exist four support points for which the three-moment matrix
A has a null vector n but F*n is nonzero. Explicitly take n_j=(-1)^j det(A with
column j removed). The cofactor identity gives A*n=0 exactly in real arithmetic.
Choose a strictly positive base distribution and an epsilon small enough that
p_plus=p_base+epsilon*n and p_minus=p_base-epsilon*n remain nonnegative. They
have identical mass, call and risk moments, but different next-horizon spike
counts. The companion script evaluates a fixed four-point witness, with a
positive reset cost chosen to make b=0 the actual QVI boundary, and saves both
the moment residual and the nonzero event-count difference.

This is a failure of exact finite-moment closure for the population model.
It does not prohibit approximate learned closure, a restricted invariant family
of distributions, additional moment states, or a single-particle neuron whose
current x is sufficient. It also does not prohibit transmitting continuous
call/risk/boundary channels between cells while each cell retains its full
active density and refractory-age state internally. The latter is the meaning
that is compatible with the repository's current population implementation.

With moving boundaries, retained density also determines how much probability
crosses a boundary when parameters change. A scalar boundary value cannot by
itself determine that mass transfer. Any compressed-state proposal must supply
and qualify its closure approximation, rather than calling it an exact
consequence of the two financial-style value functions.
