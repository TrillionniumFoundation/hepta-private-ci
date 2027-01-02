# Exact rational water-filling: frozen functional specification v1

Status: implementation and static-review deliverable. Tests are supplied but are not executed in this task. No digits data, new labels, Gaussian artifacts, training run, Git branch update, native admission or global-convergence claim belongs to this scope.

## APIs and exact input domain

The producer module is waterfill_exact.py. Its public APIs are solve_row(a, ell), probability_step(B, C, c, delta), and to_record(result). All numerical values use fractions.Fraction. Accepted scalar input forms are exact built-in int (not bool), exact Fraction, or a two-key rational record with decimal-string numerator and denominator. Floats, bool, Decimal, standalone decimal strings, arbitrary numeric subclasses and implicit approximations are refused.

Canonical record encoding is {"numerator":"<signed integer>","denominator":"<positive integer>"}. Decimal spelling has no plus sign or leading zeros; zero is "0", not "-0". Input records may be unreduced but both transmitted integers must satisfy the input bit limit before Fraction construction. Output rational records must be reduced. Sequences are exact list or tuple. A vector has 1 through 256 entries. Each B and C matrix has the same nonempty rectangular shape (R,V), with R*V <= 256 for each aligned matrix.

solve_row requires a_v > 0, ell_v >= 0, and sum(ell) < 1. It solves the unique row problem
minimize -sum_v a_v log(b_v), subject to b_v >= ell_v and sum_v b_v = 1.
There is no numerical logarithm evaluation, root search, floating tolerance, optimizer or iterative convergence criterion in the algorithm.

For finite lambda > 0, the solution has b_v = max(ell_v, a_v/lambda). Sort thresholds a_v/ell_v in ascending exact order, with ell_v=0 represented as positive infinity and index order resolving ties. Start with all coordinates free. Whenever the current lambda=sum_free(a)/(1-sum_floor(ell)) is greater than or equal to the next finite threshold, move that coordinate to the floor set and recompute lambda. Stop at the first strictly greater threshold or infinity. At most V coordinates are examined. Ties at the final lambda are classified as floor coordinates with zero dual multiplier. sum(ell)<1 ensures at least one free coordinate remains.

probability_step requires B_v >= delta > 0, each B row summing exactly to 1, 0 < delta < 1/V, 0 < c < 1, and C_v >= 0. C may contain raw or normalized rational counts. For each row n=sum(C):
- if n=0, preserve the B row exactly and emit no positive-weight row-solver certificate;
- if n>0, set a_v=C_v + c*n/(1-c)*B_v and ell_v=max(delta,c*B_v), then use the exact row solver.
The producer does not silently normalize B or C. Positive scaling of a count row preserves the solution when both computations fit the declared budgets. The resulting row obeys both b_v>=delta and b_v>=c*B_v. This row update does not itself establish convergence of a complete Gaussian-gate training algorithm.

## Result and certificate structures

Profile: python-fraction-bounded-active-set-v1.

A row result has exactly these keys:
schema="hepta.waterfill-row-exact.v1", profile, probabilities, lagrange_multiplier, dual_multipliers, floor_indices, residuals, budget.
probabilities, dual_multipliers and all vector residuals are tuples of Fractions before serialization. floor_indices contains sorted indices where b_v==ell_v, including zero-multiplier ties.
The residuals dictionary has exactly simplex, lower_slacks, stationarity, complementarity:
simplex=sum(b)-1;
lower_slacks_v=b_v-ell_v;
mu_v=lambda-a_v/b_v;
stationarity_v=-a_v/b_v+lambda-mu_v;
complementarity_v=mu_v*(b_v-ell_v).
lambda>0, b_v>0, mu_v>=0 and all lower slacks>=0 are required; simplex, every stationarity and every complementarity residual must be exactly zero.

A step result has exactly these keys:
schema="hepta.probability-waterfill-step-exact.v1", profile, c, delta, probabilities, rows, budget.
probabilities is an R-by-V tuple of tuples. Each rows entry has exactly status, count_mass, certificate. A positive-count row has status="updated" and a row certificate; a zero-count row has status="zero-count-preserved", count_mass=0 and certificate=None. Each updated certificate's probabilities must match its corresponding step row. The step's c and delta must equal its supplied inputs.

budget contains scope="current-public-call", arithmetic_operations, value_bits_peak, and limits. A nested row certificate is a snapshot of the cumulative step-call budget at that point, not an independent timing claim. These are producer diagnostics; independent verification does not certify historical work or a payment entitlement.

## Fixed refusal and growth budgets

