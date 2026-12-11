# Independent pre-execution review: HX margin-family map v2

Reviewer: `/root/editing_literature`, 2026-12-10 UTC.

**Decision: approved to freeze and run the registered first qualification.**
This is a source/protocol/mathematical review, not a numerical pass. The
reviewer imported neither candidate nor oracle and executed no v2 forward.
The preserved v1 evidence and its independently confirmed 7.91% discrepancy
remain unchanged.

## Reviewed source identities

| File under `hx_admissible_map_v2/` | SHA256 |
|---|---|
| `THEORY.md` | `a0edae356cdecd72fa18c7a2fec5d3f9e681d13e92901e5e19b8c5a7fbb30a04` |
| `PROTOCOL.md` | `e92b7f6f851723f96f8a1c3bbb676b1130e3d2de18b51bfd549eaf560ace9ce8` |
| `ROSTER.json` | `920660fb0bb84f89525c04e12ed7341565302bbb49b5d35256b955df8f687aa0` |
| `admissible_map.py` | `3f5309dd95bebe95ae663494d5b26fd13439101dfd767ffc315ac5c20099a7a8` |
| `oracle.py` | `0599b56caaf0db0ead61d441be765b190917fe0cdc249334035c8ba191594930` |
| `qualify.py` | `19562352c4393c8b2d2a7844d61ade395f74dc3e56bc4887d672392dda6c784f` |
| `README.md` | `acac23b0751858d98db3052926db5649c4b3c69c45c22956bd8e280b9f85f599` |

The original finite-maturity numerical reference retains SHA256
`076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18`.
The package manifest must bind the reviewed files and dependencies before
the first run; results remain create-only.

## Mathematics and complete three-direction chain

The new family uses `chi=hypot(1,n_C)/1024`,
`zeta_eff=zeta+C*chi`, and `beta=1023/1024`. It changes the function evaluated
at the original coordinates. It is not a value-preserving repair of v1.
The source consistently adds chi to both u and v and retains the original
`x=zeta/C` in the homogeneous alpha formula. Consequently the C derivative
includes the full `C*chi` path. `P_C` and `N_C` receive their respective chi
terms, and all alpha derivatives carry beta. The complete b/R derivatives
remain the positive-denominator identities reviewed in v1.

The separate analytical review `HX_ADMISSIBLE_MAP_V2_BOUND_REVIEW.md` derives
the numerator amplification, tighter recovery bound and harmonic-domain
preservation. Their implementation in the protocol and qualifier is correct:

\[
\kappa_N<1025,\quad d=1025e_P,\quad
e_b=\frac{d+e_\alpha}{1-e_\alpha},\quad
e_R=\frac{(1+e_\alpha)d+e_\alpha}{1-e_\alpha}.
\]

The errors e_P and e_alpha are measured against the ideal new family and
include all candidate parameter-generation error. They are not restricted to
the final storage rounding operation. The four proof slacks are computed
with the correct signs, and the harmonic lower-bound argument supports the
stronger final `R_mat<M_h,mat`, not just `R_mat<min(p_mat,g)`.

One strict-inequality wording issue was corrected before execution: the
numerator error bound must use `<=1025*e_P`, since both sides can be zero.
The coefficient bound `kappa_N<1025` itself remains strict. No numeric gate
was relaxed by this correction.

## Independent oracle and finite roster

The oracle independently reconstructs chi and beta at 80 digits, retains the
separate Gaussian-moment implementation, and reconstructs N through the original
financial formula. It does not import the candidate or previous HX kernel.
Its Cauchy derivatives therefore reference the new family, not saved v1 values.
The unchanged 64/96-node, imaginary-residue, value, Jacobian, directional JVP,
homogeneity and structural-zero gates apply to the same 45 main coordinates.

The old high-logit pressure point is predeclared as an admitted supplemental
point with every main derivative and integration check. Its changed expectation
was chosen before v2 execution because the new mathematical margins remove
the old saturation failure mechanism. The other three original pressure points
remain expected refusals. The runner keeps the 45 main points, one fully
checked supplement and three refusal diagnostics distinct; the latter do not
become successful numerical evaluations.

The supplemental point may have intermediate float64 equalities when the
sigmoid rounds to one. These are recorded, while the actual final alpha and
recovery inequalities must remain strict. Its independent 80-digit intermediate
chain is still mandatory. For underflow refusal points only, the unresolvable
intermediate strict differences are diagnostic rather than primary gates.

## Three separate integration layers are actually checked

1. **New latent map:** the four outputs and 4 by 3 Jacobian/JVP are compared
   to the independently differentiated new-family oracle.
2. **Materialized financial parameters:** exact-binary returned P, alpha and
   original C are substituted into the independent 80-digit financial formula.
   Every accepted point has mandatory `1e-8` relative gates for N, b and R,
   strict harmonic-domain checks, a finite error-bound check, `kappa_N<1025`,
   all four positive proof slacks, and observed errors within the analytical
   bounds. The `1e-60` arithmetic consistency slack applies only to the last
   bound comparison, not to the `1e-8` integration gates.
3. **Actual existing float64 entry:** the qualifier genuinely calls the unchanged
   pinned `hx_exact_reference.boundary(Parameters(...))` with returned P/alpha,
   original shape and C. Its b and derived R are independently compared with
   the ideal new family at `1e-8`, and finite/strict harmonic-domain checks are
   required. The invocation flag is set immediately before the call; failures
   are retained and fail qualification.

Layer 3 is necessary because it recomputes approximate moments and adds new
floating-point arithmetic. The fixed-moment proof for layer 2 does not cover
those extra errors automatically. The source and protocol accurately keep
these layers separate. The candidate's own success Boolean is not accepted
as independent domain evidence.

## Retention, counting and scope

Candidate exceptions and integration-qualifier exceptions have distinct records.
An exception in the existing entry creates a failed check; it cannot be
silently counted as an admitted integration point. Summary failures preserve
all accumulated case records and mark the result failed. Nonfinite diagnostic
floats have explicit valid-JSON representations. An overall pass requires all
45 main cases, the one fully checked supplemental point and all three expected
refusals, together with their complete individual gates.

No first-run failure may be overwritten or reclassified. Report the v1/v2
output displacement as a change of family, all three error layers, the measured
proof slacks and the complete elapsed cost. A successful result would qualify
only these three-coordinate paths on the finite roster. It would not qualify
physical-shape derivatives, a native/GPU/float32 path, an arbitrarily thin
state margin, a full neuron composition or task training.
