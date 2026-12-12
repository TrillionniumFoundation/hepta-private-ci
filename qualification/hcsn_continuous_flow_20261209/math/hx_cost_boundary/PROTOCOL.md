# HX external-cost boundary: pre-execution protocol v1

Status: registered before the first numerical execution. This is a new, isolated
scalar reference in `hx_cost_boundary/`. No frozen HX, renewal, CE, physical
tangent or task-quality source/result is changed. No remote job is required.

## Model and purpose

The entire original financial parameter vector, original financial boundary b0,
cash f_b0, log drift, volatility, physical reset b0*exp(a), and delay tau are
frozen. Conditions are r,delta,sigma,m,a,tau>0,
R<min(p,c/q) with a positive finite numerical margin, and negative boundary
cash. This version covers the local external-cost corollary, not the separate
global phase theorem.

A neural intervention threshold c is measured in x=log(V/b0). It never replaces
b0 inside financial debt pricing. At x<=0 the fixed cash extension is
delta*b0*exp(x)+R-[(1-tax)C+p]. The particular equity extension solves its ODE
across x=0; it is not the old stopped equity set to zero.

The two API contracts are separate:

1. **Stationary cost:** all future episodes share K. Solve the monotone local
   K(c) branch; return c, b0*exp(c), optimal U, discounted event count N,
   dc/dK=-gamma/(rho*Q), dU/dK=-N, and the piecewise N cost derivative.
2. **Current episode only:** current cost K and independent fixed continuation
   Q_next give B(c)=exp(-r*tau)*Q_next-K. The threshold derivative is
   -gamma/Q, without rho. Return value, its K/Q_next derivatives and first-event
   discount. A single Q_next does not define future event activity; this
   interface rejects an activity request.

Here Q(c)=E_ext''(c)+gamma E_ext'(c); it is distinct from Q_next.
There is no free abandonment action. In particular, negative stop values on
the K>K0 side are preserved.

## Implemented numerical scope and refusal rules

The candidate may reuse the frozen HX full finite-maturity PriceProgram and
its high-precision original boundary. It must use an explicit negative-side
ODE extension. Its second derivative may use the original ODE identity,
documented as a model derivative primitive with finite-domain numerical
qualification, not literal AD of every internal pricing branch.

The bracket is fixed at [-span,+span] before evaluating K. The caller's span
must be positive, at most .025, and strictly below a; both stationary endpoint
costs must be positive and ordered. Supplied K must lie strictly between the
corresponding endpoint costs. There is no automatic bracket expansion,
capping, clipping, extrapolation, parameter fitting, or arbitrary global
inverse claim. The state interface is restricted to finite x in [-.1,1].
The finite-flow interface is stationary only, requires x>c, and refuses
more than 256 generation terms.

At |x-c|<=1e-10 the event-count cost derivative is reported as a boundary-trace
refusal, with active/stop one-sided formulas. This is an explicit conservative
numerical collar, not a claim that the mathematical kink has finite width.
Value and value cost derivatives remain available; the risk derivative is
not claimed C1 across the threshold.

## Fixed roster

`cases.json` contains three financial configurations:

| name | maturity | liquidity | a | tau | span |
|---|---:|---:|---:|---:|---:|
| short | .2 | .01 | .12 | .05 | .015 |
| baseline | 1 | .01 | .2 | .1 | .02 |
| long | 10 | 0 | .35 | .2 | .025 |

All use r=.08, delta=.02, sigma=.23, C=6.39, P=61.68, alpha=.6,
tax=.27. Seven prescribed threshold fractions are
[-.8,-.2,-1e-5,0,1e-5,.2,.8] times span. For each, the independent
high-precision oracle generates the cost, which is then rounded once to a
binary64 API input. The oracle re-solves for that exact binary64 cost; neither
the target threshold nor a candidate-generated cost is treated as exact truth.
For current-only cases Q_next is the once-rounded high-precision E(a),
retained as an independent exact-binary API input.

Both semantics: 3 configurations x 7 target thresholds = 21 cases each,
42 total. Scalar state inputs are fixed [-.05,0,.05,.25,.8], giving
210 scalar state rows. The derivative is with respect to K at fixed x;
these x values do not move with c.

Stationary activity: for each of 21 cases, fixed x=.08 and .3, and times
[0,tau/2,tau,1.5*tau,.75,2,5,8], giving 336 flow/count sample rows.
The last time has later possible generations. Exact first-passage laws retain
their defective mass when drift points away from threshold; no renormalization.

All 42 inverse cases and all state/activity rows are kept, including failures.
No case is dropped or moved between groups after observing results.

## Independent reference and derivative checks

