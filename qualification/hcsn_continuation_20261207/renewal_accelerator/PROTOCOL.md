# Native-device finite-renewal primitive qualification

Frozen design before CPU/CUDA execution, 2026-12-07. This is a new implementation
of the constant-generator point-active finite-renewal formulas already present
in `theory/FINITE_FLOW_GRAD.md`. It does not replace the full active/age state of
an arbitrary population and does not turn the recurrent population backend into
a GPU implementation.

## Implementation contract

Six tensor inputs are time, initial margin, drift, volatility, reset margin and
deterministic refractory delay. Standard broadcasting is allowed. Outputs are
expected event count, event rate, refractory probability and active probability.
The module uses native PyTorch operations on CPU or CUDA, with native FP32 or
FP64 arithmetic. Unlike the earlier CPU wrapper, it does not transfer values to
NumPy and back during forward/backward. The QVI boundary adapter remains a
separate CPU component and is not accelerated by this work.

The declared box is `0<=t<=3.2`, `.02<=x,g<=2`, `|mu|<=2`, `.1<=sigma<=2`, and
`.05<=d<=2`. Exactly 64 renewal terms are evaluated, independent of input values;
the cap covers `ceil(t/d)` throughout this box. More terms can be declared, but
no forward call may silently truncate a nonzero term. A wider parameter box
requires a separate qualification. These are numerical admission conditions for
this kernel, not restrictions asserted for the general mathematical theory.

Nonpositive shifted times use the smooth zero extension. Because `where`
evaluates both branches, inactive arguments are replaced by safe finite values
before logs, division and derivatives are evaluated. The ordinary reflection
term uses `torch.special.log_ndtr`; its negative tail uses the mathematically
equivalent erfcx expression to avoid cancellation of large logarithms. If both
normal arguments are below -40, the CDF, density and first derivatives are below
FP64 range on the admitted box, so the branch is safely zeroed. No probability
clipping, surrogate spike gradient, discretized time mesh or straight-through
estimator is introduced. Refractory probability is the sum of first-hit interval
probabilities, avoiding subtraction of two large repeated counts.

The tail zero is a finite-precision underflow treatment. Higher derivative orders
and precision beyond FP64 have not been qualified and are not claimed exact.

## Predeclared checks

- Values, JVP and VJP against the existing independent NumPy analytic reference
  on scalar, broadcast, integer-delay-transition, tail and 128-random-input cases.
  FP32 is compared to FP64 reference evaluated at the exact rounded FP32 inputs.
- Tiny FP64 `gradcheck` on both CPU and CUDA, including a time exactly equal to
  an integer multiple of delay. This separately uses finite differences.
- Probability bounds, active plus refractory mass, and zero derivative of their
  sum. Invalid domains and insufficient static term caps must be rejected.
- Scaled absolute error `abs(actual-reference)/(1+abs(reference))` thresholds:
  `2e-8` for FP64 values and derivatives, `8e-4` for native FP32, and `2e-5` for
  mass/probability invariants. Report every row, not just pass/fail.
- CPU and CUDA timings, both native dtypes, batches 256/4096/16384, two warmups
  and five measured repetitions per forward and forward-plus-backward mode.
  Synchronize CUDA before and after every timed operation. Inputs already reside
  on the device; transfer and host validation are excluded and labeled. Record
  measured elapsed times, device name, versions, and CUDA peak allocation where
  available. No speedup is assumed before execution.

The runner accepts a portable `--reference-root` pointing to the original theory
directory and `--output-dir`. Source and reference hashes are recorded with all
results. Use `--require-cuda` when a GPU result is intended; an unavailable GPU
then fails explicitly. Every actual qualification failure is preserved in the
JSON result and exits nonzero. There is no task training or large-model quality
claim in this qualification.

Example:

```bash
python qualify.py --reference-root /path/to/theory --output-dir /path/to/results --require-cuda
```
