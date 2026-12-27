# Can a circuit allocate one active head under protocol switches?

The previous study showed that replacing the pooled head hurts retention.
Freeze this additional experiment before reading the remaining six workflow
archives (the git cache can already contain their bytes). This is a controlled
replay with arbitrary block order, not an autonomous environment. No actions
are executed and no new acknowledgement or settlement rights follow.

## Sources and ordering

Use the identical six policies from the frozen 16-task update in ADAPT.md.
In order they are the pooled source, local pooled, centered pooled, local
role split, centered role split and the bias-only update. A role split emits
one selected head per step. Add both constant controls outside the circuit.
Remove all 16 charged task keys from every block, sort other keys by the same
telecom task digest. A unit is one task in one block, with all trials and all
scorable steps pooled. Count repeated keys when the protocol changes, never
interpret them as independent new users. Report absent and empty units.
Reset the gate between agents, keep it across blocks. Start the first block
from an equal mixture with no access to a domain, teacher or protocol tag.
For each agent use order op, no-user, no-user-op. Report a separate diagnostic
for all six permutations. Data come from the same pinned tau2 revision.

| policy variant | o4-mini Git blob | GPT-4.1 Git blob |
|---|---|---|
| op | 16bf36840afd8bd3bea253124c93991bc2513090 | ca729ab0e575fb4a85ddbebab49762407017a801 |
| no-user | 825548c770629508762ef02768c9cdfec0f5ff6f | 579ec9f2a70ba0c8ebfa3380b973f0e390c03f70 |
| no-user-op | 3a1020533aefd786bb5c49989cdf1fec418c3bb0 | 5b6b0bb19c47861801cdb36d1a08796062d4ed7b |

## Primary and controls

Use a fixed-share expert distribution with switch probability 1/98, update
with exp(−0.5 × task error), transition mass uniform over other experts.
Only completed earlier tasks affect the next gate. Primary is o4-mini
expected accuracy of probabilistically selecting a single policy per task.
This is directly calculable because the teacher determines the entire history
and reveals actions. Compare with the best fixed arm chosen in hindsight,
the original pooled source and the prior 16-task centered split. Call this an
advantage over every individual policy on this stream only if it beats the
best fixed arm on the primary order. Report realized performance on a
single seeded path as well as the analytic expectation. Compare no sharing,
a known-block oracle, the exact best path with up to two changes, and simple
top-one routing. Score against a tracking bound. Never apply the mixture
bound to top-one.

## Cost reduction

Full observation requires all six policies to be scored on each historical
task even if only one serves. Restrict to uniform independent audits of one
task in four. Before updating on audited tasks use importance weight four
and learning rate 0.125. Apply fixed share every task. Only the selected
policy serves on non-audits. For 512 seeds from generator 24122603 report
mean, range, 5th and 95th percentiles of realized accuracy, policy calls
weighted by step count and audit fraction. Do not charge constant controls
or research-only comparators to the gate. Count active selection separately
from historical replay. Full information here is the teacher action only.
Missing feedback, withdrawal or a change in teacher behavior caused by
the serving policy invalidate the comparison. No adaptive use of the new
results for this experiment.
