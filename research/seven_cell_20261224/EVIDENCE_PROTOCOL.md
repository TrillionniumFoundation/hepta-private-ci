# Sequential evidence for deciding whether to differentiate

This is a new, synthetic, policy-selection experiment. It uses neither image data nor the
private V4 experiment. Commit the protocol before drawing outcomes.

* Four views × six confidence levels, equally likely. A full view yields a signed gross
  benefit of +32 or −32 integer units relative to stopping. Its fee is 4. Marginal mean
  gross benefit by confidence is [16,12,7,3,0,−6]. Three environments add a fixed
  per-view offset [0,0,0,0], [−9,−3,3,9] or [−15,−5,5,15]. The fourth flips the
  medium offset between generations. No change within a generation. The trainer never
  sees these expectations. Higher net benefit wins.
* 512 independent repetitions per environment. Seed 6122408. All arms start at the
  rule that buys at the first three levels. Each generation draws 32 fully observed
  training cases per cell. Fit one local buy/stop table shrinking to the leave-view-out
  mean with weight 16. Also fit the pooled rule, a local confidence cutoff per view,
  and a raw local table. Refit from scratch on the new generation. Use the same training
  draws for all arms. Price all observations, including the training views.
* On fresh B, compare the fitted shrunk table against the current parent. Both
  policies are deterministic. Only disagreements require a full observation.
  Draw up to 1,024 independent uniform disagreements with replacement. Conditional
  on the prior history and training, normalized differences are in [−1,1] after
  dividing by 36. Arm sequential uses a uniform mixture of wealth processes betting
  1/16, 1/8, 1/4, 1/2 and 3/4 on the sign-adjusted continuous score. Accept on
  the first wealth ≥40. Otherwise hold. Allocate 0.025 per generation. Compare
  fixed-endpoint positive mean, unconditionally fitting every generation, pooled,
  local cutoff, raw local, frozen and full information oracle. No construction
  of a child after observing B. The same potential outcomes apply to all gates.
* Main estimand across repetitions in each environment is second-generation
  expected net gain vs the frozen rule and vs the fixed-endpoint gate. Report
  mean and descriptive paired standard error plus true negative adoptions, null or
  worse adoptions by lineage, mean B read cost and exact population value per arm.
  Report both the two-generation evaluation value and the training/validation
  read-adjusted value over 10,000 subsequent decisions per generation, using
  the known finite population instead of noisy C samples. Use no terminal targets
  for selection. A benefit claim against a control requires positive lower
  bounds (mean − 3 SE) net of training and evaluation fees in all four settings.
  Also report a constant-effect null calibration (independent ±1 scores). This
  assesses repeated selection in a finite task, not production recursion.
* The GPU program has no external data dependencies. If a hardware route fails,
  record that fact. CPU reference work is separately identified. A change to the
  sampling law, stopping rule or protocol requires a new experiment.
