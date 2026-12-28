# Can prior sharing exploit the precise state instead of a coarse context?

[First study](PLAN.md) showed that local probability calibration by the raw
prefix outscored the graph at all three point estimates. Reuse that stronger
raw local baseline including the four virtual observations centered at its
own current coarse posterior. Correct only at the 64 most frequent visible
64-bit prefixes of the **source** domains (7,725 training rows, deterministic
lexicographic tie break, no target inputs). Sharing uses the same 64-byte
snapshot budget as the coarse study. One byte per fixed public slot,
zero for fewer than four observations, otherwise 1 + round(254 times the
smoothed raw conditional probability). No private dictionary expansion,
counts, source names or cross-episode keys on the wire. A threshold alone
does not provide privacy.

Use the same clients and data, time order, 8-task sync and final 57
tasks. For each sender use their available probability as a prior for
the local raw counts with the same mass four. Substitute the current
local probability for missing or out-of-dictionary slots and for self.
Average predictions using normalized weights fit only to previous tasks.
Use a uniform start and exp weights with learning rate 1/2. Improve the
ability to discriminate peers by using **one observation as the unit**
of cumulative loss, with weights still frozen within each task. Bound the
extra regret of delayed updates. For one version use a single selector per
client and for another one per dictionary entry. Primary is a single
selector with loss on the sender's proposed *final smoothed prediction*,
not on its bare prior. Include an exact probability reference using the
same threshold, a no-suppression comparison (minimum one), fixed uniform
weights, per-entry selection, and no communication. Measure actual changed
decisions, dictionary coverage and available fanout by source, message
cost, upper bound on direct rounding effects and regret. Require lower
Brier than raw local, uniform and the old coarse-prior raw network and
no lower hit rate than raw local in each source for the primary rule.
Use the same paired resamples and strict negative interval requirement.
Report dependence and experimental scope as before.

Distinguish a change of peer information from generic smoothing with a
sham control: each sender permutes its 64 encoded slots by the same fixed
cyclic offset of 17, all other conditions identical. No choice based on
outcome, no new independent tasks or authority to share real data.
