# Visible response likelihood across distinct teachers

Use the same [six historical simulations](../../PROTOCOL.md) and same
task partition. This is a new objective on exposed data. Earlier action
results stay fixed. The evaluation tasks and model identities are not
a source of new independent evidence. Fit only on successful training
episodes from the GPT and Claude sources. No o4-mini trace in fitting.
Score **all** evaluation episodes from each of these three sources
separately. Separate retail and airline. Study conditional imitation,
not execution, privacy, provider endorsement or commercial license.

Use only visible assistant text of a plain reply, with no tool calls.
Never access or store private reasoning fields, system messages, tool
inputs, tool results, user text or account identifiers as features.
If a reply has no text report an exclusion, and report episodes with
no eligible replies. Never infer a reply for a tool-only step. Each
target is one UTF-8 byte plus explicit EOS at the end of each reply.
Reset suffix history at answer boundaries. Use no hidden task, source
or outcome features. Previous visible assistant bytes may only update
a causal posterior over expert indices within an episode. Training
reward used only for selecting training episodes, evaluation reward
unused. No strings, weights, individual likelihoods, raw identifiers,
trajectories, deltas, generations or byte values in the report.

## Expert and controls

For each domain use the [fixed half mixture](../mixer/README.md) as a
model template. Fit each expert on its associated rows, G on their sum.
Pooled counts must exactly equal direct counting and withdrawal of
either teacher must recover the surviving table. Given G and two
individual models B and C, use E1=.75G+.25B and E2=.75G+.25C.
The primary is sequential Bayesian weighting of G,E1,E2 with starting
weights .5,.25,.25. Compare to G, individual B,C, E1,E2, fixed token
weights, equal episode weights on B and C, and a shuffled training
assignment at the episode level preserving the number of episodes,
seeds 24122704/5. Report task-level winning, losing and tied groups
and gap to hindsight best fixed expert. Verify the two-bit worst-case
gap per episode, not per byte. The hindsight envelope is diagnostic.
Examine first and later replies, exactly unseen complete replies and
coverage. Each evaluation task receives equal weight, aggregating cost
and symbol count across all scored trials before division. Any group
without a target is disclosed and never treated as a success.

Require positive lower bounds for paired loss reduction vs G and
vs the permuted proxy on both o4-mini panels. Require all upper bounds
on degradation vs G on each of four source-matched panels below .01
bits per symbol. Use two-sided Bonferroni intervals across eight
comparisons, 10,000 task resamples with seeds 24122706 through 24122711
in domain-major then GPT, Claude, o4-mini order. Report whether the
unseen reply subset also improves on both o4-mini panels. Require
this for a pass. Do not claim conditional tool learning or full language
generalization from predicting assistant text alone. No deployment,
external access, credits or consensus activity.
