# HX margin-family map v2: pre-execution protocol

No numerical qualification of v2 has been run when this protocol is written.
The v1 source manifest and result remain unchanged. The v1 result had all
primary map gates pass, while separately materializing P and alpha produced
a 7.9105529901% worst N/b/R discrepancy. V2 changes the mathematical family
to introduce numerator and recovery margins. It is not a lossless repair of
those identical v1 parameter points.

## Scope, mathematics and provenance

The interface remains C, zeta, z_alpha -> P, alpha, b, R with the full 4 by 3
Jacobian and JVP. Shape r, delta, sigma, maturity, tax, liquidity and epsilon
are fixed. C and zeta are positive physical coordinates. No full physical
shape derivative, training task or remote compute is included.

Use exactly chi=hypot(1,n_C)/1024 and beta=1023/1024. Replace zeta by
zeta_eff=zeta+C*chi in both P and N, and multiply the previous alpha expression
by beta. `THEORY.md` derives the complete C path, the cancellation-reduced
alpha_x formula at x=zeta/C, and the materialization error/domain bounds.
No clipping, numerical floor selected from results, or new free parameter is
allowed. The seven historical financial cases retain their original labels.

The reused finite-maturity reference is `../hx_exact_reference.py`, SHA256
`076a03c558e1667c4ac68c3f2675b4d14bb056ac01610316018195963664ae18`.
The original mathematical note is `../hx_domain_preserving_parameterization.md`,
SHA256 `8ec1ac27f24eb4dfc49023ebe49c705abad67eb309ca75d08355cdc0c79c0838`.
For comparison, the preserved v1 manifest SHA256 is
`7d43acf3a161e3b12c0f24c8a1cf316054c196c57516faadec3788e93226dc51` and v1 result
SHA256 is `46bf811495e0b2cc0a5f3581f7d855492159752b104a044fe382787396a26502`.
New source paths and numerical dependencies are pinned before execution.

## Fixed roster and pressure semantics

Use exactly the same five physical shapes crossed with nine C/zeta/logit/
epsilon rows as v1: **45 mandatory main cases**. No main point may be dropped,
reclassified or replaced after results. The output financial parameters are
different because the family changed.

Retain the same four pressure coordinate points. Declare the old high-logit
`alpha_rounds_to_one` point to be **admitted in this new family**, and subject
it to the full main value/Jacobian/JVP/domain/materialization checks as a
separately labeled supplemental pressure point. It is not added to the 45
main cases. The original sigmoid-underflow, recovery-underflow and output-
overflow points remain predeclared numerical-admission rejections. The exact
80-digit final domain is checked for all four. The three rejections are not
successful numeric evaluations, and no pressure class is changed after a run.

## Candidate, oracle and inherited gates

The candidate computes derivatives by explicit algebra. The independent
80-decimal oracle imports neither the candidate nor the previous HX kernel.
It reconstructs the same new family using independent Gaussian moments,
A0=delta/(eta-1), direct smoothing expressions, and the original financial
numerator. The oracle must include chi and beta according to the new
mathematical definition. It must not reuse v1 output values as v2 references.

For coordinate derivatives use 64/96-node complex Cauchy coefficients with
radius C/8, zeta/8 or 1/8. Two directional contours at scalar radius 1/8 use
the same exact-binary vectors (C/3,-zeta/4,0.2) and (-C/5,zeta/6,-0.3) in both
APIs. The positive-sector/no-pole proof from v1 is unchanged by adding positive
chi and multiplying alpha by positive beta. Analytic radii at least four
times larger justify the resolution design; numerical agreement is not an
interval-enclosed error bound.

All inherited gates are unchanged:

- Output relative error <=5e-10.
- Jacobian error scaled by (C,zeta,1) and each output magnitude <=2e-9.
- Relative Jacobian error <=2e-7 where the predeclared scaled reference signal
  is at least 1e-7. All entries are retained, including smaller signals.
