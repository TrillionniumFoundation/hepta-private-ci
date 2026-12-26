# Select the service and method without knowing the current service

Prior [turn-level study](../dialogue/README.md) used train and test. For
this separate task, keep all 20 SGD dev dialogue files and the dev schema
unread until this protocol is published. Tree b6cdf2665e8c2968a4dfe3438d3c5c3dea3a99f7
at e852981ae34990f4358979625854259302feaa78. The train schema has been
inspected. The development catalogue is the sole source of available API
descriptions, fully visible to all methods. Before reading a single dev
dialogue commit input identities, code, all model digests and evaluation.
No tune on dev, no train or test dialogues reused as dev. No agent execution.

Use the same previously trained joint_127 call-or-reply score without
changing its Q24 threshold. Every user-to-system decision chooses reply
or a pair (service_name, method) in the entire available development schema.
The first recorded invocation is the target when present. No per-dialogue
service list, current annotations, belief state, parameters, assistant
utterances, slot values, oracle intent or future turns as inputs. Use only
the observed preceding user utterances and identities of previous service
calls. Teacher-forced, no generated arguments. Separate conditional method
accuracy from end-to-end exact decision accuracy. Score ties as misses.
No per-task text or identifiers committed.

Freeze a 1024-bucket signed unigram representation with no IDF. Split
camel case in method identifiers, tokenize all inputs with the previous
ASCII convention. Accumulate up to four user turns with 0.7 decay.
Normalize each turn vector before combination, normalize the result.
For history use the last prior observed service and method names only,
in a separate view added at weight 0.5 to the combined text, then normalize.
Do not count reply as an invocation. Use training calls only to learn a
ridge map from the history view plus intercept to the train operation
one-hot catalogue. Same 4I penalty, no hyperparameter search, Q24 weights.
Feed all teacher positions, including earlier calls that were mispredicted.

Compare five rankings. Lexical description cosine uses the text view,
history cosine uses the augmented view. A direct one-hot model only knows
exactly matching pairs and treats other pairs as score zero. A projected
model multiplies the same readout by a fixed train-to-dev descriptor cosine
matrix. The primary route is the projected score plus 0.5 times the history
cosine. Each descriptor equally combines the normalized identifiers,
service description, method description and required slot names then
normalizes the sum. All use the complete catalogue, never a true-service
filter. Include an always-reply control and the upper bound from perfect
methods behind a fixed call gate.

Primary contrasts require the primary route to beat direct one-hot and
history cosine on exact next-decision accuracy, each with lower quantile
0.025/2 strictly positive on 10,000 paired dialogue bootstraps seeded
24122683. Also require its point estimate to beat always-reply. Report
conditional method hits and first-on-dialogue calls, known pair, renamed
provider (method string in train but exact pair absent), new method,
missed calls, false positives, wrong methods and ties. Compare training
and dev user-history overlap and identities relative to the earlier test.
Stability diagnostics do not establish production eligibility. Determine
whether catalogue similarity helps beyond shared spelling or obscures
specialization. If the primary fails, keep the precommitted result.
