# Separate choosing a value from coverage

Use the same [teacher-forced panels](README.md), training-only map and
normalized oracles. Reveal the current service, method and parameter keys,
never the current values before prediction. Earlier utterances and call
arguments are available. Do not look up external resources, invoke a tool
or publish a dictionary, projected input, weight matrix or individual record.
No new holdout or post-deployment outcome is claimed.

Fit an independent multi-output ridge head for each of the 95 training keys.
Use the training map of constants observed for that key in at least five
distinct dialogues, sorted lexically. Append one residual class for values
outside the map. Project the latest user utterance, the preceding assistant
response and the earlier conversation to three 128-dimensional signed
unigram/bigram blocks, with the last four older utterances geometrically
weighted by 0.7. Give the method and service identifiers 64 signed coordinates.
Add one bias. Ridge 4 on every coordinate. Quantize to nearest-even Q24.
In case of a tie, unknown key or residual output, abstain. Do not use
development or test outcomes for feature fitting.

For each key use four comparisons plus a preselected primary.

1. The previous carry-or-mode rule, reproducing all reference counts.
2. Pure ridge applied to the fixed constant map.
3. Most recent literal key-specific dictionary hit, searching utterances
   newest to oldest and preferring longer values within one utterance.
   Ties use lexical order. If no hit, use carry-or-mode.
4. Always carry a same-service, same-key value if present, otherwise use
   the pure ridge head.
5. Primary. First look for a literal dictionary hit in the current user
   utterance, then carry when available, then use the ridge head, finally
   use an earlier literal hit only on ridge abstention.

Measure coverage, wrong proposals, abstentions, nonempty all-correct calls,
unseen-key calls and per-dialogue differences. On both panels require more
completely correct nonempty calls and fewer wrong proposed fields versus
carry-or-mode, and strictly positive lower bounds on paired dialogue-macro
differences versus carry-or-mode and historical literal matching. Use
10,000 paired resamples per panel with seeds 24122687/24122688, quantiles
0.00625 and 0.99375 for four comparisons. Report failure of any condition.
Report the fraction of keys with proposals above 80 percent precision, with
abstentions visible. Every correct value must respect dictionary-or-prior
membership. Reproducing an oracle-key argument never establishes action
authorization or downstream success.
