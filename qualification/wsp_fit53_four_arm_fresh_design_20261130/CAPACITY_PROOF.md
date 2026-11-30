> Historical state-only comparison retained from7dc7b5b9f1511407136a5fd10bba02d5e1058b30. The current DRAFT selects64 worlds using the later RETENTION_BOUND.md; this document's128-world discussion is not the active mapping.

# Structural capacity of the new fit53 four-arm design

This is a pre-entropy arithmetic and source analysis. It neither reads a model nor builds an evaluation graph. The old four fit11/23 batches remain unchanged.

## Source premises

All task and graph definitions below are the complete files at `TrillionniumFoundation/hepta-private-ci@def96748960a30eaf917bd43a368cfddddfd547f`.

| File under tools/hcsn/wsp_20261122_next | Bytes | SHA256 |
| --- | ---: | --- |
| semantic/joint_task.py | 12845 | 51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5 |
| vendor/value_graph.py | 11788 | a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118 |
| semantic/run_head_edit.py | 18348 | fe0681ef732b660db0b195bda21cf9ab40b0d6cd8b7fe0c69ade7b9e67198b6f |
| vendor/own_context.py | 3207 | 0832db7699646a8ff7cf5daff4696972884a82f0ec89c2b29f8d5f435ca5d64a |
| vendor/public_sampling.py | 1301 | ba9a39e0581bbbbae41c4bf4b30b4acd14553c932752afb385851905b4fc2de7 |

The original legal mask depends on tick, remaining READ budget, pending request and broken flag. Every continuation advances tick by exactly one. A READ may start only when there is no pending request, the sensor is unbroken, budget remains, and its completion is at or before tick6. REPAIR is legal only when broken and clears that flag. A due completion has exactly three source branches: failure and the two binary successes. Neither a completion probability of zero nor a repeated full state creates an additional branch. The full graph builder includes all three structural branches even when a probability is zero.

Initial state is tick0, budget3, no pending request and unbroken. The invariant broken implies no pending request follows by induction: the only operation setting broken is a failed due completion, which clears pending first; REPAIR clears broken. STOP and both SUBMIT actions produce terminal values in the current graph node. The graph builder does not add successor nodes for those terminal actions.

## Path-count induction

For each fixed public delay vector in {1,2}^6, count the complete unmerged action/completion tree. At tick t, a multiplicity attached to (remaining READs, pending due tick, broken) counts all histories reaching that aggregate. This is a count, never a probability or an identification of network states.

Each counted history has exactly the same legal continuation actions as every other history with that aggregate, because no omitted history, charge, posterior or neural feature enters the original legal mask. Each action contributes one next history if no completion is due. A due completion contributes one broken history and two separate unbroken histories. Summing these multiplicities is therefore exactly the number of paths at each level, even if the aggregate representation merges histories for counting.

Every full canonical graph state has at least one such path. The original builder only merges equal complete states. Consequently the number of graph states is bounded by the sum of unmerged tree levels. Every graph edge is the image of at least one separate path edge, and the original `outcomes` returns the same one-or-three branches used by the tree. The total number of stored directed branches is at most the unmerged tree's node count minus one.

The exact BigInt enumeration of all64 allowed delay vectors yields maximum levels

`[1,4,14,48,140,348,762]`

for delay vector `[1,1,1,1,1,1]`. Thus every admitted public schedule has at most **1317 graph states and1316 stored edge branches**. This result does not depend on the sampled drives, fees, reliability, prior width or model weights.

The separate controls explicitly retain all unmerged paths for each of the64 vectors and compare every level with the aggregate recurrence. They also verify the maximum, reject malformed delay vectors, and check batch arithmetic. They execute no scientific Bellman or policy DP.

## Batch and whole-study limits

| Worlds per job | Jobs for8192 | State bound/job | Fits312500 | Science CPU / wall sums | Readback CPU / wall sums |
| ---: | ---: | ---: | :---: | ---: | ---: |
| 512 | 16 | 674304 | No | 7680 /8640 | 3840 /4800 |
| 256 | 32 | 337152 | No | 15360 /17280 | 7680 /9600 |
| 128 | 64 | 168576 | Yes | 30720 /34560 | 15360 /19200 |
| 64 | 128 | 84288 | Yes | 61440 /69120 | 30720 /38400 |

