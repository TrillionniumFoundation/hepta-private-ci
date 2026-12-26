# Exact clock sensitivity for a prefix of the earliest candidate starts

For request e and teacher i let s(e,i) be the recorded start, and
let teacher i have constant offset d_i. The release is the minimum
adjusted start over teachers. Sort by release then the frozen
(task digest, trial) order. No outcome enters this computation.

Suppose the fifth release has key p and time H. Teacher i now admits
a prefix of its own recorded order up to the lexicographic cutoff
(H-d_i,p). A request belongs to the first five exactly when it is
in at least one of these prefixes. Each length is at most five, so
enumerating 216 triples and testing the size of each union is sufficient.
For each surviving union try every member as p.

Write x_i=H-d_i. If the pivot appears in a prefix it must be last
there, at exactly x_i. Admission strictly earlier would place it
before H. Such a prefix fixes x_i to the recorded start of p.
If p is absent, the lower bound on x_i is the time of the last
included item, closed precisely if that item's key precedes p.
The upper bound is the next excluded time, closed precisely if
the excluded key follows p. An empty prefix has no lower bound.
Reject incompatible endpoints. Conversely, satisfying these
constraints assigns exactly this release prefix. The pivot is fixed
in at least one teacher, and no earlier adjusted start of p is possible.

Let A be the largest lower bound and C the smallest upper bound.
The fixed pivot implies A>=C. Any choice of x_i requires a span at
least A-C, so a radius B on each d_i requires 2B>=A-C. To attain
equality intersect every threshold interval with [C,A]. If all
intersections are nonempty, selecting one point in each and taking
H halfway between the greatest and least points realizes the
specified cutoff, with maximum absolute offset at most (A-C)/2.
Otherwise the infimum is open. Expanding both ends of [C,A] by
arbitrarily small positive amounts makes every intersection
nonempty. Integer microsecond endpoints allow an explicit witness
at expansion 1/4 microsecond, before the next distinct integer
span threshold. Multiple prefix representations of the same set
use the least width and prefer an attained boundary.

Every witness is checked by sorting the original minima again.
On binary inputs, all constructed x_i are multiples of 1/8 tick
and their span is at most 1.5 ticks. Subtracting the first offset
changes no ordering. Exhausting the other two relative coordinates
from -12 through 12 in eighths includes all witnesses, as well as
all attained exact boundaries. This independently checks the
small-case reachable families and whether each infimum is open.

Retail pays one switch per task under the fixed o4 fallback since
Claude is the initial leader. If h of its four calls now occur in
the global first five, those h are its own first h. For h=0 the
entry switch remains. For 0<h<4 one switch occurs on return to
the fallback. For h=4 there is no switch. Thus any order realizing
the same first-five set has the same gross successes, switch charge
and archive prices. The airline teacher never changes.

With arbitrary release order every five-element subset can be a
prefix. For each task enumerate all sixteen subsets and count
success differences and avoided switches. Multiply these counting
tables while truncating at five selected calls. This gives exactly
choose(152,5) subsets. Physical release order changes here, so the
switch accounting differs from placing five interventions into an
unchanged chronology. Price extrema follow by selecting the five
smallest or five largest independent cost differences.
