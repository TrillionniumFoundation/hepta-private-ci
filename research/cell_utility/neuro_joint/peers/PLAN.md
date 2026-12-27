# Can local feedback choose which other cells to listen to?

Keep the eleven tied inhibitory maps and HIA readouts from the preceding
experiment. Each predicts an action on its local visible input. Add the raw
readout as a twelfth candidate. The 2 sources × 4 trials on the 114 exposed
telecom tasks give eight replay streams, not independent people. Identify a
stream by source and trial. Order all streams by sorted blinded task key.
All eight must finish their prediction before that task can affect any other
prediction. No stateful rollout is inferred from archived action prefixes.

Treat each candidate call as 1, reply as 0, exact ties as 1/2. The missing-task
case is inactive with no synthetic label. One unit of time is one task, with
squared probability loss averaged across its observed decisions. Update each
stream's local distribution over graphs by exponential weighting after each
task (learning rate 1/2, uniform prior). Share only the distribution vector
every eight tasks. In addition measure every task and never. Receivers use
their own up-to-date distribution and the most recent allowed peer snapshot.
No current labels, raw activations or task ids in the communication payload.

Each receiver updates a second exponential distribution over experts (one
self and seven peers) using the receiver's own label loss of each distribution,
including any staleness. No source identity hint. Compare self-only, uniform
pooled distribution, all peers learned, top two by history and best fixed
candidate in hindsight. Include raw as a reference. Break top-two ties with self
first then stream order. Account for omitted mass and compare to the exp-concave
bounds against peers and local candidates. Examine where links concentrate
by the end and how often they change. Shortlist sparsity here refers to peer
vectors; scoring all 12 local graph variants has a separate cost.

Primary comparison is the learned all-peer mixture with eight-task sync against
self and uniform. Require lower task Brier loss on both sources than both
controls, with strictly negative paired 95% whole-task bootstrap intervals
and no lower task accuracy than self on either source. Also give the dropout
and tie cases, packet sizes excluding framing, and a cold replay without access
to any peer. No new holdout, differential privacy, reward, deployment, universal
benefit or causal claim. Numeric emulation alone is not a live distributed trial.
