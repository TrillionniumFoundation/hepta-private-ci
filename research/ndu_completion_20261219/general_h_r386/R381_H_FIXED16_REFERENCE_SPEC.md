# R381 real-H bridge: fixed16 independent qualification specification

SOURCE_ONLY. This file is a proposed finite qualification, not an executed result, launch approval, or an implementation of the reference evaluator. The case recipes are fixed in r381_h_bridge_cases.py. The new bridge source is unchanged by this specification. Old42/60/21/variance20/canonical/model menus are not replayed.

## 1. Planned calls and evidence

Exactly16 candidate entries: E01..E08 then R01..R08, each with a new caller-owned dict. Expected8 returns and8 typed IntervalFailure refusals with exact messages. Every entered call and returned value is counted externally; a rejected input is not a successful numerical value. Preserve the complete journal, including R05's two completed domain points and R06/R07's failed resource plans. Do not use a failed point's missing output as zero.

The two POINT calls use one independent H reference each. E03/E05 use two independent endpoint roots; E04/E08 use one each:6 independent scalar root solves in all. Additionally evaluate independent H at the8 returned endpoints of E03/E04/E05/E08, proving enclosure by endpoint inequalities when certified. These are10 explicit independent point requests plus internal reference-root work. E06/E07 are exact rational checks, with0 transcendental reference calls.

The candidate uses no sqrt/isqrt, old public H, old inverse, model or provider. References are separate work and are counted separately, including failed/ambiguous attempts. No reference may call or import candidate H/interval/primitive modules or use candidate output to generate its expected root.

For the finite recipe, suggested reference root cap is192 middle points plus2 domain endpoints per scalar root, so at most1174 reference H-point requests including the10 explicit points. This is a work cap, not an observed count or a guaranteed wall-time qualification. A physical owner must separately freeze source identities, input encodings, interpreter, limits and failure retention before any execution.

## 2. Explicit expectations

| ID | Target and operation | Fixed expectation |
|---|---|---|
| E01 | SOURCE H(-7/8), p96, domain[-4,4] | Strict point band contains the independent reference when the finite reference can certify that; width<=K/2^96. |
| E02 | SOURCE H(7/8), p96 | Same; E01/E02 bands must be compatible with H(x)-H(-x)=2ax. This relation is additional, not the independent reference. |
| E03 | PROFILE inverse[-7/8,5/16], q64 | RHS width19/16; output width<=19/(16m)+2^-64. Do not require narrow-RHS admission. |
| E04 | SOURCE inverse11/32, q80, domain[-2,2] | Positive root; strict independent endpoint inequalities and root overlap. |
| E05 | a=3/2,b=-1/4 inverse[-5/8,-1/8], q72 | m=5/4,M=7/4; inherited width2/5; both roots negative. Negative b is essential. |
| E06 | a=3/2,b=0 inverse[-9/4,3], q128 | Exactly[-3/2,2], no point engine; both true root extremes retained. |
| E07 | PROFILE inverse0, q128, domain[-1/8,3/8] | Exactly[0,0],0 point H, certified domain. |
| E08 | SOURCE inverse-37/64, q128, full bounded domain | p136,N150,planned Grid bound910264; returned root band lies inside[-1,0]. Reference only needs that small root domain. |
| R01 | a=1,b=1 | Exact strict-slope refusal,0 H. |
| R02 | SOURCE a changed by2^-52 | Exact target-coefficient mismatch,0 H. |
| R03 | Root lower domain-2^20-1 | Exact hard-domain refusal,0 H. |
| R04 | Reversed RHS[1,0] | Exact ordering refusal,0 H. |
| R05 | SOURCE inverse1 in[-1/4,1/4] | Exact domain-not-certified refusal,2 completed H points preserved. Since M<2, H(1/4)<1/2<1 independently. |
| R06 | a=1+2^-17,b=1,q128, full domain | Precision requires161;113 attempted p values48..160;0 H. |
| R07 | a=1+2^-16,b=1,q128, full domain | p160 but plan1059952>1000000;0 H. |
| R08 | POINT precision=True | Exact type/range refusal,0 H. |