- Two directional JVP errors, scaled by output magnitude, <=2e-9.
- 64/96-node consistency and imaginary residues, similarly scaled, <=1e-35.
- Homogeneity J_map*(C,zeta,0)=(P,0,b,R) scaled error <=5e-12.
- Candidate P_z_alpha exactly zero.

Relative/output scaling uses max(abs(reference),1e-300). Every accepted point
must satisfy finite positive outputs, alpha<beta and R<beta*M_h with
M_h<min(P/m,C/(mq)). The independent 80-digit intermediate chain must be
strict on the 45 main points and the admitted supplemental pressure point.
For rejection pressure points the intermediate chain remains diagnostic only,
since exp(-1000) differences are below 80-digit relative resolution.

## New mandatory materialization gates

For each main point and the admitted pressure point, treat returned P64,
alpha64 and C64 as exact binary floats and reconstruct with independent
80-digit moments:

    N_mat=(P64/m)*J+C64*n_C,
    b_mat=N_mat/(A0+alpha64*I_G/m),
    R_mat=alpha64*b_mat/m.

Require relative error <=1e-8 for **each of N_mat, b_mat and R_mat**, compared
with the ideal new-family oracle. Require N_mat>0, b_mat>0, 0<alpha64<1 and
0<R_mat<M_h,mat<min(P64/m,C64/(mq)). Preserve all actual values and signs.

Let e_P and e_alpha be the absolute relative errors of returned P and alpha
against the ideal new-family values, including moment and arithmetic error.
Set d=1025*e_P, e_b=(d+e_alpha)/(1-e_alpha), and
e_R=((1+e_alpha)*d+e_alpha)/(1-e_alpha). Require the four proof conditions
from `THEORY.md` to hold strictly and record their numerical slacks. Record
the actual numerator amplification factor and require it to be below 1025. Check
that each observed N/b/R materialization error is within its analytic bound
(d,e_b,e_R), allowing only 1e-60 absolute slack for this 80-digit arithmetic
consistency check. That slack is distinct from, and far smaller than, the
1e-8 materialization gates. These are finite arithmetic checks, not interval
enclosures of the transcendental reference.

## Mandatory existing-float64-entry gates

On the same 45 main points and admitted pressure point, call the unchanged
`boundary(Parameters(...))` in the pinned `../hx_exact_reference.py`, using
the returned float64 P and alpha and the original fixed shape and C. This
is an actual invocation of the existing float64 reference entry, not a
reconstruction pretending to be that invocation. Compute its R=alpha64*b64/m.
Require relative error <=1e-8 for b and R versus the independent 80-digit
new-family values, finite positive outputs and the strict harmonic recovery
domain. Preserve entry exceptions as failed gates.

These are three distinct layers of evidence: the ideal new coordinate-family
map, the 80-digit financial formula after P/alpha materialization, and the
actual existing float64 reference entry. The last entry recomputes approximate
physical moments and introduces further rounding; the previous error bounds
do not automatically cover those additional errors. This is not a test of
a separate native, GPU, float32, or trained-network implementation.

## Evidence retention and reporting

Every main and pressure point is retained, including exceptions. Candidate
domain inequalities are recomputed from numeric outputs rather than trusting
a self-reported success flag. Source pins, result, logs, cost and first-run
failures are preserved create-only. Failure of a primary, materialization,
proof-condition or oracle-convergence gate is an overall failure. No threshold
or coordinate may be adjusted after results in this version.

Report the changed-family scope, sensitivity and recovery margins, actual
parameter-generation errors, bound slacks, and separately materialized errors.
Compare v1/v2 output displacement descriptively from saved results; it is not
a selection criterion or a new fit. A successful v2 run would resolve only
this declared finite materialization path for the new family. It would not
make v1's 7.91% discrepancy disappear, establish all float64 inputs, implement
a full physical-shape gradient, or demonstrate a trained Hepta network.
