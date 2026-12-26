# Independent review: iterative owner history traversal

Reviewer: parallel `paper_audit` agent, 2026-12-11. This is an independent source/semantic review. The behavioral runs and their outputs are owned by the `runtime_audit` agent; this reviewer did not repeat those runs and did not execute a model, remote job, or production deployment.

## Reviewed identities and exact change scope

The original 386-line `local_owner.py` was read in full. Its Git blob SHA-1 is `26f3319d27df6d4afed20307904aece263a1ed78`, matching the frozen plan at source commit `446d13f04462858e0136720574533212edd27e15`, repository `TrillionniumFoundation/hepta-private-ci`, path `qualification/decentralized-cell-learning-20261209-4379/integration_v8/adapter/local_owner.py`.

- Original source SHA-256: `2841ac272c5cac424e5ed491f7e795a2054ebcd6d4b4f247df987efad15c5c71`.
- Candidate source SHA-256: `ecaeba250a55f37046335fefc821dc69b7a07207a59852070c93b499ceb8ec08`.
- Patch SHA-256: `9376afb920c2c3c00a1a9941a7a101d17cc3bb2b6fb458caee1ffce1f657db22`.

The textual diff changes only `Unit._active`. An independent Python AST comparison removes that one function from both modules and confirms every remaining AST node is identical. The schema, callbacks, epoch binding, permanent revocation, immutable facts, exact cut comparison, and transaction commit/rollback code are therefore unchanged.

## Semantic reasoning

For an admissible acyclic history, the recursive predicate is

`active(r) = not withdrawn(r) and not revoked(grant(r)) and all(active(p) for p in ordered_parents(r))`.

The candidate computes the same predicate with an explicit depth-first stack. A frame `(r, parents, index)` has already passed the local input/withdrawal/revocation checks when `parents` is populated. Every parent before `index` has resolved to true. The next parent is inspected in the original stored order. A resolved false parent immediately marks the current node false; later parents are not accessed. When the index reaches the parent count, every parent has resolved true, so the current node is true. A result is installed in `memo` only after a local short-circuit or a completed dependency result.

The following details preserve the original behavior:

1. `_get('input', request)` still occurs before any withdrawal check. A withdrawn source still skips its grant-revocation lookup and all parent lookups. A revoked grant still skips all parents.
2. Parent traversal is ordered. A false first parent prevents a read of a later missing or otherwise inconsistent dependency. The change is not a broad scan of all reachable records.
3. Memo hits have priority over cycle checks. Shared ancestors in a diamond are reused after their first completed traversal; they are not mistaken for active back edges.
4. `visiting` tracks expanded stack frames until they are popped. A just-resolved frame can remain in that set until the next loop iteration, but its `memo` hit is checked first. Therefore this one-iteration bookkeeping does not create a false cycle.
5. `_current` still creates a fresh memo. `cut` still uses one memo only within its existing SQLite transaction. The fix does not introduce a cross-transaction cache that could outlive a withdrawal or revocation.
6. `_active` performs no database writes. Exceptions still reach the unchanged transaction rollback path, preserving previously committed events.

By induction over the admitted DAG, these invariants give the same active result and short-circuit dependency order as the recursive implementation. The explicit stack removes dependence on Python's call-stack depth while retaining memory proportional to the visited history and current traversal depth.

## Cycle handling

Normal `begin` callbacks require every parent to exist, be currently active, and already be sealed before the child input is inserted. Immutable input facts cannot later be rewritten with a back edge. This establishes a DAG for admitted normal histories.

For an inconsistent stored active cycle outside that admission contract, the candidate raises `Inadmissible('cyclic history')`. The old implementation would recurse until failure. This is an explicit fail-closed error, not an expansion of admissible histories. A cycle in a dependency that original short-circuit logic never reaches must remain unread; the new loop preserves that order.

## Original failure and review disposition

The saved original run requested 600 legitimate sealed events with Python 3.12.16 and recursion limit 1000. It committed 496, then raised `RecursionError` while attempting zero-based event index 496. The 496 committed events remained intact. This is the concrete problem addressed by the patch; no adversarial payload or altered recursion limit is needed.

The runtime agent reports passing targeted long-chain, exact DAG/cut/memo comparison, and withdrawal/revocation/rollback controls. It did not rerun the separate original `qualify_owner.py` protocol suite; `EXECUTION_SCOPE.json` records that limit. Following this review, it also added a short-circuit guard on a normal DAG: withdrawal makes the first parent inactive; an observer wrapper raises if the later parent is read. Both implementations returned false without reading that later parent and produced the same memo. Those behavioral results are recorded in the runtime agent's result files, not independently rerun here.

**Disposition: no blocking semantic defect found in the pinned minimal patch.** It addresses call-stack failure in this qualification adapter. It does not by itself establish full-system long-run training, production adoption, arbitrary-scale throughput, or constant-time history checking. Repeated callbacks still start fresh history traversals, so cumulative work across a growing chain can remain quadratic. That cost is outside this minimal correction and should remain explicit in any broader claim.

Machine-readable static review: `/workspace/scratch/edcde2b9bb92/paper_audit/OWNER_CONTINUATION_INDEPENDENT_REVIEW.json`.
