# Delayed credit transfer experiment

This fixed simulation uses no task data from other experiments. The primary
contrast is the equal-family average of validation-selected ordinary MSE minus
expanded-selector MSE on fresh terminal labels. The independent unit is the
whole simulated history, including its future window. Report family means,
paired standard errors, and the equal-weight estimate with its two-sided
normal 95% interval. Family-specific comparisons and all other contrasts are
diagnostic. Require a positive primary lower bound and no family with worse
point risk before advocating transfer. A failure keeps the ordinary selector.

The ordinary set is hold, the original Q24 step at eta=1, exact sample mean,
the last eight available events by event index, and half-life-eight EWMA.
The expanded set adds the pre-specified retention/uncertainty step and a
two-window switch. Each unit uses arrival-ordered 48/16 for selection, then
refits using the same 64 labels. The 32 terminal labels never choose the rule.
The observation count is equal. The expanded set computes more proposals,
so these comparisons do not establish a compute-adjusted improvement.
The policy called scrambled reverses event-index metadata while retaining
arrival order. The pointwise oracle is an inaccessible diagnostic lower bound
on realized loss among the first seven candidates.

The stable/stale and late_switch/transient pairs have identical distributions
of available histories within each pair. Their future labels differ. Gains in
one regime need not transfer to another. The simulation uses independent
histories for each family. Seed 241226083, 2048 units per family. Only a
nine-unit CPU smoke per family on seed 1234 preceded freezing. The preferred
T4 run must return a GPU tensor and device observation. A NumPy run is a
separate CPU reference and can be evaluated without claiming GPU allocation.
