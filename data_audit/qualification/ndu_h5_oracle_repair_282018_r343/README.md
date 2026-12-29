# Heterogeneous NDU: original failure and bounded H5 oracle repair

The separate H5 repair completed all 10 fixed checks. Both original SLSQP starting points now finish under the original optimization and comparison tolerances. The original heterogeneous qualification remains a failed run with 240 of 242 checks passing; its two failed H5 independent-oracle calls are retained unchanged.

## Result and change

The candidate AFW solver was already accepted in all six original profiles. H5's independent Brent root solver failed its endpoint-sign requirement near a seam. The repaired reference uses a proved wide signed bracket and a cancellation-resistant log-cosh formula near zero. It preserves the candidate, objective, two starts, fixed tolerances, maximum iterations, and work limits.

For right-hand side \(r\ne0\), define \(c=1+\Delta(\rho-\lambda)>0\) and
\(F=\max(|r|,2|r|/c)\). Monotonicity \(H'\ge c\) proves that the interval from zero to \(\operatorname{sign}(r)F\) brackets the root with real endpoint-residual margin at least \(|r|\). The implementation tests signs directly. It handles \(r=0\) and the linear case explicitly; it does not adaptively expand a failed bracket.

Near zero, \(\log\cosh v=\log(1+2\sinh^2(v/2))\) is evaluated through log1p. The original large-argument branch is retained. The code and complete derivation are under `experiments/multimodal_output_portfolio/heterogeneous_h5_repair_v1/`.

| Original H5 start | Observed full 20-coordinate support gap | Absolute value difference from saved candidate |
|---|---:|---:|
| 0 | 5.339581957058899e-8 | 1.5210055437364645e-14 |
| 1 | 6.283312516750439e-8 | 1.7430501486614958e-14 |

These are floating-point diagnostics under the unchanged original gates. The SLSQP feasibility residuals include roundoff-scale negative entries; they are not asserted to be exact feasible dyadic controls.

## Actual scope

The repair made 39 independent full-value evaluations, 195 implicit Brent solves, and 1,635 residual evaluations. It made zero candidate solves, zero finite-difference coordinates, zero threshold solves, and zero neural calls. Scientific wall time was 0.2806448410046869 seconds; this single bounded run is not a performance comparison.

The H process on ROG was `1a2c1ae973b-49c7-15808`, exited zero, and was read through complete stdout/stderr EOF. The 15 deployed source identities matched before and after. The two SLSQP starts were the original saved inputs.

`ORIGINAL_FAILED_RESULT.json` preserves the original 242-check run; `REPAIR_RESULT.json` is the separate 10-check repair. `RUN_SUMMARY.json` joins the job, source, result, and archived original identities. Complete original artifacts are saved in `Hepta_NDU_H5_Oracle_Repair_Evidence_R342.zip` in the user's Library.

## Remaining applicability

The root bracket proof is in real arithmetic. The observed result does not supply a complete floating-point error enclosure, train an encoder, or establish natural multimodal generation quality. The multitarget and same-forward encoder stages consume the repaired oracle as separately qualified work.
