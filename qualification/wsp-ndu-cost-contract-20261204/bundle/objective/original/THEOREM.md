# Objective comparison and finite augmented-state obstruction

For a finite acyclic graph, each environment realization admitted by the
probability enclosures gives Q*(s,c,a) = E[V*(s',c+fee)] for a continuation and
the stated terminal utility for a terminal action. V* is the maximum over legal
actions. Exact rational interval expectation and componentwise maximum enclose
Q* and V* by backward induction. They need not describe a single environment
attaining every bound; strict cross-action separation nevertheless proves the
same unique maximizing action for every admitted realization.

For the linear objective, V*(s,c) = V*(s,0) - c/2^32. The legal action set and
transition law do not depend on c, so all action differences are invariant to
already incurred cost. Under clipping at -1 this translation law generally
fails. Using exactly the same Q32 fee law in both comparisons isolates clipping
from changes to fee representation, graph, decoder or probability law.

Suppose the same native row i has two augmented costs c1,c2, with different
strictly certified optimal actions a1,a2 and gaps g1,g2. Any deterministic
policy assigning only one action to row i must choose a nonoptimal action at
at least one of those contexts. Its local regret relative to the augmented
optimal policy is at least min(g1,g2) at one of the two contexts. Its downstream
policy cannot exceed the optimal continuation value. This excludes uniform
optimality over that two-context domain; it says nothing about average root
return, retention relative to a baseline, or a policy that receives c.

The original neural input contains path charges. The current fixed native graph
stores one score vector per full native State, whereas this qualification gate
varies an additional objective-cost argument without another model forward.
Conflicts in the broader all-state-zero closure must not be relabeled as a
missing charge feature in the actual checkpoint. A root-reachable conflict is
reported independently, together with exact Q32 cost and native F64 charge.

Root upper-support traversal is a conservative superset and is not an
existence proof for a jointly admissible positive-probability path. A path
whose edge lower bounds are all positive has positive probability under every
admitted law when that path's legal actions are taken. Two certified paths may
require different policies; their existence alone is not a claim that one
policy or one realized episode visits both contexts.
