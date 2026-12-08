# Independent review of the positive-transmission-delay construction

## Verdict and scope

I independently checked the displayed proof in `THEORY.md`, concentrating on
the Gaussian jump coefficient, the converse from a derivative equation to the
absorbing value condition, initial compatibility, the spatial derivative bound,
and continuation over fixed positive-length slabs. I found no blocking sign,
factor, or continuation error in the stated zero-drift, finite-network,
strictly-positive-transmission-delay result.

This is a mathematical review of the new delayed variant. It does not validate
the zero-transmission-delay audio model by implication. It is not a proof of a
finite scalar closure, a zero-delay limit, parameter differentiability, global
attraction, or a stable oscillation. The exact reviewed document identity is
recorded in `INDEPENDENT_REVIEW.json`; numerical verification, where provided
by the author, is a separate artifact.

## 1. The orientation and the factor of two are correct

For the convention `p_t = D p_yy`, define

\[
G_D(v,z)=(4\pi Dv)^{-1/2}\exp[-z^2/(4Dv)].
\]

A useful independent flat-boundary calculation is

\[
\int_0^t \partial_z G_D(v,z)\,dv
 =-\frac{\operatorname{sgn}z}{2D}
   \operatorname{erfc}\!\left(\frac{|z|}{\sqrt{4Dt}}\right),\qquad z\ne0.
\]

Thus the derivative of a constant-density single layer has limit
`-J/(2D)` from the right and `+J/(2D)` from the left. For a C1 moving curve,
write `b(t)-b(t-v)=O(v)`. On the singular scale `v=O(z^2)`, this displacement
is smaller than the observation offset. The same jump remains; the remaining
curve-dependent term is the ordinary weakly singular integral in (D7).
Continuity of J supplies the limiting coefficient J(t).

The reflected Gaussian is centered at `2L-b(s)`. Since
`2L-b(s)-b(t) >= 2(L-u)>0`, that term has no local jump. Consequently

\[
D p_y(b+)=D A_y+\frac J2-DI,\qquad
D p_y(b-)=D A_y-\frac J2-DI,
\]

where `I` is the on-curve integral of the reflected-kernel derivative. The
equation `J=2D A_y-2D I` therefore gives simultaneously

\[
D p_y(b+)=J,\qquad p_y(b-)=0.
\]

Using the opposite orientation, or omitting the factor two in the Volterra
forcing, would break this pair of identities. The draft uses the correct
orientation for an active domain to the right of the absorbing boundary.

I also opened the primary publisher PDF of Jimyeong Lee's *First Passage Time
Densities through Hölder curves*. Lemma 2.5, equation (2.4), printed page 840,
has the corresponding opposite one-sided signs in the `D=1/2` convention.
This verifies the cited local identity; the paper's whole one-boundary theorem
is not being imported as a theorem for the reflected reset system.
[Publisher PDF](https://alea.math.cnrs.fr/articles/v15/15-31.pdf).

## 2. The Dirichlet condition is supplied by a genuine converse argument

An equation for the normal derivative would not alone impose `p(t,b(t))=0`.
The draft supplies the missing step instead of assuming it.

Extend the heat-potential formula into the exterior `y<b(t)`. The actual reset
point and all reflected image sources are outside that region. The boundary
single layer is supported on its edge. The exterior therefore solves the heat
equation with zero initial data and, by the jump computation, homogeneous
Neumann data at the moving edge.

For `E=||p||_2^2/2` on this half-line,

\[
E'=-D\|p_y\|_2^2+\frac{b'}2p(b)^2.
\]

Gaussian decay permits the one-dimensional trace inequality

\[
|p(b)|^2=2\int_{-\infty}^{b}p p_y
\le2\|p\|_2\|p_y\|_2.
\]

With `|b'|<=M`, completing the square gives exactly

\[
-D a^2+M\|p\|_2a\le\frac{M^2}{4D}\|p\|_2^2
=\frac{M^2}{2D}E.
\]

