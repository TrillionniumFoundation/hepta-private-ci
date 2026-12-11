# Reflected parameter-JVP v2: independent read-only review

This review did not import or execute either candidate. It inspected the full
v2 source, fixed protocol, independent oracle runner, and saved v1/v2 results.
All saved source SHA256 identities and the retained v1-result identity match.
AST comparison confirms that the roster, active/age coordinates, error gates,
and independent derivative-reference function are unchanged.

## Mathematical chain

For `v=k(y-b)`, `w=k(L-y)`, `theta=v+w`, `Q=1+exp(-theta)`, the proposed stable
first partials agree with direct differentiation of the original hyperbolic
value:

    U_b = exp(-v)*(1+exp(-2*w))/(r*Q**2)
    U_L = exp(-w)*(1+exp(-2*v))/(r*Q**2)
    U_y = (1-exp(-v))*(1-exp(-w))/(r*Q)
    U_c = -1/r

The implementation retains the stable D/r derivatives from the centered value
expression and reconstructs the remaining differential with these physical
partials. In the exposed input graph, b/y/L/a have no implicit D/r dependence,
so extracting the D/r components before the reconstruction does not double
count a geometric path. ALE uses `dy=(1-x)db+x*dL+(L-b)dx`; reset uses `dy=da`;
the lower trace uses `dy=db`. All these paths are present.

The compensated physical center `fsum(y,-b/2,-L/2)` retains the supplied binary
input's actual small midpoint displacement. It must not be replaced by an
assertion that a once-rounded midpoint is exactly centered. The small-centered
sinh expression preserves the corresponding D sensitivity. These are analytic
function primitive JVPs, not literal AD of every rounded value instruction.

With `A=U_b(b)`, `s=exp(-rd)`, the matched-cost partials `K_b=-A*rho`,
`K_a=s*U_y(a)`, `K_c=d*exprel(-rd)` and `K_d=-r*s*U(a)` are correct.
The age-C partial `C_b=A*expm1(-r*u+log(h(a)))` retains the small boundary tail.
Remaining-time inputs hold u independent; elapsed-age inputs include `du=dd-dxi`.
The release tests correctly add the reset-a coordinate path, and the elapsed
release trace includes its moving-coordinate correction.

## One pre-execution correction contributed by this review

The initial v2 draft still formed `s_u*U_L(a)-U_L(b)` directly for cost/age-C L
partials. As r approaches zero those are two O(1/r) quantities. Before the first
v2 execution, the candidate author incorporated the equivalent difference

    Delta_L = exp(-w)*expm1(-v)**2/(r*Q**2)
    s_u*U_L(a)-U_L(b) = expm1(-r*u)*U_L(b) + s_u*Delta_L.

Here `Delta_L=U_L(a)-U_L(b)` with v/w evaluated at the reset. This avoids the
artificial large common term without changing the mathematical model or any
roster/gate. The final saved v2 source contains this expression in both places.
Genuine cancellation of two physical contributions can still be ill-conditioned;
the finite qualification is not a uniform all-parameter error certificate.

## Saved-result verification

The retained v1 has 27 failed comparisons out of 8,991, including relative
failures of real small derivatives. They remain failed in the preserved file.
The first v2 run reports and retains:

| Check | Saved result |
|---|---:|
| Active cases / age cases | 108 / 72 |
| Explicit parameter-coordinate/channel derivative comparisons | 5,760 |
| All fixed gated comparisons | 8,991 / 8,991 pass |
| Maximum normalized value error | 6.436e-16 |
| Maximum normalized derivative error | 4.057e-14 |
| Maximum gated derivative relative error | 7.557e-14 |
| Maximum release-trace normalized error | 6.973e-16 |
| Maximum coordinate-chain normalized error | 3.330e-13 |
| Maximum mass-readout JVP normalized error | 6.574e-16 |
| Omitted elapsed-age path negative-control discrepancy | 4.206 |
| Recorded qualification wall time | 6.093 seconds |

The source and result hashes were independently checked. No rerun or alternative
case selection was used in this review.

## Scope

The mass readout differentiates supplied masses and supplied mass tangents; it
does not invent or prove a population-state tangent. This is the zero-drift,
upper-reflected matched-cost reward model, with six physical parameters plus
boundary and coordinate. It is distinct from the complete financial HX half-line
regenerative cell and from a moving double-absorbing corridor. Its verified
readout derivatives cannot be added to those other qualifications as though
they were one already trained coupled model. Only first-order derivatives are
provided; a second-order physical Hessian requires additional implementation.
