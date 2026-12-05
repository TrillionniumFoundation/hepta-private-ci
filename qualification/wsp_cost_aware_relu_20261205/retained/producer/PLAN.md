# One fixed TRAIN cost-aware CPWL-to-ReLU construction

This prospective computation follows the parent's fixed choice of the first
lexicographic already exposed cost conflict: TRAIN ordinal 3, native State 6.
There is no selection using a new holdout, no parameter fitting, no gradient,
no native model forward, and no new entropy. Exact Bellman optimization is
performed and will be counted as optimization.

## Fixed inputs and target

The existing 312-state world is `train_fit53_0003`, public SHA-256
`0827af39c2c6c787cc97f5d0ce9081bbdb33551e03103f7ab95c18e99660ba9e`.
Its complete graph digest is
`f4f0e3f1b6b2bee1dd584206184ac555fa8ecc0e1210bc7df11f47adbfc8e03a`.
State 6 has key digest
`0d24fe274b9d64987b8befe3f3c2e55c2c39b504e013489f1daf2601047c0918`.

The retained source pair is the fixed `01.linear.request.json` and
`01.linear.response.json` under
`/home/qian-qi/.local/state/wsp-train64-joint-safe-native-20261205-v1/output/`.
The request is 1,222,471 bytes with SHA-256
`40f8bfe6c75f763310d5822b0677c7538709427b6741131aaf29bf09507e2716`;
the response is 1,448,515 bytes with SHA-256
`f7f441b66a07628ea544b405262fb1d893f28651ff4eb28b7bb6052cac1c84db`.
Complete original request/response identity is checked before extracting
world member 1. Prior NDU native digests, exact fee error, endpoint boxes and
all branch boxes are checked with the unchanged qualified graph parser.

A read-only BFS, with no value computation, already found exactly 62 legal
successor States of State 6. The fixed list and all source identities are
included in PLAN.json. All branches in the graph are included, even if a
particular endpoint bound is zero. No chosen-policy-only reduction is used.

The old finite Bellman certificate `03.certificate.jsonl.gz` is pinned at
82,632 compressed bytes, SHA-256
`ac850237da7e57d9749cf49f4331fd2707ed75320dc8e39e1cc2122d4c4852a1`;
its expanded 523,533 bytes have SHA-256
`d218ac0ea3fc0d6e943300370a9ff0d02c49f1e79a215ad1114f671bfe13610d`.
It is used only for exact parity checks at all its costs whose native state
lies in the new successor closure. In particular, the preexisting witness
costs are 0 and 569083167/2^32, with uniquely optimal first actions WAIT and
SUBMIT0 respectively. No thresholds or algorithm choices are fitted to
these two values.

## Computation fixed before execution

Compile lower and upper Q curves for all legal actions, and lower/upper V,
on the entire continuous domain C in [0,2] for all 62 States. Use the exact
ordering/intersection algorithm in THEOREM.md and `cpwl.py`; all C >= 2 have
the analytic constant -1 tail. Keep endpoint probabilities and branch box
simplexes separate from the old learned model's policy values. Use no
probability midpoint or new physical parameter.

Translate all curves to signed rational ReLU weights. Share hidden units
only when their state and rational knot are exactly equal. The input is an
authenticated one-hot identity over the 62 actual States plus the additional
cost C. The original 85/48/4 network is not changed or run. Report exact
hidden/output/parameter counts and rational bit sizes. Native floating-point
weights, checkpoint compatibility and adoption flags remain false.

Verify continuity, the whole [0,2] partition, legal-successor closure,
monotonicity, slopes within [-1,0], value range [-1,1], Bellman point identities
at every old finite certificate row in scope, and exact ReLU affine identity
on every generated interval. Record the target's complete policy switch
partition, exact optimality-envelope width and all-candidate-action bands at
the two old witness costs. This is a conditional value/representation result,
not a new holdout or a mean/root performance claim for all TRAIN64.

The full 62-state CPWL and sparse rational network are retained. Raw source
graph slices, request/response/implementation identities, original finite
certificate identity, counters, costs and any failure are included. A later
independent checker should validate the envelopes by simplex vertices and
affine inequalities, distinct from the producer's greedy branch ordering.
The producer does not claim that separate check has already occurred.

## One execution and fixed resource caps

Use a fresh owned ROG directory
`/home/qian-qi/.local/state/wsp-cost-aware-cpwl-20261205-v1` and one stable
science key. Standard-library Python only; one CPU, nice 19, cgroup 1 GiB,
no GPU, no dependency installation. Wait for the current Runtime build's
agreed CPU window. Fresh admission requires at least 2 GiB available memory
and 256 MiB free on the actual output filesystem.

Fixed limits: at most 312 input States, exactly 62 successor States, at most
8,192 segments per curve, at most 250,000 generated segments cumulatively,
at most 1,000,000 candidate subintervals, at most 4,096 numerator/denominator
bits for each retained rational, 120 scientific CPU seconds plus 15 cleanup
CPU seconds, 150 scientific wall seconds plus 20 cleanup seconds, outer
supervisor 200 seconds, and 64 MiB for the complete owned scope with 8 MiB
reserved for the final failure/result record. Incomplete or over-budget
construction is inconclusive; no coarsening, dropped branch, retry at a new
state or adaptive increase is allowed.

The plan, source and every pinned input are read before and in finally.
Any late identity/resource failure clears all completion and representation
qualification flags. Existing files and native services remain untouched.
Unknown launch state is reconciled under the same key; it never causes a
second science dispatch.
