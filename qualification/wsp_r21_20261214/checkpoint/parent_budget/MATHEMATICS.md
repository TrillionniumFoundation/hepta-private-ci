# Parent-centered budget and scope

This diagnostic reuses the already opened R18 B/C/F. It supplies no new holdout or economic validation. All four solver/margin combinations are reported without C selection. No October input is used.

## Complete profile

The pinned actual `norm_report` compares complete F32 merged matrices to complete configured-parent F32 matrices. This WSP diagnostic additionally requires the exact rational-dyadic layer/global checks explicitly frozen in `LOCK.json` under `serialization`. For the editable output row `p`, fixed other-layer squared change `Nfixed`, and total parent squared norm `Dall`, this exact admission family's radius squared is `min(||p||²/40000, Dall/160000 - Nfixed)`. A negative remaining exact global budget or a fixed layer violating its exact layer bound rejects this chosen family.

The trainer computes its own ratios using F64 sums/division/square root and Python floating thresholds `.005` and `.0025`. Its floating-only acceptance set is not proved to equal or be contained in the exact rational family: threshold representation and arithmetic rounding can admit a slightly different boundary. No outward inflation proof for that floating-only set is provided. All impossibility counts and accuracy upper bounds below concern candidates admitted by the additional exact checks (and the stated forward assumptions), not every boundary candidate that the trainer alone might accept. Every observed candidate passed both checks. See `BUDGET_BOUNDARY_SCOPE.md`.

The solver radius is predeclared as `(1-0.0001)*radius`. It is not widened after serialization. The new factor is `F32((p+u-base)/Bsource)`, so the ball center is the configured parent. Every other byte stays source-identical. Exact dyadic norm guards and the independently executed, pinned Torch `norm_report` verify the serialized candidate across all three layers.

## Objective

The original B fit weights its 200 labeled rows uniformly. Date averaging belongs to the original evaluation, not the fit. With original centered hidden design X, original F32 logits z, target margin m in {1,4}, and unrounded real source row ws=base+B*A:

- old_target = m*(onehot(y)-1/7) - center(z).
- c = parent32 - ws.
- u = candidate_row - parent32.
- Minimize 0.5*||X*u - (old_target-X*c)||² inside the inset sphere.

SVD/secular bisection and 4,096-step accelerated projected gradient use the same objective, start, coordinates and radius. Their shared SVD cost is separate. The source is not the constraint center.

For direct continuous solution u, lambda>=0 and e=Xᵀ(Xu-target)+lambda*u, convexity bounds the nominal-ball gap by `||e||*(R+||u||)+lambda/2*(R²-||u||²)`. We report a F64 numerical estimate, not an outward-rounded certificate. It concerns the continuous point, not the after-F32 candidate. The inset optimum is not called the exact optimum of the larger nominal ball.

## Exact class-pair geometry

For all 21 class pairs, fixed source H gives difference d. Over the parent output ball, the real-linear difference lies in `d·p ± ||p||||d||/200`. This ball contains the full slice satisfying this diagnostic's additional exact layer/global admission checks. It is not asserted to cover the trainer's entire floating-only boundary acceptance set. Write finite F32 values as integers times 2^-149. The strict sign certificate is `40000*(d_int·p_int)² > ||d_int||²*||p_int||²`, retaining the center sign. Equality and uncertain cases are only “not excluded.” Floating displayed endpoints are never used as certificate boundaries.

## Conditional FP32 envelope

The finite-precision extension assumes round-to-nearest (ties-to-even), gradual underflow and ordinary finite FP32 operations for the locked CPU eight-lane forward. It does not cover arbitrary IEEE rounding modes, TF32, a GPU runtime, different hidden states, or edits to other layers. The run records FTZ/DAZ probes; they test gradual underflow and do not separately prove the rounding mode. All-candidate intermediate bounds are checked for overflow.

Let u32=2^-24, eta=2^-149, s=14*eta, and M>=||p||+R. The value s bounds 768 componentwise half-ulp subnormal errors since sqrt(768)/2<14. For q=B*A, t=fl(q), w=fl(base+t), reverse the two rounding steps:

- E2=(u32*M+s)/(1-u32) bounds addition error.
- T=||p-base||+R+E2 bounds ||t||.
- Q=(T+s)/(1-u32) bounds the unrounded ||B*A||.
- Emerge=u32*Q+s+E2 bounds ||base+B*A-w||.

Norm upper bounds use exact integer ceil-sqrt; the remaining computations use Fraction. With gamma772=772*u32/(1-772*u32), the per-logit error allowance is

`E(h)=||h||*Emerge + gamma772*(||h||*(||base||+Q)+|bias|) + 4096*eta*(1+|B|)/(1-772*u32)`.

For each pair, subtract both score error bounds from the absolute center, require positivity, and compare the exact rational square with the exact Cauchy radius squared. The implementation bounds all A-dot intermediates by `||h||*Q/|B|`, and also checks the base and outer paths. If arithmetic conditions fail, the FP32 impossibility claim is withheld while real-linear geometry remains available.

The implementation reports a strict impossibility only for the declared fixed-H output slice. A row marked “not excluded” is not an existence or improvement result. Native apply/reverse of preselected analytic m=1 is a private transaction check. Profile admissibility, transaction integrity, raw classification quality and trading benefit are separate claims.
