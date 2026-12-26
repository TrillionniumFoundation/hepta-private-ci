# Losslessly encode binary history moments before switching a root

Use the same 12 public streams and 48 prefixes. The previous full
model, schedules and utility outcomes are known. Keep 17 history
columns including the intercept, the same labels, the same 144-byte
lexical summary and a four-byte owner credit in place of the redundant
row count. Compare all eight owners on both fresh and cumulative
moments. No changed model or new target evaluation.

## Formats

1. Existing compact choice of raw or deflated 16-bit integer moments.
2. Exact mixed-radix counts. Encode the marginal counts of all 16
   binary features and the label, then each unordered intersection
   using the feasible interval given the marginals.
3. Tighten each interval using the earlier common neighbors in
   descending order of marginal uncertainty, tying by feature index.
   Given two intersections with a previously completed variable,
   condition on its two values and combine the bounds.
4. Also use public feature implications and nested action thresholds
   as deterministic constraints on pair counts. Check these against
   the integer source. Keep an explicit generic fallback.
5. Primary. Try the above encodings and send the shortest complete
   valid frame, breaking ties in this order. Use a distinct opcode for
   each count encoding in the same header. Pay the encoder cost of
   considering all choices.

Specify the mixed-radix order, exact reconstruction and worst-case size.
Check synthetic extremal, arbitrary binary and invalid encodings.
Require exact recovery of the entire original 170-word integer
state, row count, credit and lexical direction by a receiver with
no original rows. Verify the pooled history system and old cumulative
model inputs after decoding. Retain actual complete frame sizes and
choice counts without publishing rows, labels or predictions.

## Measurement

Send complete frames on local AF_UNIX socket pairs. Time individual
encode, transport and decode, including host checks, using both wall
and process CPU clocks. One warmup and three measured trials in cyclic
method order. Repeat the full program independently and compare the
non-clock outputs. Report adverse frame counts, aggregate totals and
the serial transfer-rate threshold at which saved bytes offset any
extra codec cost under a constant per-frame latency model. Keep
common lexical work, local price recomputation and setup separate.

Calculate whether changed cumulative lengths and short bids can recover
the [63-byte role notification](../direct_rotate/PLAN.md) for each
full prefix. Retain the client, mixed incremental and prior cumulative
reference bills. Compare every fixed assignment and the conservative
common schedule using the same credit and seven-terminal receipt rules.
If a hypothetical full schedule fails, report the first miss and
withhold later schedule and prediction claims. This is a transport
and feasibility comparison with honest declared credits. No new
operating-system star, production link or training utility claim.
Bind source before measuring the archive.
