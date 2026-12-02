# COOL-MC: exhaustive registered-subset ablation and a five-word repair

## Completed result

The continuation completed all 64 predeclared subsets of six second-layer column-14 edits. Exactly masks 31 and 63 meet all four registered properties: task completion and reserve-constrained completion under each of the official first-available decoder and the masked-argmax control, together with pointwise noninferiority to the frozen baseline.

Mask 31 changes five F32 words. It is the unique minimum-cardinality successful member of this registered family. This is a complete finite-family result, not a claim of globally minimal neural repair. The scientific source was frozen at commit `381f54319225bf825d28d42db7b5766f07f53290` before the continuation's new native calls.

The five selected edits are in the second linear layer, zero-based rows 2, 6, 7, 8 and 9, column 14. Every edit changes -2 to -1, with exact little-endian F32 words `000000c0 -> 000080bf`. All other parameter bytes, including column 15, remain unchanged. The original model has 1,606 F32 parameters in a 10→32→32→6 ReLU policy.

| Changed words | Registered subsets | Successful subsets |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1 | 6 | 0 |
| 2 | 15 | 0 |
| 3 | 20 | 0 |
| 4 | 15 | 0 |
| 5 | 6 | 1 |
| 6 | 1 | 1 |

The complete truth table satisfies `accepted(mask) iff (mask & 31) == 31`. Within this finite family, all five selected rows are necessary and row 17 is unnecessary for the acceptance conditions. This Boolean reduction is derived from the complete retained table without further model calls or value solves. It does not assert that masks 31 and 63 choose the same action at every state.

The selected patch has exact squared L2 displacement 5; the earlier twelve-word patch has exact squared displacement 12. The smaller patch satisfies the same registered value conditions. No speed advantage follows from a smaller parameter support alone.

## What was verified

The three-job graph contains 16,496 enumerated states. Each of the 64 policies was evaluated under two decoders and two reserve settings, producing 256 exact value solves and 256 independently checked least-fixed-point certificates. Non-goal cycles are present. The checker establishes zero values outside positive-probability goal reachability and verifies exact Bellman residuals; it does not assume an acyclic transition graph.

For selected mask 31, the initial-state completion probability is exactly 1 for all four cases. Relative to the original three-job policy:

| Property | Strictly better states | Equal states | Worse states |
|---|---:|---:|---:|
| Completion, reserve 0 | 2,697 | 13,799 | 0 |
| Reserve-constrained completion, reserve 4 | 2,025 | 14,471 | 0 |

These counts hold under each decoder. The original initial-state values were 0. The selected candidate retains the original two-job behavior: on every relevant non-goal state the edited input feature h14 is zero; goals are absorbing. The six-column-14 edit and the earlier twelve-word edit are compared only on the registered non-goal domain j<3. That domain restriction is part of the claim.

All 64 algebraic tables have a source-derived exact-integer F32 numeric-equivalence proof. Shared integer hidden activations are constructed once for all 16,496 states. The fixed scaled absolute partial-sum bounds are [10,39,30], excluding overflow and establishing exact arithmetic on this finite input domain.

New full native F32 word comparisons were run only for the three missing singletons and the selected candidate: masks 8,16,32,31. There were 65,984 actual native calls, four model constructions and zero output-word mismatches. Native output arrays are retained for all four new masks. The earlier failed task already completed word checks for masks 1,2,4, but did not retain their arrays. Their reuse is explicitly limited to the original frozen source and complete events. Native signed-zero equality is not asserted for unexecuted masks.

The selected checkpoint is 6,424 bytes, SHA256 `85d0c9f6152197bce6488ecddeb52cb2fabf5a65a6da38287723fa50690c28cb`. Applying the inverse restores all 6,424 original bytes, SHA256 `aa17489c4daed12f92bdd54fa6fd4766c9cf1e51cdce8fb4c9c367ce19728e85`. This verifies an isolated artifact edit and inverse; no serving pointer was changed.

## Original interruption and continuation accounting

The first subset task remains recorded as timed out with native exit 124. It completed three singleton word-check passes, then ended before any complete subset value result. Its elapsed supervisor interval was 707.963 seconds. No retained CPU accounting receipt exists for that attempt, so CPU time is unknown.

The first task's native-call interval is [49,488,50,176]. The upper endpoint includes at most 688 unlogged calls that may have run before termination. The continuation was separately named and frozen, reused only the documented completed work, and called the three missing singletons plus the selected candidate. It did not relabel the failed original as successful or silently retry the original task.

Across both segments the cumulative native-call interval is [115,472,116,160], including the possible unlogged prefix. The continuation's own measured costs are:

| Quantity | Measured value |
|---|---:|
| CPU seconds | 79.058009364 |
| Wall seconds | 142.21592127499753 |
| Peak resident bytes | 411,299,840 |
| New native policy calls | 65,984 |
| Shared integer hidden rows | 16,496 |
| Registered subset logit rows | 1,055,744 |
| Algebraic rows including recomputed checks | 1,138,224 |
| Exact subset value solves and certificate checks | 256 each |
| Gradient / optimizer steps | 0 |
| External LLM API calls | 0 |
| Private Hepta Neuron / final evaluation worlds | 0 |

The CPU and wall measurements include imports, one graph reconstruction, retained baseline values, integer activations, algebraic tables, value solves, independent certificate checks, missing native work and runtime pins. They are not the total cost of the wider research project. No training comparator was run in this COOL-MC study, and no direct-edit versus gradient speed claim is made.

The continuation checked the same 135 native files and five additional core files before and after its execution, hashing 584,659,949 bytes including repeated checks. Its later post-check is not misrepresented as the original failed task's missing runtime tail.

## Evidence and independent checks

`RESULT.safe.json` contains the scientific aggregate with private host identifiers removed. `ALL_64_RESULTS.json` is the complete original scientific table, 116,711 bytes, SHA256 `8555583ac4adc77b35b886623c61afd9fba535cda41fa31383a8e38d79330185`. `ABLATION.csv` expands its 256 cases. `FINITE_FAMILY_MINIMALITY.json` records the finite truth-table reduction and its scope. `SELECTED_PATCH.json` records all five exact word replacements; `mask31.json` and `mask63.json` retain the successful cases.

Root independently reread the original native terminal state and log, full continuation result, selected patch, both successful case files and the complete version-bound all-64 table. It recomputed the table hash, accepted-mask list and cardinality histogram before this publication.

The retained private evidence archive is 411,662 bytes, SHA256 `cabd6e89a7b08d291c9781c3a64fc9cf39e578240bb0804fd424582857dbdd20`. Its 108 members contain 27,817,964 uncompressed bytes, including the earlier twelve-word archive, original failed subset prefix and native records, continuation source and native records, all subset value certificates, new native arrays, exact candidate and inverse. The packer reread every member and checked original sources unchanged. The archive contains private host provenance and is not published in this public repository.

This result closes the requested finite-subset ablation and exact repair/inverse verification for this public model. It does not establish that GPT has understood arbitrary raw weight matrices, that five words are globally optimal, that the repair transfers to Hepta Neuron, or that a direct edit beats a compute-matched training procedure. Those require their own model-specific evidence.

## Primary research context

- Dennis Gross, [COOL-MC Weight-Space Programming study, arXiv:2611.11604](https://arxiv.org/abs/2611.11604).
- [LAVA-LAB/COOL-MC](https://github.com/LAVA-LAB/COOL-MC), upstream source and frozen public checkpoint documented in the preceding exact-replay evidence.
- Parent evidence in this repository: `research/wsp/coolmc_exact_replay_20261202/`.
