# Integer outward-rounding contract for the affine finite-history kernel

Status: SOURCE_ONLY, pending root review. The Python integer reference and qualification menu have been written but not imported, AST-qualified, or executed. No HIA, native compiler, model, H/scientific function, or exact original policy kernel has run in this task. This is an arithmetic specification for a future HIA lowering, not a HIA performance or correctness receipt.

## 1. Fixed profile and retained scope

Use one scale S=2^k, 0<=k<=20, for probability, discount, payoff and continuation. An integer endpoint x denotes x/S. Let V=2^40 and C=4V=2^42. Each action has 1..64 complete joint outcomes; the action selector has 1..16 actions; the finite-history horizon is at most32. The original complete-history, resource-reservation, spent-budget, terminal-horizon and baseline-action checks remain required outside this small arithmetic module.

The direct rational-input adapter accepts only exact integer numerator/divisor pairs with |n|<=2^31-1 and 1<=d<=2^31-1. It refuses larger source rationals. The original Fraction-based kernel allows values outside this narrower profile; those inputs are not silently truncated or claimed portable. A separately reviewed bounded wide-rational-to-grid adapter would be needed for them, including large-denominator exact binary64 or canonical proof values.

Payoff/ordinary continuation endpoints must lie in [-V,V] in scaled integer units. Nonnegative gain bounds may reach2V. A full-history caller must prove and check T+H*F<=V, where T bounds all already-rounded terminal endpoint magnitudes and F bounds all already-rounded flow endpoints. Discounts lie in [0,S]. Typed fixed-width words, dimension caps, before-arithmetic checks, fixed loop counts and real process/file limits are the resource argument. Merely using Fraction or a finite input list would not provide one.

## 2. Outward probability boxes retain the simplex

For exact 0<=l_i<=u_i<=1, define

L_i=floor(S*l_i), U_i=ceil(S*u_i),
P={p: l_i<=p_i<=u_i, sum_i p_i=1},
P_S={p: L_i/S<=p_i<=U_i/S, sum_i p_i=1}.

Then P is a subset of P_S. The integer data must satisfy
0<=L_i<=U_i<=S and sum_i L_i<=S<=sum_i U_i.
These two sum inequalities are necessary and sufficient for a nonempty rounded simplex-box intersection: start at L and distribute the remaining S-sum(L) mass within the available capacities U-L.

Do not independently renormalize the rounded endpoints, replace the simplex by a box-only objective, or use ceil for lower/floor for upper probability bounds. Those operations can exclude the true conditional kernel. In particular, a point probability (1/3,2/3) has no exact S=2 grid representation; its outward continuous box remains meaningful. Rounded-box feasibility alone does not prove feasibility of the unrounded source box. Existence of the common true model remains an external premise.

## 3. Continuous LP minima are not missed by integer greedy allocation

Put q=S*p. The rounded feasible set is

Q={q in R^n: L_i<=q_i<=U_i, sum_i q_i=S},

with integer L,U,S. At a vertex at most one coordinate can lie strictly between its bounds. If two did, a sufficiently small positive/negative perturbation along e_i-e_j would keep the point feasible and express it as the midpoint of two distinct feasible points. Every other coordinate is at an integer bound; the remaining coordinate equals S minus their integer sum. Thus every vertex is integral.

Q is a nonempty compact polytope. A linear objective attains its extrema at vertices, so minimizing over all real q in Q has the same optimum as minimizing over its integer points. This statement is about the outward rounded polytope, not equality with the original unrounded polytope's optimum.

For a minimum, start at L and fill capacities in increasing coefficient order. If a later larger coefficient has removable mass above its lower bound while an earlier smaller coefficient has unused capacity, transferring mass lowers the objective. Repeating this exchange gives the greedy solution. Maximum uses decreasing order. Ties affect the witness but not the objective; the reference uses the original exact kernel's (coefficient,index) ordering, reversed for maximum. There is no loop over all S mass units and no enumeration of the production grid.

If c_i is a scaled coefficient, the real expectation is N/S^2 with N=sum_i q_i*c_i. Returning it on the value grid requires floor(N/S) for a lower endpoint and ceil(N/S) for an upper endpoint. Dividing N by S^2 and treating that result as a scaled word would be a units error.

## 4. Signed floor and ceil, including INT64_MIN

The reference does not depend on a host language's signed division convention. For n>=0 and d>0 it uses63 binary long-division rounds. During each round, the partial remainder is no larger than the processed numerator prefix. Before the last doubling that prefix is at most2^62-1, so 2*r+bit stays at most2^63-1.

For n<0, set m=-(n+1), which fits a signed64 nonnegative word even for n=-2^63. Divide m=a*d+b, 0<=b<d. If b=d-1, the truncating quotient/remainder are (-a-1,0); otherwise they are (-a,-b-1). The implementation forms -a-1 rather than negating an overflowing a+1.

Given truncating n=q*d+r with d>0:
floor(n/d)=q-1 if r<0, otherwise q;
ceil(n/d)=q+1 if r>0, otherwise q.

Neither correction can overflow for an admitted n,d: at the signed extreme a nonzero remainder makes the quotient strictly interior. The code never computes abs(INT64_MIN), -INT64_MIN, or n+d-1. Zero/negative divisors are refused, including the problematic MIN/-1 combination.

## 5. Negative continuation requires endpoint products

