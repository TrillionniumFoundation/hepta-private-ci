# Independent directed-Decimal audit of twelve frozen CE certificates

Arithmetic method and this narrative fixed on 4 December 2026 before
opening research arrays or receiving the main outcome summary. Executable
source and JSON pins were finalized after the parent reported the main
terminal outcome, and before this audit opened any research arrays. The
150-digit arithmetic, full twelve-head set, 180s budget and all-or-fail
containment checks were unchanged. The main producer's plan is
bda0bd982213e8cfe369f71561a6a8f09c0ed2ab2718f02f29687b3f1f15e4ec;
its fixed witness document is
ea4750422343f4cebbcd3bb4e6842e4b5cff10396d4950c5b9cbfd09703f5587.
The main result SHA is supplied from its terminal receipt; its schema,
main-plan identity, witness identity, head order and
all old model/feature/lambda bindings are independently checked. This
late result pin does not permit changing the audit method or head set.

## Exact scope

Audit all twelve predeclared native v2-primary CE heads: seeds 65003,
65017,65029 x price_fixed_resting,phase_fixed_resting,gru,transformer.
Read only their 1845 fit features/labels, sealed W/b, fixed Q witnesses,
and source identity documents. Do not read validation/test arrays, change
Q, fit/optimize a model, choose a new lambda/head, or extend the target.

Rebind each primary candidate to both the prior v2 selection and the
original v1 CE selection and lambda. Verify all file and array payload
hashes, finite F64 shapes, integer Q dtype/range, exact row sums S=2^52,
and exact column sums S times the label counts.

## Independent arithmetic implementation

Import neither the main verifier nor its outward-arithmetic/helper files.
Decode IEEE754 sign/exponent/mantissa bits directly, reducing trailing
binary zeros, and form exact dyadic integer arrays. Compute XW+b and
X^T(Q-SY) by ordinary Python integer products and sums, not floating BLAS
or the producer's NumPy object-matmul helper. Both quadratic terms remain
exact integer rational expressions before outward Decimal conversion.

Fix **150 significant Decimal digits**. Use explicit ROUND_FLOOR and
ROUND_CEILING contexts for rational division and every ordinary arithmetic
operation. Do not rely on ambient context, unary +/- or float-to-Decimal
conversion. Use copy_negate for exact sign changes. Trap invalid,
division-by-zero, overflow, underflow, and accidental FloatOperation.

Official Python documentation specifies that Decimal exp/ln are correctly
rounded using ROUND_HALF_EVEN, regardless of choosing directed rounding
for other operations. Therefore evaluate the lower and upper input
endpoints with a fixed 150-digit HALF_EVEN context, then enlarge each
returned result with that context's next_minus/next_plus. Monotonicity
propagates the input interval. Recognize exact exp(0)=1 and ln(1)=0.
Clip exp of nonpositive inputs to its known [0,1] range. All subsequent
products, sums, entropy sign changes and divisions are outward.

Sources, checked before execution:

- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.exp
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.ln
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.next_minus
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.next_plus
- https://docs.python.org/3.14/library/decimal.html#decimal.Decimal.copy_negate
- https://raw.githubusercontent.com/python/cpython/v3.14.4/Doc/library/decimal.rst

The pinned v3.14.4 documentation was read through the GitHub connector
after the web raw endpoint failed; its Git blob identity is
d4c089f5a144145c67051be4cd341e062f53ec23. The relevant contracts match the
current official 3.14 documentation. No correctness claim depends on
Decimal power(), which has a weaker documented rounding guarantee.

This audit relies on these documented correctly-rounded primitives; it is
a different trusted arithmetic implementation from the main integer
Taylor-series checker, not a formal proof of libmpdec itself. It does not
use a high-precision point estimate as if it were an interval.

## Comparison and fixed work limit

Compute full independent lower/upper P and D intervals. Convert each
finite Decimal endpoint to its exact integer ratio by its decimal tuple,
then check by exact integer cross products that the **entire** independently
enclosed P and D intervals lie inside the main 128-fractional-bit intervals.
Recheck the main gap equality and its fixed 1/10000000 comparison by integer
arithmetic. Report independent gap endpoints, widths, runtime/version,
source and input hashes. Any failed containment is an audit failure; do not
substitute a tolerance or drop a head. An exhausted budget is preserved.

A small, fixed synthetic control set may exercise binary64 bit decoding,
signed directed arithmetic, exact zero/one special cases, exp/log identities,
invalid Q margins, and interval containment before reading research arrays.
It may not tune the precision, head set, Q, or scientific target.

ROG one CPU/BLAS thread, quota100%, nice19, 2GiB memory, **180 seconds
internal wall and 210 seconds supervisor wall**. No GPU/cloud allocation,
encoder work or new training. Only the independent audit's owned directory
may be written. The eventual result is a certificate cross-check on the
finite training objective, not a fresh blind test, accuracy ceiling,
nonlinear-model optimum, production approval or NDU utility guarantee.
