# HX v4: explicit-margin state and audited physical-input precision

Written before implementing or executing the v4 evaluator. Date: 2026-12-09,
America/New_York. This is create-only work: v1/v2/v3 files, their qualification
records, the original 84 v3 cases, and every v3 gate remain unchanged.

## Prior implementation search

Read/search scope: all currently retrieved history Python/Markdown text;
the upstream 951e finite-HX reference and boundary-mechanism native contract;
the semigroup 20261110 numerical-context notes; and the current working
checkout's qualification/research trees. The runtime auditor also checked
its 185 retrieved texts and the main/latest qualification filename inventory.
Those sources contain high-precision validation and stable log-risk work,
but no located production entry with high-precision finite-HX boundary,
all nine analytic boundary derivatives, and a stable fixed-V price chain.
This is not a claim that unexamined branches contain no similar work.

## Numerical definition

1. Explicit log-margin x is an independent neural state/input. Reuse the
   frozen v3 float64 smooth price/gradient evaluator for that semantic.
   Do not silently replace a user's fixed physical V by a fixed x derivative.
2. For fixed physical V, compute b and all nine b_theta by forward-mode
   differentiation of the full finite-maturity boundary quotient at 64 and
   96 decimal digits, taking every input parameter from its exact binary64
   value. Analytic J partials are permitted; no finite difference or
   mpmath.diff is an implementation step.
3. In the 96-digit context, compute x=log(V/b) and x_theta=-b_theta/b.
   Only then convert x and its tangent to float64. Replace both b and b_theta
   in the frozen v3 price program. The cash/recovery coefficients must use
   this replacement as well. The original GL/cutoff/quintic price program
   remains the numerical evaluator.
4. Fixed-V always takes this route: no margin threshold introduces a new
   splice between two numerical entry paths. Cache only by the full immutable
   parameter tuple; changing any parameter invalidates reuse.
5. Reject nonpositive/nonfinite boundary, failure of 64/96-digit consistency
   at normalized 1e-45, or nonzero physical margin below 1e-30. The consistency
   check is an empirical numerical audit, not an interval proof. No value is
   clipped; genuine negative continuation values remain visible.
6. This is a scalar reference. It is not a GPU kernel, a claimed training
   speedup, gradient-free learning, or a guarantee for arbitrary parameters.

## Fixed qualification roster

Retain every original v3 row and input bit-for-bit: 84 cases, comprising the
66 original main cases and 18 original fixed-V stress cases.

Use the same six parameter pairs and all unchanged baseline parameters.
Add explicit-x stress points 1e-12, 1e-14, 1e-18, 1e-24: 24 cases.
Add five physical inputs per pair: the nearest binary64 value to the 96-digit
boundary, and its one/two immediate binary64 neighbors in each direction:
30 cases. Report the true margin and stopping side; do not delete cases at or
below the boundary. Total planned cases: 138.

## Independent oracle and gates

Use the independently written original closed-resolvent ExactBinaryCell at
80 decimal digits, recomputing its boundary for each mpmath.diff perturbation.
Every financial parameter and supplied x/V enters as mp.mpf(float). Store
price, input derivative, log-margin derivative, and all nine parameter
derivatives. The implementation and oracle use distinct code paths.

The original 66 main gates stay price normalized error <=2e-9 and derivative
normalized error <=2e-7. The 18 original stress cases and all positive-margin
additional cases get new v4 relative gates <=1e-8 for price, x/input and
nonzero parameter derivatives. Exact zero reference derivatives use
absolute <=1e-28. Stopping-extension cases must return exact zero and agree
with the oracle side. Retain original v3 values and errors as a comparison,
including its original nominal-decimal pressure failure.

Independently compare the high-precision boundary and its nine analytic
derivatives with the 80-digit original boundary plus mpmath.diff, requiring
normalized error <=1e-45. Do not use that oracle to construct gradients.

## Cost and audit

Record source SHA256, frozen dependency identities, Python/platform and
NumPy/SciPy/mpmath versions. Record correctness-run wall time separately from
timing. Measure three alternating full-84-row warm-cache v3/v4 passes and
three cold-boundary calls per parameter pair, clearing the v4 cache before
each cold call. Include min/median/raw wall samples; a small scalar timing
is not a network or training throughput benchmark.

All computation stays in this Linux workspace and is limited to this small
reference roster; no cloud allocation or long-running job is requested.
