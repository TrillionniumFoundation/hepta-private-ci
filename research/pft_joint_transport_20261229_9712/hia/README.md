# HIA outward-rounded descent gate

This experiment implements the scalar sufficient decrease bound

\[
L = p - \varepsilon_b r - \tfrac12\varepsilon_H r^2 - \varepsilon_{nl}.
\]

Here `p` is a predicted decrease, `r` is the edit norm, and the other inputs
are **caller-supplied valid upper bounds** on right-hand-side, Hessian and
nonlinear errors. The kernel does not estimate or establish those bounds.
Its acceptance rule is a strictly positive, finite, conservatively rounded
lower bound on the expression for the five represented binary64 inputs.

To transfer this result to an actual model step, the supplied `p` must itself
be a valid lower bound on the intended predicted decrease, and `r` must be a
valid upper bound on the intended norm (or their approximation errors must
be charged separately). Rounding only this final expression does not bound
errors from a preceding BLAS solve or norm computation. The companion
`bounded_quadratic.assess_step` therefore keeps `assumptions_verified=false`
and `interval_rounding_verified=false`; its ordinary F64 diagnostics are
not an end-to-end interval computation.

## Native implementation

`build_decline.py` composes the pinned HIA R50 software binary64 reference
with three scalar helpers and the complete `decline_bound` / `decline_gate`
control flow. The complete gate is compiled by the ordinary direct HIA
Linux x86-64 backend; its arithmetic and decision execute in the resulting
shared library. Python owns build, loading and qualification orchestration.

The independently selected profile
`hepta.hia.program.direct-linux-x86_64-binary64-sse2-r50.v1` exports only
the pinned `add64` and `mul64` graph. We preserve that contract. A separate
hosted chain calls those two native scalar exports and repeats the directed
rounding decisions for cross-profile comparison. This is **not** a new
arbitrary-graph SSE2 profile and does not change the installed MCP backend.

## Rounding argument

For any nonnegative exact product of two represented values, its correctly
rounded nearest result followed by one `nextUp` is an upper bound. Products
with an exact zero operand return positive zero directly, avoiding spurious
error amplification at extreme norms. Each of the three successive
subtractions uses a nearest-rounded HIA add followed by `nextDown`.
Monotonicity then gives the returned finite value at most the real value of
the expression above. Infinite or NaN intermediates cannot make the gate
accept. Invalid signed or nonfinite input bit patterns return canonical NaN
and a rejected gate; negative zero is outside the admitted nonnegative bit
domain. This proof assumes the selected scalar arithmetic implements its
specified round-to-nearest operations. The existing software profile is not
claimed to have a universal machine-checked refinement proof.

The procedure intentionally sacrifices acceptance close to zero. A
round-to-nearest expression by itself is not sufficient evidence of a
strictly positive real decrease.

## Independent qualification

`qualify_decline.py` compares complete HIA output bits to the explicit SSE2
scalar chain, then compares every finite lower bound to an independently
computed `fractions.Fraction` expression for the exact represented inputs.
It also checks the gate cannot accept a nonpositive exact decrease.

The frozen suite includes 4,108 valid cases, spanning normal, subnormal,
underflow, overflow, exact-zero and near-zero decisions, and 25 malformed
input controls. Its full input/output record is `decline_cases.jsonl`.
The qualification additionally records platform, Python and NumPy identity,
actual per-call timings, library digests, build receipts and a small ridge
solve residual. These checks establish this finite experiment's result,
not model quality, error-bound validity, production admission or a universal
backend correctness theorem.

Run:

```sh
python build_decline.py --hepta-root /absolute/Hepta --out /new/build/directory
python qualify_decline.py --directory /absolute/build/directory
```

The cloud qualification packaged the exact locally emitted libraries, receipts,
source and independent qualifier into a bounded Python task. That run
verifies each payload digest before loading it. It performs native HIA
execution on the cloud CPU; it does not claim to compile HIA in Colab.

Per-call timing of the complete native software-F64 expression and the
hosted SSE2 chain is not a hardware-F64 versus software-F64 kernel benchmark:
the hosted chain crosses the Python/FFI boundary repeatedly.

## Reproduce the HCSN parity check

The unchanged `hcsn_parity.py` expects the independent NumPy port as
`hcsn_numpy.py` beside it, and the original repository files `model.py` and
`config.py` in a sibling `hcsn_upstream/` directory. Copy those files from
`research/pft_joint_transport_20261229_9712/hcsn_numpy.py` and
`tools/hcsn/direct_stem_20261227/upstream/` in the audited hepta-private-ci
revision, then run `python hcsn_parity.py` from that directory with NumPy,
SciPy and Torch installed. The report binds all four source byte digests.
The source-location setup is hosting; the test loads exactly the same
represented weights into the original Torch model and compares the full
NumPy port's output and every block's hidden, boundary and ready state.
