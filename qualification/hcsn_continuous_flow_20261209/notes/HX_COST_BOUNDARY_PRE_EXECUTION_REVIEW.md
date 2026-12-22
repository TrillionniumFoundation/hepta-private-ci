# Independent pre-execution review: local HX cost-boundary operator

Reviewer: `/root/editing_literature`. Date: 2026-12-10 UTC.

**Decision: approved to freeze and perform the registered first qualification.**
This decision is a source/protocol review, not a numerical pass. The reviewer
did not import the candidate or oracle, execute the qualification, fit a model,
or run a numerical forward. Execution remains subject to the coordinating
agent's compute schedule.

## Reviewed identities

| File | SHA256 at review completion |
|---|---|
| `hx_cost_boundary/PROTOCOL.md` | `29aca629828a1f801ccb719ae6fabaa3e2ac1558309de92f8e72ebfe2d2ac156` |
| `hx_cost_boundary/cases.json` | `be16bf9bf4090bd55baf284722161382afbef9e65fafacf195d2459355d002a6` |
| `hx_cost_boundary/cost_boundary.py` | `3a0325100db9bca969b7976ebfc3c019fe4dbd0c6f1d4b11a82960854cb2d382` |
| `hx_cost_boundary/oracle.py` | `db184aabb602c6776e4c76ea94c281d14711fc50e237bb2186ca0334ececcc52` |
| `hx_cost_boundary/qualify.py` | `54f4796512280f578817d1fd98431588596852ab1818a3d2181826f9b4bb8f49` |

The author will separately pin all frozen dependencies, theorem inputs and
these sources in `SOURCE_MANIFEST.json`; the entry point verifies its supplied
manifest hash and every source hash before numerical imports. A change after
the first run requires a separate version and preserved first result.

## Mathematical and API review

The financial boundary `b0`, source, generator, physical reset `b0*exp(a)` and
delay are held fixed. The original high-precision `b0` is rounded for this
binary64 local reference and installed consistently in the full price primitive
and recovery. Only input/cost derivatives are exposed; financial-parameter
gradients are explicitly unimplemented in this API.

The negative-side particular solution uses the correct homogeneous coefficients
for `Eext(0)=Eext'(0)=0`. Its candidate evaluation removes constant and linear
terms analytically through `expm1(z)-z`, while the oracle evaluates the independent
high-precision exponential expression. This is the continuing ODE extension,
not stopped equity clipped to zero. Its second derivative is obtained from the
original ODE; the protocol accurately distinguishes this model derivative
primitive from literal AD through every numerical branch of the price evaluator.

The curve uses `B=Eext+Eext'/gamma`, `Q=Eext''+gamma Eext'` and
`rho=1-exp(-r*tau-gamma*(a-c))`. The stationary derivative is
`c_K=-gamma/(rho*Q)`. Current-only cost at fixed independent `Q_next` gives
`c_K=-gamma/Q` and `c_Qnext=s*gamma/Q`. The physical boundary derivatives
multiply these by `b0*exp(c)`. All signs and factors agree with the independently
reviewed local corollary.

For stationary risk, the two state regions are implemented distinctly:

\[
N_K=\begin{cases}
(\gamma N/\rho)c_K,&x>c,\\
\gamma(1-\rho)c_K/\rho^2,&x<c.
\end{cases}
\]

The active formula is equivalently `-gamma^2*N/(rho^2*Q)`. The stopping-side
formula retains future events after the immediate intervention. For current-only
risk, the first-event discount has derivative `gamma*hit*c_K` above the
threshold and zero below it. Current-only value derivatives are `-hit` with
respect to cost and `s*hit` with respect to fixed future continuation.

The value formula is constant `B` in the intervention region and the smooth-fit
continuing solution above it. Negative values are preserved. A conservative
collar around the risk kink returns both one-sided traces and explicitly refuses
a two-sided risk derivative. That collar is a numerical interface policy, not a
new mathematical region of non-differentiability.

The stationary activity maps to the same half-line process with initial gap
`x-c` and reset gap `a-c`. Both gaps change with cost, so the implemented chain
`-c_K*(partial_initial+partial_reset)` is correct. It includes the `(n+1)`
factor for every feasible generation. Current-only `Q_next` does not define
the future event process and the API correctly refuses its activity request.

## Qualification design and gates

The registered roster remains three configurations times seven target thresholds
times two semantics: 42 inverse cases, 210 state rows and 336 stationary
activity/count rows. All original floats enter the oracle as exact binary64
values promoted to 80 digits. Oracle-derived costs are rounded once to the
actual API float and independently re-solved; the nominal target threshold is
not substituted for the solution of that rounded-input problem. `Q_next` is
also independently rounded once and then held fixed for the current-only cost
derivative.

The oracle uses the previously frozen original full-HX closed resolvent and
independent high-precision cost solves. Derivative references use central
differences through those solves; the candidate uses analytic implicit and
renewal derivatives. The independent value-matching and smooth-fit checks use
the oracle at the actual candidate threshold/coefficient, avoiding a merely
self-canceling implementation check.

The error table matches the implemented absolute/normalized and additional
relative gates. Fixed per-case source identities and row counts prevent omitted
cases from producing an overall pass. The two negative controls are evaluated
per configuration: incorrectly adding stationary `rho` to current-only cost,
and omitting the reset-gap activity derivative. Twenty explicit domain-refusal
checks distinguish expected `LocalDomainError` from an unexpected exception.

The candidate's finite local cost bracket is explicitly open, has positive
ordered stationary endpoint costs, and is not expanded after observing inputs.
The state range, positive active gap and 256-generation limit are explicit.
The finite roster does not qualify all possible `Q_next`, arbitrary financial
parameters, global `0<K<Kmax` inversion, or the no-intervention phase.

## Three review findings fixed before any numerical execution

1. **Fatal setup preservation.** Configuration construction and rejection-test
   preparation originally occurred outside the per-case exception handler.
   Such an exception could prevent any result artifact. The author added a
   stage-tracked `RUN_JOURNAL` holding references to all accumulated rows/checks
   and an outer fatal-failure artifact with traceback. A fatal failure remains
   a failed result and records its partial scope.
2. **Nonfinite output preservation.** The numeric check correctly failed
   NaN/Inf, but strict JSON serialization could then erase the result by raising.
   The author added recursive conversion of failed nonfinite floats to explicit
   strings while leaving the failed check flags unchanged. This preserves
   valid JSON without presenting nonfinite values as successful numbers.
3. **Independent risk-collar enforcement.** The original qualifier branched on
   the candidate's own trace status. The author changed it to independently
   calculate the declared collar from fixed `x` and the returned threshold,
   verify the reported status and absence of a two-sided derivative, and choose
   the derivative gate from that independent classification. The candidate can
   no longer label every state as a trace to avoid the outside-collar checks.

The reviewer re-read each change. None changes the mathematical candidate,
roster or numerical error thresholds. This record must not be described as a
repair after a failed numerical run: no such run had occurred at review time.

## Reporting requirements after execution

Report all actual rows, checks, exceptions, trace rows, negative controls and
domain refusals. Preserve a failure under its original source/result identity.
Even a complete pass will qualify this declared local frozen-financial-parameter
operator only; it will not qualify the global phase theorem numerically,
financial-parameter gradients, recurrent streaming dynamics, full task training,
or an end-to-end replacement of BP.
