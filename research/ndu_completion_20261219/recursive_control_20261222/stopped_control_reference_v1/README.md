# Stopped recursive-control reference — actual first execution

The frozen source was independently reviewed before its sole V8 entry. All 18 assertions passed across four analytic families. The finite budget case enumerated 81 control paths, of which 50 were feasible; the exact best value is -3/2 and the relaxation gap is 1/2.

The random stopping case uses three exact-rational positive exponential series with geometric upper tails. Both strict rational comparison margins are positive. No random samples or Math.exp oracle were used.

Actual counters: 3,640 rational constructions, 9,225 Euclidean steps, 231 bits as the largest value inspected by bounded(), 3 exponential enclosures. These count the named operations; they are not total machine instructions or a bound on every uninstrumented temporary. The measured entry duration was 4 ms and is not a production performance comparison.

The original result is 3,283 B / SHA-256 ddb5bf417e8e097d12182ca6f0efce871d5b39962885fc6cd84df44f8012d851. Source, original independent designs, peer scope, request, and complete actual output are preserved. No source or expected outcome changed after freezing. No replay, H job, Rust test, HIA execution, model call, or training occurred in this reference.

These examples check explicit hypotheses and counterexamples of the stopped recursive-control proof. They do not establish a general PDE solver or an end-to-end multimodal learning improvement.
