# Separable archive upper bounds

Fix one task and a group of candidate episodes. Let D(i) be the
recorded database-match flag, M(i) the subset of required facts
present in assistant messages and U the full list of required fact
indices. Verify the unmerged score equals the product of the
database and communication checks for each trajectory. Check matching
fact inventories including duplicates. The local substring test
lowercases the required string and compares against lowercased
individual assistant outputs with commas removed. A fact found
only in a user or tool message never counts. A match can be a
substring inside a misleading answer. No semantics are inferred.

A single episode succeeds if D(i) and M(i)=U. An oracle treating
the entire database trajectory as one component and the entire
communication as another can succeed if some D(i) holds and some
M(j)=U. A further relaxation lets each fact come from any candidate,
so the condition becomes some D(i) and union_i M(i)=U. Thus coverage
is nested. In the absence of a correct state none of these can help.
With no required facts all three tests collapse to state availability.
Each strict gap is an upper bound on newly attainable successes within
that restricted source class after a complete single-teacher failure.
It is not a bound on regenerated text or recomposed state actions.

This upper bound deliberately permits incompatible transcripts. Matching
the embedded task controls for a simulated benchmark requirement.
Matching first-message strings or the complete customer message list is
stronger but still does not fix hidden state transitions, assistant
timing or tool order. Report these strata separately. Require a nonempty
customer observation to count either text match and a non-null seed for
seed agreement. Empty or absent messages carry no evidence of a prompt
match. The recorded state result is accepted as a component only, with
no implication that state transitions have been independently verified.

Consider every nonempty teacher subset, each at all four same-index
trial pairings, with one observation charge per member. Controls of
the same size enumerate all within-teacher unordered trial combinations.
The twelve-episode case is a separate, more expensive hindsight
diagnostic. The table also includes per-teacher pools of four. Totals
give raw matched cases. Average over retained cases inside each task
and then over represented tasks to avoid treating repeated trials as
independent tasks. Keep excluded counts, coverage and task-level
extrema. No recombination rule is trained or executed online.
