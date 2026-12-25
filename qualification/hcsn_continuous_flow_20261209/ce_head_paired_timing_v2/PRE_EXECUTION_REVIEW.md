# Read-only pre-execution checks

The parent reviewed and accepted the protocol/runner before any warmup or real
paired fit. The summarizer was then independently checked for these concrete
risks:

- It requires all original 18 sealed terminal attempts, including the six LBFGS
  attempts not repeated here. Missing files, wrong source pins, inconsistent
  terminal records or mismatched artifact hashes raise an error. Failed original
  fits are recorded as failed, not silently omitted or reclassified.
- It requires all four rounds and all 48 real fits in the fixed schedules.
  Every round shares the same source identity and each repeated design/parent
  start/fit split matches its original reference.
- B/A ratios mean autograd CPU or wall time divided by analytic time. A ratio
  above one means the analytic arm was faster in that paired observation.
  The geometric mean is exp(mean(log(B/A))) over every predeclared observation;
  invalid/nonpositive/missing observations cannot enter it silently.
- Geometric-mean and missing-input rejection were checked with small fabricated
  timing numbers and a nonexistent evidence directory. Syntax and the balanced
  48-identity schedule were checked without actual model/data reads. This is not
  a substitute for the separately recorded eight runtime warmups or 48 real fits.

No source or output of the original 18-fit/quality studies was changed. Actual
execution still waits for terminal original results and quality, release of the
task's cloud leases, and the coordinator's observed nonoverlap window.
