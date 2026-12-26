# Can a first approved cue mask forecast terminal success across domains?

Use the six previously exposed, pinned τ² public simulations, with
the existing task split, terminal success equal to reward exactly one,
and all four trials per task. Simulate a separate explicit permission
for the existing fixed 24 prefix.CUES flags of the first user message.
The approved callback sees neither subsequent messages, outcomes,
tool names, raw arguments nor return values. Host projection necessarily
reads the first user content locally. No text is transmitted or retained.
Absent first message means abstain from model use and report separately.
Do not read an unapproved user action as a request. Check mutation of
every hidden and future field against the pre-output representation.
No lexical fitting, imported glossary, test-time term choice or teacher
feature. No term appears because it was extracted from held tasks.

## Matching

Evaluate each teacher as reported in each of the two domains. For each
teacher, use the first eight sorted training task keys of the other
domain and the first eight training keys here as sources. Compare,
on this teacher's frozen held tasks, all four trials.

* All eight target tasks only, all eight source tasks only, and four
  target plus four source tasks. Each has 32 labels. Use the first
  four in each as the primary mixed arm and the remaining four as
  the complementary mixture.
* With all 64 labels compare eight plus eight to the first sixteen
  target-only tasks. Include the additional rows and labels in cost.
* For each arm use centered least squares, ridge penalty four, free
  intercept, and clip probabilities to the unit interval. Compare a
  constant fit on the same labels and a feature permutation control
  retaining each training task's four cue masks as a unit but moving
  those bundles cyclically by one task within each domain. No target
  outcome influences training or threshold.

Average binary Brier within task, then equally over held task keys.
Primary test compares the 32-label mixed model to the target-only
model, source-only model and its own constant in each panel. Resample
paired task indices 20,000 times with seed 26131224, Bonferroni tails
.025/18. Require all eighteen upper endpoints negative. Record support
and target sparsity, unseen first masks, task counts and success rates.
Report time, label cost, packed three-byte flags and one-byte training
outcomes separately. A mask is a disclosure requiring its own approval.
Check all coefficients against a separate direct matrix solution.

## Offline switching sensitivity

Also measure the fixed primary mixed forecast's ability to rank a
second complete trial. When predicted success is strictly below .5,
replace the reported outcome by the next teacher's whole archived
outcome for that same task and trial, in cyclic GPT, Claude, o4 order.
Compare never and always switching and the exact expectation of
uniformly choosing the same number of switches across the panel or
within each task. Verify the gain identity for the centered switch
indicator and reward difference. Keep a one-trial cyclic shift of
the second teacher within each task as a pairing control. Compare the
target-only fitted gate on its own cost. Record both switch counts
and per-task cost, including the first prefix exposure and second
launch. Report break-even value per switch and net sensitivity at
.01 and .10 success units per switch. Count distinct user cue masks
between paired starts. There is no oracle choosing the better outcome,
live restart or counterfactual continuation. The user simulator,
initial messages and teacher trajectories differ, even with matching
keys. Historical reassignment cannot establish causal business value
or task completion by Hepta.

Freeze the executable before scoring and reproduce all deterministic
fields twice. Include failed panels and distinguish this analysis from
actual permissioned online learning on new users.
