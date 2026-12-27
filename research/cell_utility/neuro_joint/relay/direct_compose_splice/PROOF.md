# Exact certificate conditional on the accepted-action alphabet

An eligible candidate's originally submitted path includes the writes
recorded in order with a matching response. Its retained replay must
agree with the archived state bit. For each source discard every
write with either a recorded or a reproduced error. Let its remaining
ordered sequence be s(i). A symbol is the entire call name and sorted
JSON argument map, including list order and repeated items. The budget
B is the largest submitted write count of any of the three complete
episodes. The candidate length is at most B. The hidden target is used
only by this offline certificate. The task's stored gold arguments
supply no candidate symbols.

The four languages are prefix-closed. Prune is a subsequence of one
s(i). Reorder has a multiset contained in one s(i). Weave interleaves
subsequences while respecting each source's order. Pool is contained
in the sum of the three multisets. Prune is contained in reorder and
weave, and both are contained in pool. Reorder and weave need not be
nested. For streams (a,b) and (c), words (b,a) and (a,c) distinguish
the two. Any accepted weave or pool witness without a reorder witness
therefore requires more than one of the observed sources within this
successful-action model. It may just repeat an identical operation
observed at different sources. Report whether the first shortest
witness contains duplicate symbols and whether one multiplicity
exceeds that of every single source.

To recognize weave, keep a set of next unused cursors, one per source.
Initially they are all zero. For each cursor and source choose the
first matching unused occurrence. Later occurrences leave a subset
of the possible suffixes. Retain the componentwise minimal resulting
vectors. Every discarded vector has a retained predecessor with at
least the same available suffixes, so the transition is exact by
induction. A vector with at most one positive coordinate also witnesses
prune. A componentwise smaller vector preserves this property. For
reorder and pool use direct multiplicity checks. Exhaustive tests
assign occurrence indices without this cursor compression.

Start from the fixed simulated database. Traverse feasible pooled
words breadth first. Every nonempty word has one prefix and append
step. Reject a word as soon as a call raises. This excludes all
extensions because the full new execution must be error free. Cache
up to 256 prefix states using joint copies of touched records.
Cache eviction can require executing additional simulator calls.
Count every call including repeated ones separately from distinct
candidate words, and omit cache lookups from the call count. The
first hit for a mode has minimum length. Pruning a branch incapable
of further reaching any undecided mode is valid by prefix closure.
When the 16384-word limit binds, upper bounds for remaining unknown
cases add their count to confirmed gains. For a strict gain over an
unsolved control this counts neither as a confirmed gain nor loss
until both decisions are known.

The report counts incremental gains only when no original full
state succeeds. If there is already a correct state, its unchanged
trajectory is an available fallback even if an exception occurred
on the way. Each state gain is evaluated again under the relaxed
pooled-fact condition from direct_compose_parts. This condition is
common to all four modes. A synthetic response consistent with a
recomposed state is not guaranteed. A zero-length solution represents
the unchanged initial database. Preparation costs include all twelve
source paths per eligible task once, then each compared triple is
charged three full episodes. Solver work is separate from candidate
length, and none of these counts includes an LLM call or real action.
