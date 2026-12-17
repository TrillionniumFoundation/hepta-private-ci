# First-hit/clock repaired regression: actual results

The repaired kernel was frozen at commit 83d32281cc7572c29d87adaa48e582b7e0d6e8eb before
this separate run. The original rejection is retained in ../run_01_rejected/.
The only kernel change stops further bisection when all original acceptance
criteria are already met. It preserves the same six groups, inputs, thresholds,
64-iteration bound, rejection checks and resource limits.

The corrected fixed regression passed all six groups:
18 independent high-precision quantiles; 3 survival endpoint/ledger cases;
2 auxiliary-future discard cases; 4 terminal/clock priority cases;
1 changed-mode two-segment sequence; and 27 declared domain/numerical rejections.
These are deterministic engineering fixtures, not independent scientific trials.

The maximum saved independent conditional-CDF residual is
3.6109427279723936e-13.
The maximum horizon-CDF relative error is
2.580251825449052e-15.
Both remain within the original fixed 2e-12 comparison threshold.

The original receipt records wall 0.9377672249975149 seconds,
user CPU 0.756184 seconds, system CPU 0.12961299999999998
seconds and peak child RSS 30130176 bytes.
Python 3.12.16 / NumPy 2.3.5 ran on one CPU with nice15, 256MiB address space,
CPU limits 8/9 seconds, core limit zero and outer wall10 seconds.
The owned process group was absent after normal exit. Original and executed
source snapshots matched before/after. The complete 145129-byte original
verification JSON, launch, limits, cleanup, logs and receipt are preserved.

This closes the observed unnecessary-overrefinement failure for the fixed
cohort. The kernel remains a numerical scalar reference with rejection exits:
global libm/branch error bounds, exact-real time-cost enclosure, gradients of
the joint stopped law, correlated multi-neuron stopping and natural-quality
gains require their own evidence. No random draws, neural model calls,
scientific training, HIA execution or further regression runs occurred here.