The coefficient in the draft is therefore correct. Starting this calculation
at a positive time and then sending that time to zero is legitimate for the
constructed Gaussian field: the initial extension is compactly supported and
Lipschitz, the bounded-density layers are continuous as time tends to zero,
and their far-left tails provide integrable domination. A far-left cutoff
removes any integration-by-parts concern at infinity. The moving-layer spatial
estimate below also bounds the derivative near the edge; it does not require
positivity or the Dirichlet conclusion and hence creates no circular argument.

Gronwall then yields zero exterior field. Continuity of the single-layer
potential across the curve yields the interior value zero. The interior
derivative identity consequently is the desired absorbing flux. Reflection
at L follows directly by differentiating the two images and canceling them.

For the resulting interior problem, the negative-part energy argument gives
positivity. Its moving-edge term vanishes because the absorbing value is zero;
the reflecting edge contributes no flux. Once p is nonnegative and vanishes
at the left edge, its existing right derivative is nonnegative, so J is
nonnegative. Positivity is obtained after solving the linear Volterra problem;
it need not be guessed from the sign-changing Volterra kernel.

## 3. The reflected kernel bound and resolvent estimate have the right constants

Writing `v=t-s`, `z=b(t)-b(s)` and `r=b(t)+b(s)-2L`, differentiation gives

\[
K=\frac zv G_D(v,z)+\frac rv G_D(v,r).
\]

The direct term is bounded using `|z|<=Mv`. For the image term,

\[
\frac{|r|}{v}e^{-r^2/(4Dv)}
=\frac{4D}{|r|}\,w e^{-w}
\le\frac{4D}{e|r|}
\le\frac{2D}{e(L-u)}.
\]

This independently reproduces (D9). It does not require monotonicity of b.
The time singularity is integrable, of order `v^-1/2`.

The reflected zero extension of p0 has Lipschitz constant K0 because its value
is zero at the absorbing edge. Convolution cannot increase that constant.
Each fixed-source Gaussian derivative integrates to at most `1/(2D)` in
absolute value, so the two images contribute at most `F/D`. Therefore
`||g|| <= 2D K0+2F` is valid.

The n-fold convolution of the `c/sqrt(t)` envelope integrates to

\[
\frac{c^n\pi^{n/2}t^{n/2}}{\Gamma(1+n/2)}.
\]

Summing this majorant yields the stated Mittag-Leffler bound on every fixed
finite slab. This is stronger than merely finding a short contraction time.
It is the property needed to keep the method-of-steps slab length fixed.

## 4. Initial compatibility and passage of regularity are sufficient for the stated class

At time zero the derivative of the zero-extended initial profile has a jump
from zero to `p0'(b0+)`. Evaluated on `b(t)=b0+O(t)`, its heat convolution has
half the right trace as `t` tends to zero. The image term is a positive distance
away and the fixed reset source has a strictly positive gap. Thus

