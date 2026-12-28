# Do visible assistant replies explain part of the call timing loss?

The previous binary gate drops 3,377 true calls and proposes 1,486 unwanted calls
on SGD development data. Freeze a new comparison using the same 164,982 training
prefixes, full 30-operation development catalogue and same 24,363 decisions.
All data splits have been used previously. This is a diagnostic, not a new
holdout. We will not run tools or use private traffic.

Before the current service action or response exists, use only current user text,
the previous visible assistant utterance, count of prior calls, number of user turns
and time since a previous call. No service name, current response, hidden annotations,
state, dialogue act, parameters, result or future turn enters this binary gate.
Treat consecutive user messages as a single pending decision using the latest
message and the prior assistant. Count calls only after the decision is formed.
Never use real assistant text outside the local authorized observer. This run uses
only the public synthetic dialogues. No raw text or learned dictionary is exported.

Hash case-folded word and adjacent word pairs (64 tokens per message) into 1,280
signed coordinates per role with independent spans and unit norm per block. For
the interaction block take the Cartesian product of distinct unigrams from the
first eight tokens on each side, normalized in 1,024 separate signed coordinates.
Append 64 bounded structural coordinates and a bias. Maximum feature width
is 3,648 before the bias. Fit one binary least squares readout on one-hot labels
with ridge 4 on all coordinates including bias, unit weight per observation,
nearest-even Q24 coefficients and argmax with ties rejected. No tuning.
Aggregate train-file Gram and target terms, no activation archive.
Check the numerical residual and a dense subset, and compare full and
training-file-removed heads against separately accumulated training subsets.
Compute a label-conflict lower bound on the reused population for each exact
feature map. Identical representations cannot be deterministically separated.

Ablate in order. Frozen old gate, new structure plus user text only, plus previous
assistant text, plus interactions. Include removal of user text and a shifted
assistant control using a different dialogue in the same file at inference on
the fixed full head. This last control measures disruption and is not retrained.
Rank actions with the previously frozen projection (no history bonus) across
the whole development catalogue for every gate. Keep combined ranking as a
second check. Count missed calls, false positives, wrong selections, correct
calls, tie counts, accuracy conditional on first or subsequent calls, and
dialogue-macro accuracy for call decision and full service-method selection.

On development, require the full interaction gate with projection to beat both
frozen gate and current-user control in dialogue-macro full decision accuracy
with simultaneous 95 percent paired bootstrap intervals and reduce misses with
no increase in false positives versus the frozen gate. Use 10,000 dialogue
resamples, seed 24122684 and two Bonferroni-adjusted comparisons. Report
failures even if a different configuration scores higher. On the previously
observed SGD test split, separately assess call timing without loading the
test service description or ranking actions. Compare counts and macro accuracy.
Record the cost of including prior visible text and counterexamples to any
claim about autonomous execution or global usefulness.
