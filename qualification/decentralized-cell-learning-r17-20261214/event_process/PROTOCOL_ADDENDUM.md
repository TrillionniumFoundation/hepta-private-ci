# Pre-execution addendum: information discarded by the event statistic

This addendum is frozen before any check.py execution. The original protocol is
unchanged. Add one exact counterexample to the negative controls, motivated by
symbolic analysis rather than a simulated outcome.

At K=1/4, v=0, compare (q,p)=(1,3/10) and (2/3,9/20). Their independent-task
Bernoulli event probabilities are both 3/10, while conservative retry gains are
+1/20 and -1/20 respectively. Minimal-overlap same-task couplings attain both
gains at constant complete retry cost 1/4. Exact validation must construct those
couplings and verify equality of the entire IID Z-sequence law (equality of its
Bernoulli parameter suffices; enumerate length 6 as a finite sanity check).

The theorem implied by this construction is an observation-model impossibility:
a Z-only procedure cannot consistently distinguish every positive robust gain
from nonpositive gain. The event cap is only a sufficient evidence route. Retain
both role-specific success labels, full costs and provenance for other future
protocols; do not adaptively change the present test after seeing results.