All costs in the table are seconds of predeclared maxima, not measured completion times. Each additional job repeats source/environment preparation, owner startup, full collection and custody. Provider queue/allocation, transport and release remain separately charged. At128 the additive science-plus-readback wall ceiling is53,760 seconds; at64 it is107,520 seconds, before those external stages. No20-hour end-to-end claim follows.

The new design tentatively chooses128, pending physical qualification. It explicitly changes only its own previously proposed aggregate state ceiling from5,000,000 to **10,788,864=8192×1317**. Each job keeps the312,500-state cap. The four old512-world programs, their draws and their budgets are unaffected.

## Bytes already determined from dimensions

The following are uncompressed component upper bounds for1317 states. They exclude other graph structure, descriptors, reports, exact certificates and repeated checkpoints. They are not a total frame bound.

| Component | Formula | Bytes |
| --- | --- | ---: |
| X85 and H49 | 1317×(85+49)×8 | 1411824 |
| Four arms, seven complete arrays | 1317×4×(6 score+4 logit+1 belief+1 action+1 value+1 occupancy+1 gap)×8 | 632160 |
| Original build's five numeric arrays | 1317×(6 boolean masks+8 posterior+48 terminal+48 Qstar+8 optimum) | 155406 |
| Same five arrays as normalized tagged JSON | at most434×1317+5 | 571583 |
| Component subtotal | | 2770973 |

The tagged-JSON bound uses the unchanged journal's27-byte encoding of a binary64 scalar, lists with commas/brackets, and at most five characters for a boolean. The original ndarray buffers preserve all words; no placeholder array, reconstruction or compression result is substituted for actual arrays.

This subtotal alone uses about338.25MiB across128 worlds. The remaining graph keys and state records occur in both the original build return and normalized graph, and CURRENT repeats checkpoint metadata. Compression can reduce them substantially, but that is not a rigorous448MiB total bound. No assumed compression ratio is used to approve128.

The actual prior three-arm,437-state measurement is `CAPACITY.json` at commit2393760eb754deeed1926ce354db6a4798c53e7d, bytes10111, SHA2561f3521183cd66149418c76256063f26de49eb35d19e610694937b3a782e4a286. It observed CURRENT1753412 bytes, frame314171 bytes and body0.166577349CPU seconds. It reused the graph, ran one semantic-input and hidden reconstruction, three heads and policy DPs, and two exact certificates. It did not measure a fresh graph build, a fourth arm, every public structure, or a full batch. Linear extrapolation of this one observation is not a measured upper bound.

## Remaining pre-entropy work

A new four-arm executable must keep all seven specified arrays, preserve failure prefixes and expose their complete byte counts. The exact checkpoint/source schemas must then supply a per-section size bound and a manufactured public maximal-structure physical retention measurement; any old GEN byte survey must be separately labeled read-only historical data. A measured CPU observation must report graph construction, semantic features, H, all four heads, F64 policy DPs, exact certificates, append/fsync, final verification and setup separately. Without that work, neither128 nor64 has complete qualification.

The448MiB group,64MiB group-file,32MiB CURRENT,488MiB declared science,512MiB provider-output and640MiB science-workspace limits remain unchanged. Fixed-cap refusal retains its original completed prefix; it does not authorize a new draw or retry. Source authentication, numeric qualification, resource admission and all original owner/fetch checks remain necessary.

## Evidence and execution scope

`CAPACITY_ARITHMETIC.json` binds the exact two module contents used in the isolated V8 cell. The only loader change removes ES module import/export declarations; arithmetic is unchanged. That cell's wall observation is recorded, and process CPU is explicitly unavailable. The earlier inline Python count remains a prior unpersisted arithmetic observation; this new source/record does not pretend to reconstruct its missing full stdout or CPU.

This source creates no authority for a model, provider, new world or inference. The design remains DRAFT with zero new entropy.
