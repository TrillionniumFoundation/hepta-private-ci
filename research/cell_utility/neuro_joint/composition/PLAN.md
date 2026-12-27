# Can learned cells transfer a usable intermediate state?

Run an independent finite synthetic task. No accounts, real tools, new
archives, task text or private data. The objective is execution of a
specified sequence of transitions, including correct intermediate keys,
not action classification or natural-language planning.

## Worlds and supervision

Use 32 paired seeds 2412500 through 2412531. Each world has eight keys
and eight opaque instruction tokens. The simulator separately samples
four distinct permutations of the keys and randomly assigns two aliases
to each. Two permutations have type A and two type B. Training programs
always apply one A token then one B token. The token split, hidden pair
partition and permutations are withheld unless declared as an oracle.
Each training input has an initial key and an ordered pair of tokens.
When enabled, intermediate supervision is the actual first output key.

* For each A token, take 2, 4 or 6 initial keys without replacement.
  Shuffle a balanced multiset of B tokens across those rows so every B
  token occurs equally often. Use independent deterministic substreams.
  The primary size is 4 per token. Include exhaustive A then B training
  as the saturation case. Row selection must not depend on hidden keys.
* Freeze all solutions before constructing evaluation rows. Enumerate
  all eight starts and all token words of length three (4,096 tasks)
  and four (32,768), plus A-B-A and A-B-A-B subsets. No such length
  appears in training. Report complete path and terminal success
  separately, prefix correctness, per-world differences, count of worlds
  better, tied or worse, and worst world. Worlds are paired, not thousands
  of independent users. No tuning on outcomes.

## Matched learners and prior knowledge

All transition learners receive the same eight-key interface, the fact
that a primitive is a permutation, and a repeated-state executor in the
given test order. The interaction graph at execution is specified.
Infer reusable groups from observations, do not describe this as
learning how to plan a program.

1. With intermediate supervision and token order, find the smallest
   partition of the eight tokens whose pooled observations are
   consistent partial bijections. Choose deterministically among optimal
   partitions and complete unused input-output pairs lexicographically.
   This is primary. Report all feasible minima, role count and recovery
   against the hidden partition. No prior on group count or sizes.
2. Supply only the prior that there are four pairs and resolve consistent
   matches, or supply the true semantic groups as an oracle. Compare
   unpooled per-token training with no sharing and a common recurrent
   single Cell with the *same learned grouping*. Compare one additional
   strong single model given the true groups. Charge grouping search,
   stored parameters, routing and head evaluation separately.
3. Remove the training order but keep intermediate keys. Give a strong
   solver the two-stage type constraint (four tokens of each type),
   enumerate compatible orientations of the unordered token pairs and
   solve for the smallest compatible groups. Also evaluate loss of
   execution order by sorting token IDs at inference, holding training
   fixed. Include reset-to-start and a corrupted state handoff.
4. Keep the true groups and order, remove intermediate labels. Solve
   exact training constraints by identifying equal latent keys between
   first-stage input slots and second-stage output slots, then assigning
   latent colors with per-group all-different constraints. Use a fixed
   coordinate convention with no hidden key access. On saturated
   training add 1, 4 and 7 distinct observed intermediate-key anchors
   to align that convention. Prove and verify what is unidentifiable
   without anchors using all eight cyclic relabelings of the bridge.
5. Feed learned predictions, not teacher keys, into the next hop. Use
   native Rust CellHeadV1 replay to score every reachable categorical
   input and compare integer logits exactly. Compare the 4 x width-8
   bank evaluating all heads to one width-32 recurrent head with the
   identical group encoding. Both use 256 action dot-product terms
   per hop, excluding bias and protocol rows. Also account for routing
   only one width-8 head, a single head with a sparse gather and a
   stronger width-64 unpooled single model. Do not infer latency from
   arithmetic counts. No external execution.

Primary questions at four examples per A token: does the learned
partition improve mean length-three path success by at least 5 points
over unpooled, and does it improve by at least 1 point over the
matched recurrent single Cell? Report separately. Include failures,
gaps to the true grouping, and a direct alias-vs-semantic audit. No
claim that success on small permutation composition implies real agent
utility or spontaneous discovery of the interface or call graph.