All budgets are immutable constants of this v1 profile:
- MAX_ELEMENTS=256 per input vector or aligned matrix;
- MAX_INPUT_BITS=256 for the absolute numerator and positive denominator of each supplied scalar;
- MAX_VALUE_BITS=4096 for every normalized intermediate/output Fraction numerator and denominator;
- MAX_TEMP_BITS=8192 for conservative pre-operation integer-product/sum bit bounds;
- MAX_ARITHMETIC_OPERATIONS=100000 per public solve or step call;
- MAX_RECORD_BYTES=4194304, MAX_RECORD_NODES=32768 and MAX_RECORD_DEPTH=16 for serialization.

The limits dictionary uses keys max_elements, max_input_bits, max_value_bits, max_temporary_bits, max_arithmetic_operations, max_record_bytes, max_record_nodes, max_record_depth, with the above values.

Addition, subtraction, multiplication, division and cross-product comparison are explicitly counted and guarded before arithmetic; normalized results are checked after the bounded operation. These counts describe guarded API operations, not machine instructions or measured CPU time. Parsing caps decimal length before integer conversion and checks exact bit length before Fraction construction. Bounded valid mathematical inputs may still be refused if intermediate denominators exceed the profile; no fallback, rounding, tolerance increase or silent retry is permitted.

WaterfillError carries category, code and bounded details and exposes to_record(). BudgetError is its budget-category subtype. The refusal record is schema="hepta.waterfill-refusal.v1", status="refused", category, code, details, approximate_fallback=False. Retain the refusal rather than reporting a successful update. Budget failures use stable codes for element count, input bits, value bits, temporary bits, operation count and record size/nodes/depth.

## Independent verification

verify_waterfill_exact.py must not import the producer, call its solver, or reconstruct its sorting/active-set procedure. It uses the same standard-library Fraction infrastructure but independently checks the exact domain, simplex, lower bounds, dual feasibility, stationarity and complementarity from inputs and canonical serialized certificates. It recomputes residuals and compares reported residuals, checks floor-index semantics, and reconstructs the probability-step a/ell from all supplied B/C entries. Zero-count preservation and c/delta binding are checked explicitly.

Public verifier functions are verify_row(a, ell, record) and verify_step(B, C, c, delta, record). Success is a dict with verified=True and independently recomputed exact residual information. Invalid certificates are refused with VerificationError; budget refusal is explicit and preserved. Input bits remain capped at 256; certificate/intermediate rationals are capped at 4096, and temporary arithmetic/operation/record bounds are guarded. Diagnostic producer operation counts are only range/shape checked and are not asserted to be actual historical execution.

## Six synthetic test groups, declared before execution

1. Unconstrained/zero-floor/tie: a=(1,3), ell=(0,0) -> b=(1/4,3/4), lambda=4. Also a=(1,1), ell=(1/2,0) -> b=(1/2,1/2), lambda=2, floor index 0 and mu_0=0. Zero floors are infinity thresholds, never finite divisions by zero.
2. Active floors: a=(1,9), ell=(1/5,1/5) -> b=(1/5,4/5), lambda=45/4. Three classes a=(1,2,7), ell=(1/5,1/5,1/5) -> b=(1/5,1/5,3/5), lambda=35/3.
3. Probability step/scaled counts/zero row: B=((1/2,1/2),(1/4,3/4)), C=((1,3),(0,0)), c=1/2, delta=1/10 -> ((3/8,5/8),(1/4,3/4)). Replacing the first C row by (1/4,3/4) preserves b. Zero row has no row-solver certificate. Also cover the exact 256-by-1 element boundary with B=C=1, c=delta=1/2; all output rows remain (1,).
4. Nontrivial c retention: B=(4/5,1/10,1/10), C=(0,0,1), c=9/10, delta=1/10 -> b=(18/25,1/10,9/50). Both the c*B floor and delta floor bind strictly; this exercises preservation after floor redistribution.
5. Invalid input and budget refusal: zero/negative a, negative ell, sum(ell)>=1, empty/ragged/oversized sequences, float/bool, malformed rational records, invalid c/delta/B/C, scalar bit overflow, and bounded-input intermediate-denominator growth. Refusals retain their codes and budget category.
6. Independent certificate/serialization controls: JSON round trip, altered b/lambda/dual/residual, c or delta mismatch, and changed zero-count rows are rejected. All accepted fixtures are independently checked with exact arithmetic.

No test invocation, fixture output, benchmark, model update or claim of a completed execution is included in this task. SOURCE_FREEZE will identify final source/spec/test bytes after static review, with tests_executed=False.

