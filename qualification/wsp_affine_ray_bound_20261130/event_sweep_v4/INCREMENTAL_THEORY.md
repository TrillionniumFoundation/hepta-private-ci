# Incremental replay of the original ordered upper DP

The complete initial value array is a premise supplied by the caller. It must
already be authenticated as the original `ordered_dp.upper` result for this same
graph, allowed-action mask and floating environment. This kernel validates graph
structure and values but does not repeat that initial full DP or create source
authority from a caller-supplied array.

## Inputs and API

`Engine(graph, allowed, parent_values, work, budget)` validates the complete
topological permutation, initial index, six-action masks, finite binary64
terminal/fee/probability/value words, strictly forward edges and nonnegative
probabilities. It supports at most 20,000 states and 200,000 stored edges. These
are general structural limits, not assertions that an arbitrary caller graph
belongs to the original Renewal source family. Probability rows need not sum
to one for this replay lemma. The same source must supply legal actions.

Use ordinary Python bool rows and float values; NumPy callers must explicitly
convert their already authenticated arrays with `.tolist()`. The constructor
copies every arithmetic-relevant graph field into private immutable tuples and
a mapping proxy. Semantic state bodies are unused by the DP and are not attested.
The original terminal/edge order and every float word, including signed zero,
are preserved. No operation in `ordered_dp.action_value` is changed.

`apply([(node, new_bool6), ...])` accepts simultaneous complete mask replacements.
Actions can be added or removed as adjacent alpha cells change. Duplicate nodes,
empty masks, illegal actions and invalid indices are rejected before mutation.
All validated masks are replaced before any arithmetic is evaluated.

The result reports actual mask changes, `value_changes` as
`(node, old_little_endian_f64_hex, new_little_endian_f64_hex)`, touched and
recomputed counts, and the initial value word. There is no stored policy array:
a change in the maximizing action alone has no downstream effect when the value
word remains identical. Read-only `initial_value()`, `initial_word()`,
`snapshot_values()` and `snapshot_allowed()` require a valid complete state.

## Queue and predecessor construction

For every legal continuation action, every edge with nonzero probability adds
its source to the target's predecessor set. This includes actions that are not
currently selected, currently allowed, or currently maximizing. Duplicate
edges and different actions sharing a predecessor are deduplicated only for
queue scheduling; their original ordered arithmetic terms are never removed.
Zero probabilities, including -0, are skipped exactly as in the original fold.

Initially enqueue every node whose mask actually changed. Use a priority queue
ordered by decreasing position in `graph.order`, not by state id. Recompute a
node with the unchanged original `action_value` function and the unchanged
`max((value, -action))` rule. If and only if its full binary64 word changes,
enqueue every indexed predecessor. Compare bytes, not Python numeric equality:
an observed -0 to +0 change must trigger predecessor evaluation.

## Correctness and at-most-once evaluation

Let the old complete DP array be correct. Nodes outside the backward dependency
closure of changed masks retain the same mask and successor words, so their
ordered result is identical. Every initially enqueued successor has higher
topological rank than its predecessors. Newly enqueued nodes are also strict
predecessors of the node that produced them, hence have lower rank. When a node
is removed from the maximum-rank queue, all changed successors that could alter
its result have already reached their final new values. Its own allowed mask is
already final. Replaying the same ordered operations therefore gives exactly
the word that a complete reverse-order DP would compute.

If that word equals the old word, no predecessor receives a changed arithmetic
input through this node. Otherwise every predecessor that could use the word is
scheduled. Continuing in reverse order proves by induction that all retained
or recomputed words equal the complete new DP. No future event can require an
already processed node again, because all scheduling moves to lower ranks.
The implementation refuses if that invariant is violated rather than silently
skipping work. Each affected node is recomputed at most once per apply.

This argument is bitwise replay, not an assumption of monotone masks, monotone
scores, or monotone value changes. Fixed arithmetic/environment and the correct
baseline remain premises. No all-state nonnegative-advantage condition is added.

## Failure, cost and consumer responsibilities

Input-validation failure leaves the prior engine state intact. Once masks begin
to change, any budget or arithmetic exception permanently invalidates the
engine. `last_attempt` retains all actual mask replacements, completed value-word
deltas and work counts up to that point; the caller must persist this prefix and
stop. An invalid engine cannot return a new initial value or accept another
update. It never converts a partial update into a certified upper bound and
does not silently retry or roll back unrecorded work.

Queue scheduling, validation and original arithmetic counters are added to the
caller-owned work ledger. All calls use the caller's cooperative budget, and
the original fold checks finite intermediate values. There is no new hard
process limit or owner qualification. The consumer must authenticate old
mask/value arrays, complete delta journals and all 32 world initial words,
compose the retained alpha cover, and apply its separately frozen whole-owner
budgets. This kernel reads no model, hidden cache, original graph file or random
source and produces no head candidate or fresh-world result.

## Four manufactured controls

1. Add and remove terminal choices through a chain; verify propagation and that
   a maximizing-action change with the same value word stops propagation.
2. Apply an ancestor and descendant mask together on a diamond with nontrivial
   state order, duplicate edges and a previously dormant maximizing action;
   compare all value words and ensure each node is processed once.
3. Change -0 to +0, requiring a positive-probability predecessor re-evaluation;
   verify that an otherwise identical -0-probability edge does not propagate.
4. Reject invalid topologies, negative probabilities and masks before mutation;
   inject a budget failure after one completed value change and verify retained
   prefix, permanent invalidation and refusal to return a partial result.

All reference values use the unchanged original full ordered DP on public
manufactured graphs. Their nonzero DP arithmetic is counted separately from
the zero original-model/hidden/head/DP workload. These controls do not qualify
an original graph, source, runtime owner or scientific conclusion.
