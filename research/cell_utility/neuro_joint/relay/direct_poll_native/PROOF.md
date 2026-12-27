# One step of a three-way online circuit

Consider observed counts c, successes s and the number p of still
eligible pending reports for one teacher. Reports cannot return for a
second time within one dispatch. Exclude unreturned items at a teacher
already queried in that dispatch by setting its p to zero. With prior
a/132 and unit pseudocount, a reply returning k items including z wins
gives score (a/132+s+z)/(1+c+k). The smallest possible score is
attained at k=p,z=0 and the largest at k=z=p, since the existing score
lies strictly between zero and one. This uses only 0<=s<=c and
0<a<132. The resulting interval encloses every feasible readiness
pattern. Correlations could narrow the feasible set. No independence
is required for the enclosure.

After cancelling 132, use lower numerator a+132s, upper numerator
a+132(s+p), and denominator 1+c+p. An assignment in slot i is safe
when its lower endpoint wins against every other upper endpoint with
ties going to the smaller index. If this check fails for all slots,
query an eligible teacher with highest upper endpoint under the same
tie rule. There is at least one such teacher, since if all p are zero
every interval is a point and one teacher necessarily wins. Thus the
last default query branch in both implementations is exhaustive.
Responses can be empty. In that case p still becomes zero until the
next dispatch. Counts from returned answers are incorporated before
the next call. At most three queries precede an assignment.

For example scores (6/11+2)/3 and (17/33+19)/23 both equal 28/33.
If the second score has a pending success as its upper endpoint and
the first is fixed, slot zero already wins. Reversing the roles
requires a query. Both upper endpoints can also tie while both slots
are pending. Unit tests exercise all these cases.

Validate the entire call before storing any output. Shape errors
return 100 and invalid counts return 101. Up to 4096 rows each use
nine input bytes in c,s,p order for each teacher, with a single output
byte from 0 to 2 for assignments and 3 to 5 for polls. Even before
validation the sum of three c+p fits in 1530. After validation the
largest cross product is at most (75+132*68)*69 = 624519, well within
32 bits. Inputs and outputs use disjoint owned buffers, with stable
contents during the call. The native loop driver splits prevalidated
data across calls. Atomic rejection applies per call only.

For the linked replay, use one tape per interval of each original local
controller plus its permanent-loss tape. The paired intervals used for
messaging merely repeat local prefixes. Validate both paired summary
roots in each shard, and compare each reconstructed input with the
exact rational rule and its previously recorded operation. There is no
teacher choice on an external budget guard. Neither drain accounting
nor retirement optimization is part of a kernel call.

Timing uses seven alternating trials per group, with the opposite
initial order on the second complete run. The direct foreign path
precomputes argument tuples and includes Python loop overhead. The C
driver uses a common function pointer loop over the same storage.
An empty kernel checks only pointer presence and shape. The direct
C kernel can short circuit comparisons. HIA selects on boolean values
and has a compiler-generated foreign wrapper. Equal semantics do not
mean equal machine instructions. CPU readings are for the Python
process, excluding external compiler and linker subprocesses. Gross
wall clocks include those waits. These trials quantify this specific
runtime and implementation, on repeated inputs with warm caches.
