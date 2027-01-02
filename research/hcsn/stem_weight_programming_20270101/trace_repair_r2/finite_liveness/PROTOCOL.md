# Finite liveness reference: frozen protocol
Base semantic source: hepta-private-ci ff7a0dc462821bdfc168728f29168cc189846fab.
The local executor became offline; the attempted /tmp Python files were not written.
This independent JavaScript reference runs in the available functions V8 isolate.
It does not claim Python/native/application execution or mutate parent/candidate weights.

## Inputs and semantics
Use exactly the already frozen parent, candidate and external contract bytes.
Do not use independent holdout results to choose weights or graph predicates.
State bit order: armed,pending,done,failed; event/output orders follow the fixed policy.
Code state = sum(bit[i]*2^i). Product node = parent_code*16+child_code.
The independent interpreter reads integer matrices only, not authored rule text.
Canonical guard bias equals minus the count of positive state literals.
Thus affine guard >=1 iff its event matches and every positive/negative literal holds:
score = event_match - missing_positive_count - violated_negative_count.
The first matching guard wins. Update +1 sets, -1 clears, 0 holds; output reads that column.
All calculations are bounded exact binary/integer operations in JavaScript Number.

## Finite questions, fixed before execution
Enumerate both complete 16x9 transition tables. Compare full steps at equal states.
Construct individual reachable graphs and the same-event synchronous product graph.
Use BFS to retain the shortest first full-step divergence and first output divergence.
Also retain a shortest later output difference where both local inputs are protected.
Explore the child's closure after its declared edit transition.
Check terminal predicate absorption on all 16 states, full control-state stationarity
only on reachable terminals, and absence of new ACT outputs at any terminal.
Do not equate these three properties.
Use SCCs and reachable prefix/cycle witnesses to decide bare-program nontermination
under arbitrary event words. Retain nonterminal cycles and action-containing cycles.
A counterexample in this raw event alphabet is not an executable Session permission.

## Equivalence induction
If initial states agree and every equal-state transition outside D agrees, then every
event word whose parent trajectory avoids D has equal parent/child states and outputs.
Base case is equal initial states. At each step the common input lies outside D,
so next state/output agree. Induction gives every finite prefix and hence trace equality.
The first divergence, if any, must therefore occur at a common-state input in D.
After this step states may differ. Protection at equal inputs no longer implies equality.

## Session abstraction relation, written before execution
For the fixed real Session map alpha(owner)=(program_state, attempts, pending_present).
A fresh constructor executes start once, then attempts=0 and pending=None.
Successful observe with pending or stale age calls tick; otherwise select gives exactly
candidate/missing/ambiguous. Candidate with attempts>=max_attempts becomes cancel.
Only a successful eligible sole ACT output creates a proposal and increases attempts.
Point/validation failure occurs before publication. Other observations retain attempts.
Only feedback bound to the exact pending proposal may call verified/no_effect/uncertain.
These three typed outcomes remain distinct; unknown feedback is never made no_effect.
Successful feedback clears pending and retains attempts. Revalidation changes only time.
Rejected calls leave alpha unchanged; metadata-only/rejected self-loops issue no proposal.
The abstraction forgets frames, timestamps, UUID, truth and authority, so it overapproximates
accepted calls. Its edges do not establish concrete executability or feedback truth.
Clock/revision/pending checks remain in the unchanged real Session.

Analyze all supported max_attempts=1..8. Verify bounds, monotonic attempts, pending-bit
consistency and no action edge in any reachable SCC. Rank max_attempts-attempts strictly
decreases on proposal creation and never increases, proving at most max_attempts proposals
per fresh Session. This does not prove automatic termination or success.
Budget cancel occurs only when a new eligible candidate observation arrives without pending.
Missing/ambiguous/stale observations or missing feedback need not supply that progress.
Nonterminal lassos of the overapproximation mean termination is not established by it;
they are not automatically concrete physical-time counterexamples.

## Freeze, controls and reporting
Freeze source/protocol/input identities before running candidate transition evaluation.
First run synthetic graph controls and known SHA-256 vectors. Preserve any failure.
Then run one fixed finite analysis; retain all reachable graphs, full transition tables,
negative properties and shortest witnesses. No threshold adjustment or weight selection.
Counters mean reference semantic evaluations, not independent tasks.
The local archive for previous repair evidence remains separate.
