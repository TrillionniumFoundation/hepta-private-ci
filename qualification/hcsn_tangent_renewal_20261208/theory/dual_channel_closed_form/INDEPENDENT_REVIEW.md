# Independent mathematical and interface review

Reviewer: the population-operator implementation agent, separate from the
author of `analytic_channels.py`. This was a read-only derivation and source
review; it did not rerun the author's numerical experiments or modify their
implementation. The review found no blocking mathematical error in the
declared fixed-parameter zero-drift subclass. It is not a formal verification
of every floating-point input or a proof for arbitrary time-dependent networks.

Reviewed source identities:

- `analytic_channels.py`: SHA-256
  `bffb49cad6329eb55350460af80d66f85b8f7e8bc8875b033312e96315960f2d`.
- `README.md`: SHA-256
  `4164687ba0d11d3bb82435efe296fa1830e1fd2353c729c585da744bb1996294`.

## 1. Generator and boundary conditions

For `D>0,r>0`, the displayed `U_b` solves
`D U''-r U+(y-c)=0` on `(b,L)` and the two Neumann conditions. Its spatial
derivative is positive in the open interval and zero at both endpoints.
The resulting continuation advantage `C=U-U(b)` is nonnegative, with value
matching and smooth fit at the absorbing/intervention boundary.

The discounted first-passage transform is
`h=cosh(k(L-y))/cosh(k(L-b))`. In a finite interval with reflection at `L` and
positive diffusion, the eventual hit probability is one; the README correctly
distinguishes that probability from the discounted transform `h`.

Renewal with no reward during a deterministic refractory time gives
`N=h/(1-exp(-r*d)*h(a))`. It includes the first event. Its denominator is
strictly positive for the admitted `r,d>0`; the statement that `N` can diverge
in a zero-discount limit is consistent with repeated events.

## 2. Cost compilation and the QVI stopping region

Compiling `K(b)=s*U_b(a)-U_b(b)` supplies the reset value matching condition
without altering the generator. For `c>=L`, the running reward is nonpositive,
`U_b<0`, and `C_b(a)>0`; hence
`K=C_b(a)+(s-1)*U_b(a)>0`. General `c` requires checking the cost sign, as the
default compiler does.

Extend the candidate value constantly below the threshold. In the stopping
region, the intervention residual is zero, and

\[
 (\mathcal L-r)V+g(y)
 =y-c-rU_b(b)
 \le b-c-rU_b(b)
 =-D U_b''(b)<0.
\]

In the continuation region, the PDE residual is zero and intervention is
inferior by `C>0`. These signs match the stated maximization QVI. The smooth
fit makes the extension `C1`, so there is no spurious boundary local-time term;
the derivative at the reflecting cap is zero as required. The positive delay
rules out event accumulation, and positive discount with a bounded candidate
value permits the usual stopping verification. The resulting conclusion is
for the declared single-particle reset-control problem, not the feedback
population or a learned network.

## 3. Matched cost family versus fixed-cost policy value

Let `rho=1-s*h(a)` and `A=cosh(kZ)/(r*(cosh(kZ)+1))`. At fixed physical `y`,
direct differentiation gives `partial_b U=A*h` and
`K'(b)=A*(s*h(a)-1)=-A*rho<0`.

For a separately fixed cost `K`, substitute `V=U_b+d*h_b` into the nonlocal
reset boundary. The boundary equation is

\[
 d\rho=K(b)-K,
\]

which verifies formula (D11), including its sign. At the matching optimum
`K=K(b)`, the fixed-cost policy derivative is

\[
 \left.\partial_b V_b^K\right|_{K=K(b)}
 =A h+\frac{K'(b)}{\rho}h=0.
\]

That derivative differs from the nonzero matched-family derivative `A*h`.
The README explicitly makes this distinction, which is necessary for applying
these shape gradients to learning.

Along the matched family, division by `K'(b)` gives
`dU/dK=-h/rho=-N`, and `dC/dK=(1-h)/rho`. These are valid exact sensitivity
identities at fixed physical evaluation sites in the active interval.

The same computation confirms
`partial_b h=k*tanh(kZ)*h` and
`partial_b N=k*tanh(kZ)*h/rho^2`: the derivative of the renewal denominator
must be included, and is present in the implementation.

## 4. Moving-boundary and readout scope

For `b=b(t)`, the frozen expression has
`partial_t U_b(y)=dot(b)*A*h` at fixed physical `y`. It therefore does not in
general solve the nonstationary backward PDE. Its reset continuation also
requires the future quantity `u(t+d,a)`, which is distinct from a current
frozen `U_b(a)`. Both obstructions are explicitly stated in the README.

For ALE sites `y=b+(L-b)x`, the total shape derivative is
`partial_b F+(1-x)*partial_y F`. The implementation includes this term and
the reference-site derivative `(L-b)*partial_y F`. The mass-readout JVP adds
the cell-mass tangent; it does not multiply cell masses by an extra grid width
or normalize away activity probability. Refractory probability remains a
separate state and is not silently counted as active probability.

The interface only supplies derivatives in `b,y,x` and mass. In particular,
the population solver's diffusion gradient alone would be incomplete if an
experiment also trained diffusion through this readout. The README correctly
requires fixed `D,r,c,a,d` unless their readout derivatives are added.

## 5. Numerical-source inspection and limits

The inspected formulas for `U_y,U_yy`, channel shape derivatives, ALE chain
rules and mass-readout broadcasting agree with the displayed mathematics.
The source separates compiled cost from the internal dimensionless geometric
argument, and distinguishes fixed-physical-site derivatives from ALE ones.
Stable exponential and small-argument branches are present; this review does
not certify uniform roundoff error over the entire admitted floating-point
domain. The author's independent BVP and free-boundary re-solve checks remain
separate numerical evidence rather than part of this read-only review.

No finding in this review removes the broader outstanding requirements:
time-dependent value theory, continuum feedback well-posedness, reliable
discretization accuracy near narrow resonances, real-task quality, or a
demonstrated large-model training advantage.
