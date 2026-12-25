# GRID development experiment, beyond independent characters

The empirical development ceilings and sensor coverage are known. No labeled GRID fit
has yet run. Finish the original zero-shot scoring before any labeled fit. The
following defines a new task-conditioned family. It has access to the public grammar,
so compare it against grammar-aware baselines. Do not compare its scores with
unconditional English pretraining as a test of cell architecture.

* Inputs remain four causal prefixes with 4, 5, 6, 8 observations. Forecast
  positions 9 through 16 and the same three physical quantities, including all
  four remaining motion and energy windows. The supplied text is visible on its
  artificial clock. Add actual per-block sensor availability and the 16 speech
  spectral-band features per sub-window of the visible prefix. Never give
  endpoint, subject index, complete script, basename or an unseen word to a model.
* Use only the observed 8-character target. The first command is determined by the
  fourth visible character. The sixth word cannot affect the target. Marginalize
  all compatible strings under a product of four categorical laws with a common
  recurrent state. Condition the color on the visible characters. Prove and test
  the exact collapse and score both joint and per-letter decisions. Compare
  independent marginal modes, most likely legal suffix, legal maximum expected
  character accuracy, and an equal-weight joint and character utility.
* Development labels come only from 1 to 20. Tune on 22 to 25. Leave 26 to 34
  unscored until decision rules, rejection conditions and calibration are frozen.
  The raw decoder and missing data checks can run before that. Compare identical
  learned dimensions for leak and centered signed reissue, plus an ordinary GRU
  with its own size and speed reported. Use the original three seeds. Preserve a
  text-only baseline, mask-only and physical ablations. Include uniform grammar and
  training-frequency baselines. Distinguish an empirical ceiling on each labeled
  panel from an implementable decoder. Speaker-weight performance within panel.
* First stage estimates forecasts, using negative log likelihood of the full
  observed suffix and training-scaled physical errors. Later control must use
  the same public costs and expiry convention. A proposed allocation change must
  be re-evaluated with the original accounting and the mode-specific loss checks.
  Keep the two risk laws and report the specific one used during optimization.
* Development is exploratory. Diagnose gains in whole hits separately from the
  probability forecasts. A free-disposal or no-update comparator is required.
  A valid null result remains in the record. Freeze any ultimate test comparison
  in an additional plan. No claim regarding free-form language or user satisfaction.