\[
g(0)=2D\frac{p_0'(b_0+)}2=D p_0'(b_0+).
\]

Condition (D4) matches this value to the supplied flux history. It also matches
the refractory inflow corner. The reflecting initial derivative condition
matches the fixed upper edge. No second-order moving-corner compatibility is
implicitly required: the declared class asks for the classical heat equation
at positive times away from the reset source, not for a globally C2,1 solution
at the initial boundary corner. A finite initial derivative jump at a is
allowed under the distributional reset convention; it is not a missing global
C1 condition.

For the moving sink, use `|b(t)-b(t-v)|<=Mv` and

\[
(x+z)^2\ge x^2/2-z^2.
\]

Splitting `|x+z|<=|x|+Mv` reduces the derivative estimate to two explicit
integrals. The first satisfies

\[
\int_0^\infty
 \frac{|x|}{2Dv\sqrt{4\pi Dv}}e^{-x^2/(8Dv)}\,dv
=\frac1{\sqrt2 D}\quad(x\ne0),
\]

and the second is bounded by

\[
\frac{M}{2D\sqrt{4\pi D}}
\int_0^T v^{-1/2}\,dv
=\frac{M\sqrt T}{2D\sqrt{\pi D}}.
\]

The exponential factor is at most `exp(M^2 T/(4D))`. The reflected sink has
the same estimate. This gives (D11), including both image factors, exactly.
The same algebra with `|x|` also supplies an exterior bound where needed for
the energy argument. At the current sink edge the potential can have a
derivative jump, so an essential-supremum interpretation is appropriate.

At a positive slab endpoint, the solution is smooth away from a and the
absorbing edge. The continuous one-sided derivative trace at the latter
extends the spatial derivative continuously to that edge. The reflected
derivative remains zero at L. Thus the endpoint has the Lipschitz and
boundary-trace regularity required to start the next slab; this conclusion
uses the derivative estimate, not merely the flux bound.

## 5. The positive-delay continuation does close

For `h=min(delta,d_1,...,d_n)>0`, both delayed fluxes on a new slab are fully
known from earlier times, including the shared left endpoint. The current
boundary-to-boundary B coupling remains a finite globally Lipschitz ODE in q.
Arbitrary finite signs or cycles in B do not obstruct that ODE's existence.
The logistic boundaries are bounded, and known delayed fluxes are bounded, so
the derivative bound (D12) follows directly.

The linear moving-boundary lemma then supplies each density and current flux
on the entire prescribed slab. Endpoint flux compatibility makes the next
history continuous, and the controller derivative joins continuously.
Induction also proves uniqueness: the histories determine the same boundary
ODE, after which the linear density problem is unique.

There are finitely many fixed-length slabs in every finite horizon. Their
bounds can grow rapidly but cannot force an accumulation of ever shorter
continuation intervals. This is the decisive distinction from a local
argument whose lifespan shrinks with an uncontrolled norm. It depends
essentially on a strictly positive transmission delay as well as positive
refractory durations.

The finite-horizon continuous-dependence paragraph is appropriately restricted
to compatible, uniformly admissible data and fixed positive delays. The
weighted kernel has diagonal limit `b'(t)/sqrt(4*pi*D)`; the image contribution
vanishes there. This supports the stated Volterra/ODE continuation argument.
It does not provide a delay-uniform estimate as delta tends to zero, nor a
parameter derivative through a spectral crossing.

I opened the original author manuscript of Cáceres, Roux, Salort and Schneider,
*Global-in-time classical solutions and qualitative properties for the NNLIF
neuron model with synaptic delay*. Theorem 4.9 is on PDF page 13 and gives
global existence for that paper's positive-delay NNLIF problem. Its drift,
unbounded domain and reset mechanism differ from the present model. The
draft correctly cites the prior delayed construction without substituting
that theorem for the mixed-boundary proof above.
[Author manuscript](https://arxiv.org/pdf/1806.01934).

## 6. Mass, guard, and spectral qualifications

The lower moving-endpoint mass term is `-b' p(b)=0`. Thus active mass changes
by reinjection minus outflow, exactly opposite to the age mass. Nonnegativity
then bounds every refractory-length integrated-flux window by one. The loose
bound `Lambda(T)<=1+T/d` follows. It bounds cumulative flow, not instantaneous
J; the draft uses it only after construction and positivity.

Integrating the delayed controller splits its flux input into a supplied
nonnegative-history integral and an already bounded cumulative future flux.
This gives (D14) and finite-time separation of the logistic boundary from its
guards. It supplies no finite-particle mean-field convergence assertion.

The equilibrium equations are unchanged by a constant transmission delay.
The linearization correctly places the factor `exp(-s delta)` on W-coupled
flux and leaves direct B coupling unchanged. In the closed right half-plane
this factor has modulus at most one, so the two specifically stated prior
strict small-gain certificates survive. This does not extend those
certificates to arbitrary recurrent mixtures of B and W or imply nonlinear
global convergence. These restrictions are retained in the draft.

## Evidence boundaries

This review did not fit a model, decode any audio split, change frozen audio
source bytes, or run an additional numerical population experiment. It
independently derived the constants and signs above and checked the two
primary mathematical citations. The theorem is a distinct, precisely scoped
route to a globally defined delayed population. It does not close the
instantaneous-feedback continuum-existence question by renaming the model.
