# Can a global conditional solve improve the trained recursive actor?

The 24-model training requested under TREE_RISK.md has started. No training
outcomes from its complete run are known at this lock. Use the local CPU
checkpoints of all 24. The previous nine-speaker study has its own contract and
is not part of this policy fit. No person identifier or latent grammar index in
the policy. Use 7,680 training examples to estimate the tree and fit policies.
Freeze the output decisions before their first transfer to the 3,072 tuning
examples. These tuning examples are used in multiple studies.

* Reuse the exact Q24 capital templates, integer on/off trajectories, physical
  estimates and grammar forecasts. For each adjacent pair of dates and each
  head retain the **cumulative** capital displacement of the on-policy from its
  own disabled schedule. It sums to zero over the four heads. It consists of
  two opposite pairs at each date. Scale each signed displacement magnitude by
  the same fraction for the two pairs and truncate toward zero on the lot grid.
  Actual purchase equals today's base plus today's scaled displacement minus
  the previous one. Only nonnegative purchases are permitted. Final displacement
  is zero. This fixes dates and terminal margins under all admitted controls.
* Let the fraction be selected causally at each date from {0, 1/4, 1/2, 3/4, 1}.
  Fit exact finite-action dynamic programs in real arithmetic, reporting numerical
  residuals in the implementation. Keep every feasible prefix of previous choices.
  A continuation must exist for every training child. Compare with the best
  fixed fraction and the best precommitted three fractions, both fitted on
  the same lattice and sample. Include no exchange and full exchange. Optimize
  both the empirical recursive objective and the corresponding constant-root
  objective. Report the recursive criterion on both policies and the associated
  mean, head losses, fees and lower-dimensional control counts. No further
  network fitting. Report unreachable test histories explicitly and make
  no gain claim if a conditional action is missing.
* Compare the laws on deployment, including the value of using intermediate
  preferences in the control solve separately from using them in initial
  training. Never infer superiority to all continuous controls, all networks
  or an unknown population from a finite training maximum.
