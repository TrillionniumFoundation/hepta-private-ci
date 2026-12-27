# Does agreement between simulated business states help choose one teacher?

Study the same six previously inspected τ² archives and split. For
each common task and trial compare the three complete simulated
teacher trajectories. Observe only teacher slot, number of submitted
writes, recorded and replayed error flags, number of final changed
records and pairwise equality of simulated final databases. Charge
the three trajectories and write replays to every matched-budget
policy. The selected answer and state must come from the same single
trajectory. No cross-trajectory action, payment or text changes, and
no real execution. Selecting among counterfactual conversations is
only a retrospective simulation. The three user messages usually
differ. This is not a deployable pre-call choice on one live session.

Separate the all-task archive-score study from the state-confirmed
subset. Never exclude a held task on the basis of target state when
choosing an action. Precompute only the simulated candidate states,
without consulting targets. Under the public simulator the observed
features can be available only after completing each candidate.
Do not use task identifiers, trial order, seeds, text, action contents,
required facts, expected states or reward fields as model inputs.
Train on the first two thirds of sorted task hashes independently
within each domain using archive rewards. Freeze learned parameters,
test decisions and preprocessing hashes before held scoring.
Retain all four paired trials, aggregate by independent task key
and avoid treating trials or teachers as independent samples.

Compare the following fixed rules and learners. Rank teachers by
training success count, tie break GPT then Claude then o4. Always
choose the leader, avoid errored paths then use the prior order, choose
the state with largest agreement count then use the same prior, and
combine both in that order. Compare a shared linear score on local
features alone with its extension by pairwise equality and an
equal-width placebo that groups by parity of submitted write count.
Use scalar regularized least squares, one row per candidate and a
fixed unit ridge on every dimension. No held hyperparameter search.
Fit by normal equations and by gradient descent on the identical
quadratic until close to the optimum or a fixed iteration limit.
Expose all differences including ties, operation counts and the
cost of replay. Measure deployment quality by complete-trajectory
reward, tied decisions, Brier loss for predicted success clipped to
[0,1], gain versus all fixed baselines and local-only learner,
per-task paired wins/losses, same-opening subgroup and all-three
failure. Compare a best-of-three label oracle as an upper limit.

Do not assume equality is free. Count a three-bit equivalence code
for already co-located states, compare actual bytes for transmitting
the full canonical sparse deltas in a trusted star and fixed-size
digest comparison as an approximate transport proxy. Count frame
headers and route replies separately. No network service or privacy
guarantee. Do not publish any serialized state or identifiers.

Exact prospective choices follow. Local columns are three teacher
indicators, observed and replayed error flags, count of submissions and
changed rows each in categories 0, 1, 2 and 3 or more. Extra edge
columns are the two indicators for equality with one or both other
candidates, and the same indicators multiplied by each teacher
indicator. The combined rule sorts first by no errors, then by
agreement count, then by the training prior. Use exact rational normal
equations for final decisions. Report gradient descent at a fixed
step inverse to Gram trace, stopping at max absolute residual 1e-10
or 250000 iterations. Rank by raw score with training-prior ties.
Report approximate gradient ties within 1e-8 and all changed decisions.
The proposer with no information about the current candidate can also
call just the prior leader. Report that one-trajectory budget separately
from all matched three-trajectory comparisons. Count the extra two
candidate trajectories per group in break-even calculations.

Only trusted in-memory framing is assessed. Assume the three sender
slots and group sequence already synchronized. Each sender contributes
three metadata bytes, plus zero bytes for local, a 32-byte digest for
approximate equality or a four-byte length and the full sparse state
for exact comparison. Send one reply byte to each. Validate decoded
equality on every group. The cost comparison ignores protocol setup,
parallel waiting, confirmation, compute pricing and network overhead.
Do not extrapolate it to distributed deployment. This entire decision
task is defined only in a local simulator with no external execution.