For discount D=[d_L,d_U]/S and continuation B=[b_L,b_U]/S, form all four signed products:
d_L*b_L, d_L*b_U, d_U*b_L, d_U*b_U.
Return floor(min(products)/S), ceil(max(products)/S) as scaled endpoints. Add flow endpoints with checked integer addition.

Using only d_L*b_L and d_U*b_U is unsafe when continuation may be negative. For real D=[1/4,3/4], B=[-8,-4], the true product interval is[-6,-1]; d_L*b_L=-2 is not a lower bound.

The tight-gain coefficient uses the point lower continuation X=B_child,L+G_child, which can also be negative. It is
R_i,L + floor(min(d_i,L*X,d_i,U*X)/S).
The same probability vector is used for this coefficient's LP and continuation term. Quantization does not authorize changing the original common-model assumption or adding an unmodeled selector fee.

## 6. Relation to safe policy improvement

Compute outward baseline and action intervals recursively, then choose an alternative only when its integer lower endpoint minus the baseline upper endpoint is strictly positive. Zero margin retains the original baseline. The quantized policy may be more conservative than the exact Fraction policy and is not claimed identical to it. Stable action indices must preserve the externally fixed label order when tie identity matters.

For a fixed true model inside the original envelope, it is also inside the rounded envelope. If g_child/S is a nonnegative lower bound on descendant improvement, then

Delta_h >= m_h/S + sum_i p_i*d_i*(g_child/S).

Lower-bound each nonnegative d_i*g_child with floor(d_i,L*g_child/S), then use the rounded probability LP and another downward division. Every inequality remains outward. The stronger joint lower bound is the LP over the coefficients in Section5 minus the baseline upper endpoint. Taking the maximum of the separated and joint certified lower bounds remains valid.

With the complete finite-history and common-cost assumptions retained, induction gives a certified improvement for the quantized selected policy relative to the original baseline. It is not a global optimum theorem, a forecast-kernel identification theorem, or an admission of the real multimodal generator. This small module supplies the arithmetic primitives; it does not replace full-history admission or implement the entire two-pass controller.

## 7. Signed64 overflow bounds

All add/subtract/multiply operations are checked before computing the result. Multiplication uses division thresholds for each sign combination. MIN times1 and MIN times0 are allowed; MIN times-1 is rejected. No post-overflow saturation is treated as a proof.

The stricter application profile gives explicit bounds:
- Exact rational order comparisons: |n1*d2|<(2^31)^2=2^62.
- Rational scaling: |n*S|<2^51; returned value endpoints must also satisfy |x|<=V.
- Probability endpoint sums: at most64*S<=2^26.
- Ordinary discount products: at mostS*V<=2^60.
- Ordinary affine branch endpoints: magnitude at most2V.
- Tight-gain future: B_lower+G_lower lies in[-V,3V], so product magnitude is at most3*S*V<2^62 and coefficient magnitude at most4V=C.
- With q_i>=0 and sum(q)=S, every partial dot-product sum has absolute value at mostS*C<=2^62, including mixed-sign coefficients. This bound avoids a spurious factor of n.
- Action comparisons have magnitude at most4V; T+H*F is checked against V before use as a full-history envelope.

The reference's generic signed64 guards support a wider word domain for division and arithmetic tests, but the policy operations enforce the tighter profile. The qualification oracle may form fixed at-most127-bit products solely to decide whether a signed64 operation must refuse; it never uses unbounded-width input or Fraction.

## 8. Bounded qualification plan, not a result

The written menu checks:
- Small signed dividends and extreme signed64 values against Python integer quotient identities.
- Addition/subtraction/multiplication at a fixed11-word boundary set.
- Outward rational rounding on a fixed small signed grid.
-128 simplex-box cases, dimension1..4, S in{1,2,4,8}, against complete finite-grid and independent vertex enumerations.
- Exact off-grid source probabilities contained in outward boxes.
- Negative/cross-zero discount cases and joint-gain coefficients.
-All corners of one two-outcome affine action, using direct integer numerators rather than the interval implementation.
-Baseline-preserving ties and explicit type/range/feasibility refusals.

The largest qualification grid loop has9^3=729 prefixes per case; vertex enumeration has at most4*2^3=32 candidates. Full rows are retained in the result, with a512KiB file cap. New source/evidence directory allocation is kept below1MiB. The runner specifies CPU30/40 seconds, AS256MiB, FD64, CORE0 and a55-second wall alarm; these are refusal/termination boundaries, not promises of success. It creates one exclusive actual directory and does not retry automatically.

No qualification has run yet. A hard stop or inability to retain the complete result must remain incomplete, not PASS. Original exact Python sources and original actual results are pinned before/after and never imported or modified by the qualification.

## 9. HIA boundary

The retained repository portfolio asm example demonstrates word constants, unsigned words, bit operations, comparisons, selection and wrap casts in an existing small selector. This does not establish the current backend's signed division or overflow behavior for the new kernel.

A HIA implementation must bind an explicit signed-word ABI, lower these guards and63-round division semantics, preserve fixed memory/loop bounds, then be independently qualified against this reference at the exact compiler/runtime identities. Wrap instructions are acceptable only behind proven range guards; trapping or returning a refusal is required otherwise. This deliverable contains no fabricated .hia program, HIA run, compile receipt, throughput claim or deployment approval.
