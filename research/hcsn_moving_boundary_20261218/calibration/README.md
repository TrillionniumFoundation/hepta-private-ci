# Affine-boundary risk calibration — reconstructed version

This directory was reconstructed after an executor reset. See
`ENVIRONMENT_RESET_20261218.md`. The previous 272-attempt run has only observed
aggregate values available; its raw records were lost before publication.
Historical observations are explicitly marked `raw_available=false` and are
not presented as recovered experiment data.

The fresh `reconstructed_v3` run is complete with all 272 actual attempts and
unchanged source hashes. See `RESULTS_ZH.md` and
`results/reconstructed_v3/summary.json`. These new records have their own
timestamps and published source identity; they do not replace lost historical
records under the old identity.

## Scope and mathematical contract

For known positive initial margin `x`, diffusion `sigma`, horizon `T`, and known
drift `mu`, solve the first-hit probability to the deterministic boundary
`b(t)=v*t` for a supplied target `q` in `(0,1)`. This is a one-dimensional known
inverse problem. It is not encoder training, hidden-state inference, or general
language-model weight editing.

With `a=mu-v` and `s=sigma*sqrt(T)`,

\[
F(v)=\Phi((-x-aT)/s)+e^{-2ax/\sigma^2}\Phi((-x+aT)/s),
\]

\[
F_v=\frac{2x}{\sigma^2}e^{-2ax/\sigma^2}\Phi((-x+aT)/s)>0.
\]

The limits are zero and one as the boundary slope tends to minus and plus
infinity, so each interior target has a unique finite slope. The implicit
sensitivity is `dv/dq=1/F_v`; known drift is essential, since only `mu-v` is
identified if both are unknown. Low derivative magnifies target-estimation
noise. Finite velocity limits can make an otherwise valid target infeasible.
These first-passage identities were already present in the repository's
`f1d6bf2` moving-boundary research.

If a frozen feature head has `v=w^T z` and protected rows form `Z`, let `P`
project onto `ker Z`. When `z^T Pz>0`, the minimum-norm protected edit is
`delta_w=delta_v*Pz/(z^T Pz)`. If that denominator is zero and the requested
change is nonzero, protection makes the edit infeasible. This protects only
the supplied frozen feature rows, not arbitrary future inputs.

## Implementation and diagnostics

`risk_calibration.py` implements bisection, Brent, safeguarded Newton, implicit
sensitivity, and the same scalar log-odds objective optimized with Adam.
Candidate acceptance uses actual probability residuals, not optimizer flags.
`test_risk_calibration.py` covers independent high-precision formulas, the
first-hit density integral, inverse sensitivity, budget failures, and endpoint
diagnostics. These are newly reconstructed tests, not recovered test receipts.

The only planned solver diagnostic change normalizes Brent `iterations=0`
when its returned root is exactly a bracket endpoint. It does not short-circuit
or change the SciPy solve. Interior roots retain SciPy's diagnostic count.

The portable entry points resolve this directory and its parent with
`Path(__file__)`. The parent numerical files are the dependency source of
truth; all used files are hashed at the beginning and end of a new run.

## New run after source publication

Use the environment containing NumPy, SciPy, Torch and mpmath. From the
repository root, after publishing the reconstructed code and protocol:

```sh
python research/hcsn_moving_boundary_20261218/calibration/run_risk_calibration.py \
  --source-commit PUBLISHED_FULL_40_CHARACTER_COMMIT \
  --output /absolute/path/to/fresh_calibration_reconstructed_v3

python research/hcsn_moving_boundary_20261218/calibration/test_risk_calibration.py
```

The runner refuses an existing output directory. The immutable source commit
is recorded along with new timestamps, environment, source hashes, all 272
attempts, every failure, sensitivity diagnostics and independent 100-digit
references. It also records imports, warmup, independent checking and total
process wall time. Avoid other heavy jobs during timing.

The new protocol retains all 34 physical/target problems and two repetitions
from the recovered original protocol. Adam retains learning rate 0.1 and its
4,000-update budget. Bracket methods retain their original tolerances and
budgets. Source/version provenance and endpoint diagnostic handling are
explicit changes; the case panel is not retuned after the old observations.

Any measured scalar CPU speed ratio concerns this implementation and known
inverse problem. Probability-space underflow in the specified Adam API is an
implementation/initialization limitation, not a proof against backpropagation.
No HIA performance, GPU speedup or large-model training advantage is established.