Oracle precision is 80 decimal digits. All original floating inputs use
mp.mpf(float), not decimal-string reinterpretation. The independent
exact-binary original full HX closed-resolvent oracle is reused from its
frozen appendix. Negative-side E_ext is evaluated by the direct three-exponential
closed solution at high precision, independently of the candidate's stabilized
expm1 representation.

Oracle cost inversion uses high-precision secant iteration on the prescribed
local branch, tolerance 1e-60, max 60 steps; an explicit failed solve is a failed
case, not an automatic roster replacement. Derivatives are high-precision
central differences through independently re-solved costs with
h=1e-18*max(1,abs(K)); current-only Q_next derivatives use the corresponding
Q_next step. This is an independent oracle method only. Candidate cost
derivatives must use the analytic implicit/renewal formulas, not finite
differences.

Candidate value matching and smooth fit are checked using independent
high-precision E_ext and its original derivative at the candidate threshold
and coefficient, not only algebraic self-cancellation in the candidate.

Stationary firing-flow and cumulative-count references are high-precision
finite generation sums:
j_c(t)=sum_n h(x+n*a-(n+1)c,t-n*tau), with the corresponding CDF sum.
Their K derivatives are independently differenced through the high-precision
cost inverse. The implementation may reuse the frozen analytic derivatives
with respect to initial and reset gap, but must include both:
d/dK=-c_K*(d/d initial+d/d reset).

## Fixed gates

For a scalar reference v, normalized error means abs(actual-v)/(1+abs(v)).
Relative error is also recorded for every nonzero reference, including tiny
values; the following predeclared floors determine additional relative gates.

| quantity | normalized / absolute gate | extra relative gate |
|---|---:|---:|
| original b0 | 2e-12 normalized | 2e-12 if abs(ref)>=1e-12 |
| inverse c | 3e-11 absolute | report only |
| physical neural boundary | 2e-9 normalized | 2e-8 if abs(ref)>=1e-12 |
| inverse cost residual | 2e-11 normalized | report only |
| value / stop value | 2e-9 normalized | 2e-7 if abs(ref)>=1e-7 |
| value matching / smooth fit | 2e-9 normalized | report only |
| dc/dK, db_neural/dK, dU/dK, current-only Q_next derivatives | 2e-9 normalized | 2e-8 if abs(ref)>=1e-12 |
| N / first-event discount | 2e-10 normalized | 2e-9 if abs(ref)>=1e-12 |
| cost derivative of N / first-event discount outside collar | 2e-9 normalized | 2e-8 if abs(ref)>=1e-12 |
| stationary flow/count | 3e-9 normalized | 3e-7 if abs(ref)>=1e-9 |
| stationary flow/count cost derivative | 3e-8 normalized | 3e-6 if abs(ref)>=1e-9 |

Risk-derivative collar rows remain in the output with a trace status and both
one-sided values; they are not silently converted into passing two-sided
derivative checks. The formula for N_K differs on the active and immediate-fire
sides.

The separately labeled one-sided trace checks use oracle states c_ref plus or
minus 1e-12 and the same high-precision cost difference. They compare the two
limiting formulas with the gradient gate; no two-sided derivative is asserted
for these collar rows.

The qualifier independently computes the declared collar from the returned
threshold and fixed x, and checks the status and absent two-sided derivative.
The candidate cannot unilaterally turn all rows into ungated trace rows.

## Negative controls and rejection checks

1. Replacing the current-only dc/dK by the stationary rho formula must produce
   normalized discrepancy >1e-3 in at least one case of each configuration.
2. Omitting the reset-gap derivative from stationary flow/count at time 8 must
   produce normalized discrepancy >1e-4 in at least one state/cost sample per
   configuration. Both density and count discrepancies are retained; either
   quantity may witness the omission.
3. Invalid original recovery domain, nonpositive K, either endpoint/outside
   cost, span>=a, span>.025, nonfinite state, out-of-range state, and a current-only
   activity request must be explicitly rejected. NaN cannot pass an ordering test.

## Source identity, run and outputs

Before execution, `SOURCE_MANIFEST.json` will bind protocol, roster, candidate,
oracle, qualifier, theorem inputs and frozen source dependencies by SHA256.
The qualifier verifies that manifest before importing numerical candidate/oracle
modules. The first run writes create-only `result_v1.json` and a summary; a
failure remains in place. A subsequent fix requires separate v2 source/manifest/
result identities, not overwriting this result or weakening these gates.

An outer fatal-failure artifact preserves the current stage, traceback and all
accumulated case/check records if setup or rejection preparation fails. Failed
NaN/Inf observations are represented as explicit strings in valid JSON, while
their checks remain failed; output serialization cannot erase such failures.

Record actual wall time, input/source identity, all checks and negative controls.
A small local correctness run is expected; it is not a training-time benchmark
and not evidence of end-to-end integration, CE quality, modal performance,
arbitrary parameter stability, or global-cost numerical coverage.

