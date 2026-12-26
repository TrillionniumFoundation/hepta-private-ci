# Keeping the same first eligible proposal

## Dirty check

For slot k with endpoints a,b and high quote d, the old local
frontier depends only on k,d, the legs departing a and the legs
arriving b. A local ingress list is append-only within the date.
Thus if d and both lengths stay fixed, the corresponding list of
historically eligible candidates is unchanged. Dirty testing occurs
at each publication. An insertion that changes only the maximum
direct price is also covered by the d field. Known submissions,
the local complete price and public alternatives may still change.
These filters must be checked again on every lookup.

Within a slot every candidate has the same direct upper price.
Order the cached rows by the exact old rational price ratio and
lexicographic row. For each slot passing the new complete and public
filters, take its first row that was not already submitted. The
global minimum over these rows is the earliest eligible row in the
full old ordering. Erase all dirty entries at date rollover. This
argument does not apply to a mutable list with replacements or
cancellations at unchanged length.

## Historical feasibility

Store candidate complementary first legs by arrival time t and
second legs by negated departure time -t. Use separate keys for
side, two airports and profile. A new second leg starting at s
can be completed by an old first leg with t at most s-2700. A
new first leg arriving at s needs an old second leg with -t at
most -s-2700. Both are inclusive upper-bound queries. After sorting
by time and total price, retain only strict improvements to the
minimum. For all upper bounds the prefix answers are unchanged.
Pruned rows can never improve after adding another date. Discarding
amounts at least 65536 also preserves the strict test p+amount<d,
since p is nonnegative and all publishable d are below 65536.

Consider two candidate rows of the same side, connection and slot.
The easier row has an earlier arrival or later departure and a weakly
lower price. Every historical complement of the harder row also
completes the easier one strictly under d. If a feasible candidate
was dominated before screening, a feasible dominator remains after
screening. Conversely a frontier row cannot become dominated by
removing competitors. Hence the feasible frontier is identical
whether screening precedes or follows dominance pruning. Both
methods apply the old representability filter to the surviving rows.
Current offers, answers, eligibility and incoming corrections retain
the original precision. In particular equality to the high quote
is not a valid historical complement.

## Bounds and charges

For K direct slots, let L_k be the sum of the lengths of the two
local adjacency lists of k and F_k its eligible frontier length.
Dirty lookup scans K keys. A changed slot can require O(L_k log
(1+L_k)) work for sorting, plus historical screening, and computing
the best remaining point can take O(F_k) even with a warm cache.
The sparse method checks a candidate against a historical staircase
of length H with O(log(1+H)) comparisons. Merging a date sorts the
union of the retained and new rows per key. If every timestamp is a
strict improvement no point can be removed. The sparse index can
retain two records per available profile of every leg. Distinct
slots can also reuse the same physical leg in different candidate
lists.

Memory metrics report counts, not Python heap bytes. Peak keys and
rows are per active endpoint and date, and peak history is the
maximum of a cell's cumulative raw legs or its retained time-price
records. Raw history in the full and dirty variants also has a
previous-date index and a memo map. Its memo misses evaluate all
three old diagnostics. The sparse variant computes only the needed
past condition. A CPU difference may reflect this avoided work as
well as pruning. Each method builds its own local state, runs all
eight endpoints sequentially, recomputes responses and pays for
history extension at each close. Routing and real price serialization
are timed separately. The last date is closed in all methods. Data
preparation and the verifier's equality checks do not contribute
free features to the measured algorithms.

If every publication appends a relevant new leg to every slot and
no old complement exists, the dirty method cannot reuse a single
slot and may spend more than the reference. A sparse calendar in
which every candidate has a feasible continuation does no pruning
and adds indexing cost. No worst-case speedup follows from equality
of policies.
