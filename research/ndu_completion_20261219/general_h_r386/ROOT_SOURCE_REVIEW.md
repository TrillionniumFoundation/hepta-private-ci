# Root mathematical and source review: general real H

The new 390-line bridge, 16 fixed recipes, complete proof, reference specification, all three exact runtime dependencies and the prior negative-domain width proof were read in full. The 10-member checkpoint was independently joined byte for byte. This records source/theory review; candidate and reference execution remain UNRUN.

## Accepted argument

For a>|b|, H'(u)=a+b*tanh(u) lies in [m,M]=[a-|b|,a+|b|]. The signed residual formulas use m and M in the correct order on each sign. Exact-midpoint half-bracket retention in the two separated cases contracts width by at least one half. The overlap case has width at most RHS_width/m + K/(m*2^p) + 2/2^p; the explicit precision plan makes the extra term at most 2^(-q-2). N=q+ceil(log2(max(1,U-L)))+1 therefore suffices for every admitted plan, with maximum 150.

Root independently counted the used Grid operations: the extended exponential needs at most 26*d+120 touches; each log1p at most 15*c+21; the new point assembly at most 35 beyond those primitives and the separately cached log2. The code's 26*d+30*c+256 per-point bound is conservative. The 8192*|b| point-width coefficient follows from at most nine outward squarings, two log1p endpoint bounds and the cached positive log2 series. Negative-b scaling correctly swaps endpoints.

The denominator-growth argument retains exact original domain endpoints and exact midpoints. Its conservative <3072-bit intermediate bound fits the explicit 4096-bit Fraction guard. Fixed precision/work rejection for nearly vanishing m remains a real rejection; global invertibility does not guarantee success under these resource caps.

The exact SOURCE coefficient lift and separately lifted PROFILE parameters are distinct. This code does not call the old public H or inverse with enlarged inputs, and does not replace the old 80-step floating result by a real-arithmetic result.

## Finite qualification still to implement/run

The frozen 16 recipes contain 8 accepted numerical problems and 8 exact refusals. Their maximum candidate H-point entries total 389; the independent reference specification permits at most 1174 H-point requests across six scalar roots and ten explicit points. Both are work bounds, not observed counts.

The reference must use its own word decoder, directed arithmetic and positive cosh/atanh series. Candidate/reference overlap alone does not establish candidate endpoint enclosure. Independent endpoint inequalities must pass, or the reference result stays INCONCLUSIVE. The physical owner, complete source/interpreter freeze and actual stdout/stderr evidence are separate remaining steps.

## Connection to the portfolio theorem

The frozen variance-F/affine-H prototype remains unchanged. A later nonlinear integration must use 1/m for inverse error amplification and 1/M for positive gain propagation, certify every relevant backup domain, preserve the original units and coefficient target, and charge selector/setup work. A negative net increment cannot use the positive-increment 1/M inequality in the same direction.
