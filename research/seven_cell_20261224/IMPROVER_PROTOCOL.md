# Can the produced update rule beat ordinary optimization?

This is a new, bounded synthetic development study. It is separate from the
upstream V4 protocol. No V4 tasks, artifacts, scores or seeds are inputs.
Freeze before running. Do not select a new method on these test outcomes.

## Object and cost

An improver is data (estimator, penalty index, proposal stride). The estimators
are mean of eight, mean after dropping one high and one low, or mean of the
last four. The indexed penalties are 0, then powers of two from 1 through
4096. Apply the actual integer HIA credit step at full radius and zero error
budget using the resulting count and total. Initial program is mean, index 4
(penalty 8), stride 3. Each generation searches all three estimators on three
indices centered on its own index, at its own stride, shifting the triplet into
range if necessary. Always include the incumbent. A changed program emits a
successor with stride halved, floored at one. Retaining the same program keeps
its stride. Ties keep the incumbent, then prefer lower estimator and index.

Each of two generations receives 192 fresh tasks. Keep the first generation's
data for the second selection. Refit to cumulative data. Use exactly nine
scored candidates per selection in each searching arm. A fixed-rule archive
uses the same initial triplet, then the winning program's index and the closest
two indices to 4 and 9 distinct from that index, filling from 0, 13 as needed.
A fixed-proposal retrainer repeats the initial grid on cumulative data. A
nonrecursive interpreter uses the initial choice to compute the second triplet
by ordinary conditional logic. Check that it produces the same learning rule
as recursive dispatch. A separate strong calibration control fits a continuous
shrinkage coefficient in [0,1] for each of the three estimators by least squares
on cumulative development tasks. Also report frozen, hold and generation one.
Charge actual candidate-row counts. The analytic control has fewer candidate
rows and floating arithmetic. Do not claim latency equivalence.

## Data and comparison

Use NumPy default_rng on 32 independent seeds 771001 through 771032. Use
integer L=4194304, latent targets uniform integers in [-L/3,L/3] with endpoints
rounded toward zero. Each observation has independent discrete uniform noise
in [-L/2,L/2]. In a switch task invert the latent mean on the first four
observations. In a transient task invert it on the last four. In a corruption
task replace one random observation with either extreme +/-L, equally likely.
Stable tasks have no intervention. Development task probabilities for stable,
switch, transient and corruption are 0.30, 0.50, 0, 0.20. Start development
at parent zero. Test independently on 256 new tasks of each type, once on
parent zero and once on a partly informative parent equal to floor(target/2).
Only this scalar parent is visible to the policy. Each pair uses the same
observations. Use normalized squared error against the latent target.

The primary statistic is equal-family mean archive error minus generation-two
error on the zero base, paired across seed means. Require positive lower
endpoint of a two-sided 95% t interval (31 degrees of freedom), no negative
family point difference and improvement over the fitted continuous
calibrator before recommending recursion. All other contrasts are descriptive.
Expose every selected program and seed-level loss. This small program space
tests learnable rule selection, not open-ended self-modification.