All Fraction values are constructed from exact integers. Do not enter decimal.02/.005 via float and call them the original word lifts. Specify an independent sign/exponent/significand decoder for the fixed words, record the decoded coefficients and verify a_SOURCE!=a_PROFILE, b_SOURCE=b_PROFILE. JSON wire values must be reduced canonical pairs or an equally unambiguous exact integer representation.

## 3. Independent positive-series H reference

Use a separate implementation with directed dyadic arithmetic at240 fractional bits. Its code must not import Grid, HEngine or NegativeHEngine. It evaluates only points in[-4,4]; large E08 boundary admission is separately supported by global slopes, while its true root and final endpoints are in[-1,0].

A. For x in[-4,4], compute cosh(x) by positive terms
t_0=1, t_{k+1}=t_k*x^2/[(2k+1)(2k+2)].
Sum k=0..127 with outward rounding. Compute an upper enclosure of t_128. Subsequent term ratios are bounded by
r=16/(257*258)<1,
so the omitted tail is <= upper(t_128)/(1-r).
The lower partial sum and upper partial sum plus this tail enclose cosh(x); intersect with[1,infinity). Keep exact or outward t_128, partial sum, rational ratio and tail bound. This avoids the candidate's alternating negative-exp Horner route.

B. For each positive rational endpoint y>=1, choose the exact integer k so s=y/2^k belongs to[1,2). Then
log y=k log2 +2 sum_{j>=0} z^{2j+1}/(2j+1),
z=(s-1)/(s+1) in[0,1/3).
Use160 positive terms and directed operations. With N=160, an upper tail is
2*upper(z^{2N+1}) / [(2N+1)*(1-z^2)],
using a strictly positive outward denominator lower bound. Independently obtain log2 by this positive-series formula with z=1/3, not the candidate's cache or its certificate. For interval y, evaluate the two endpoints and combine by log monotonicity.

C. Combine a*x+b*logcosh(x) with sign-aware multiplication by the independently decoded exact a,b. No math.log, exp, sqrt, torch or Decimal value alone is a strict reference. Decimal may be an extra sanity observation only.

These are finite strict intervals even if conservative; a claimed reference width must be checked, not assumed from the number of terms. No high-precision approximate point is silently promoted to an enclosure.

## 4. Independent inverse reference

Solve six scalar RHS instances on predeclared domains:
E03 each endpoint on[-4,4], E04 on[0,1], E05 each on[-1,0], E08 on[-1,0].
Use the independent H bands above, exact m/M and bisection with output target2^-160. Preserve every reference middle and H band. In a separated comparison retain the valid half; when the RHS overlaps the H band, use a sign-correct m/M displacement enclosure or an explicitly proved coarser residual/m bracket. Never pick a side from the center of a reference interval.

If the reference cannot certify a sufficiently narrow band within the fixed cap, record INCONCLUSIVE_REFERENCE; do not relax the candidate or mark a comparison PASS. Exact0 can be handled analytically.

Candidate/reference interval overlap is a useful cross-check, not by itself proof that every claimed candidate endpoint is valid. For E03/E04/E05/E08 also evaluate independent H at the candidate's low/high output and demand
upper(H(candidate_low))<=rhs_low and rhs_high<=lower(H(candidate_high)).
If a valid boundary is too close for this finite reference, retain INCONCLUSIVE_REFERENCE rather than calling a valid candidate incorrect or accepting an unproved endpoint. E06/E07 are exact and need no such tolerance decision. The same principle applies to POINT-band containment by the independent reference.

## 5. Arithmetic trace and refusal audits

Independently recompute from saved integers/Fractions:

- every declared m,M,K,precision inequality,ceil domain exponent,work plan;
- every midpoint, residual sign, m/M denominator choice, outward floor/ceil and nested intersection;
- each ROOT_RIGHT/LEFT/OVERLAP condition using its saved H band;
- final width<=RHSwidth/m+2^-q and all evaluated points inside the declared root domain;
- point/step entered vs completed counters and top returned count;
- first_error remains the original exception if final-retention processing also fails.

This finite menu does not exercise every external-bit or async-memory-failure path, does not run a physical generator, and does not establish the old machine inverse FP bridge. Future physical failure-injection work, if needed, is separate from these16 mathematical calls.
