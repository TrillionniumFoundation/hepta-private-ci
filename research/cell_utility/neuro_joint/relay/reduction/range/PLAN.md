# Remove clipping tails in the split dense circuit

Reuse only the [frozen three B models, B scales, and test parser](../PLAN.md).
Test is exposed, and the previous 8-bit clipping failure motivated this
diagnostic. No new fitting or model selection. Lock the program and
evidence inputs before evaluation. Keep the root term and readout in
float64. Report all three encodings, plus the old clipped 8-bit
deployment and original float32 dense predictor.

* Escape. Keep the 7 by 5 float64 B thresholds. Each ordinary 8-bit
  coordinate uses the prior symmetric code. The reserved -128 value
  signals a little-endian float32 of the true remote coordinate appended
  to the sender's five-byte header, in coordinate order. Authenticate
  neither contents nor sender in this local simulation. Report actual
  size distribution, worst possible payload, and the overhead per escape.
* Fixed range. Derive a per-coordinate upper bound from the first eight
  binary structure features per sender and the norm of the lexical input.
  Enforce input constraints. Round symmetrically to [-127,127] in this
  range without clipping. The bound is derived from model and feature
  contract only, never a test statistic.
* Shared exponent. For each sender take a model-only power-of-two bound
  on all five coordinates. Transmit a 5-bit shift and five signed 7-bit
  codes, exactly five bytes, choosing the largest shift in [0,31] such
  that all five magnitudes remain within range. Never silently clip.
  Nearest ties to even for every encoding. No adaptive state beyond
  this per-row per-sender exponent.

Check canonical lengths, forbidden values, nonfinite escapes, range
extremes and truncated frames. Derive coordinate and probability error
bounds, report analytic worst-case bounds and empirical row-wise upper
bounds separately. Measure mean, p99, p99.9 and worst probability errors
against float64, count threshold flips, count all rows with at least
one old clip and measure those rows separately. Report payload, scale
metadata, and timing as an in-memory exercise. No deployment claims.

As before use per-dialogue Brier and accuracy, halves and step balanced
accuracy with 4,000 paired dialogue resamples (seed 2412880), averaging
losses by seed. Require the escape mean at most 36 bytes per example
and maximum probability error below .05, with upper 95% Brier increase
versus uncompressed dense below .0005. Independently require the
shared-exponent packet fixed to 35 bytes with maximum probability
error below .08 and upper Brier increase below .0005. The fixed
coordinate range is a diagnostic. Test errors do not guarantee future
worst cases. Endpoints do not send raw text, but their messages remain
sensitive and no user-to-user sharing is implied.
