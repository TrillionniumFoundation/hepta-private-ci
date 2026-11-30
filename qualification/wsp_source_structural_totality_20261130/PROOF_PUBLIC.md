# Structural totality of the fixed supplied-law study

## Claim and scope

Fix either admitted parent checkpoint and one of the two frozen public schedule supports. Start at the original task's initial state and expand every legal continuation using the original completion rules. The resulting complete graph is finite, acyclic, and has at most 1,317 nodes before any state deduplication (the simpler four-branch bound is 5,461). All histories used by the physical recurrence are causal. The public world identifier changes artifact identity but does not change the numerical graph, features, scores or policy values.

Together with the separately pinned numerical certificate, model-shape admission and declared binary64/native-unary contract, this establishes that the untruncated prescribed policy and its exact stored-DAG root value are defined for every public schedule in these supports. This is a supplied-checkpoint-law statement. It neither proves market performance nor says every operational run will finish.

The numerical certificate is SHA-256
`8479f0f1ef853797422808230901f83c55ceb278873924a7cc680c9c8b5b1584`;
its checker is
`a8273821e9ac07a8c6094ee3a11f05ce0269bec608ea3de69f33c60f6523a7a4`.
Its premise audit reads 792 transition rows and all 22 actual full models without matrix multiplication or model inference. It bounds total physical mass, observation denominators, sign submasses, edge normalization, charges and network input magnitudes. Those numerical obligations are not consequences of the structural controls below.

This is a mathematical induction over the actual source, supported by deterministic one-step controls and exact source hashes. It is not a proof-assistant certification of Python, NumPy, BLAS, libm, Rust or hardware.

## Immutable source closure

The original causal source manifest is
`3e6b151f79d9517566a9ac6b6095804c8cabbf4ff8e08cc1d7840937bb8d29f6`.

| Source role | SHA-256 |
|---|---|
| joint task | 51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5 |
| legacy public features | d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06 |
| NumPy deployment | c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26 |
| stored-table law | 2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687 |
| original outcomes | fe0681ef732b660db0b195bda21cf9ab40b0d6cd8b7fe0c69ade7b9e67198b6f |
| checked arithmetic | d0922ab0c458d9d382e1f9c851c52731c4a71256870000862dbebf5d38366b24 |
| complete value graph | a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118 |
| selected AST loader | 0832db7699646a8ff7cf5daff4696972884a82f0ec89c2b29f8d5f435ca5d64a |
| public sampler | ba9a39e0581bbbbae41c4bf4b30b4acd14553c932752afb385851905b4fc2de7 |
| paired public support contract | 79e06d5f109364f81dbd0a1de4d574aadf14e3e71717616efbce248c02f8752e |

The source loader selects named definitions. It does not run the original experiment entrypoints, original disk-packet Owner, nominal truth tables, matrix exponential, old held-out history reconstruction, or model-training routines. Merely being present among selected definitions does not make a function active: the current graph path uses OwnTableLaw, not WorldPolicy or the recursive experimental policy driver.

The exact graph construction path is:

1. construct NumpyPolicy from the admitted renewal checkpoint;
2. construct OwnTableLaw and Oracle from its stored transition and decoder tables;
3. enumerate original initial/legal/due_request/successor states;
4. compute original posterior and outcomes on these states;
5. build the original public features, physical mass and nine bank entries;
6. run the prescribed hidden/readout arithmetic, take first-index legal argmax, and evaluate the finite stored graph.

No graph branch or packet is selected by its observed value.

## Public support

Both domains have six intervals, initial read budget three and target tick six. Duration, drive, reliability, read price and delay each have six public entries. The prior distance is in {0.125, 0.375, 0.75}. Drives are -1, 0 or +1 and delays are one or two.

| Field | IID | OOD |
|---|---|---|
| duration | 0.25, 0.5 | 0.25, 0.75, 1.5 |
| reliability | 0.65, 0.85 | 0.55, 0.95 |
| read price | 0.03, 0.12 | 0.01, 0.18 |
| latency price | 0.025 | 0.04 |
| repair price | 0.03 | 0.05 |
| failure probability | 0.08 | 0.16 |

The sampler contains exactly five six-element schedule choices and one prior-distance choice. Its identifier argument is assigned to public.id. No model, label, policy quality or packet content enters these choices. This structural audit does not draw seeds, invoke the sampler, or enumerate the schedule space.

## Reachable-state induction

Write t for tick and b for remaining read budget. Only nonterminal states enter the graph queue.

At the initial state, t=0, b=3, pending=None, broken=False and the history is empty. Every legal continuation advances t by exactly one. Only READ decrements b, and READ requires b>0. Thus 0<=t<=6 and 0<=b<=3 throughout; at most three reads can be requested.

The key invariant is:

- pending and broken never coexist;
- a stored pending request has source_tick=t-1 and due_tick=t+1, with 1<=t<=5;
- an outstanding read consumes one of the three read slots;
- histories contain at most three successful completions, with strictly increasing observation ticks in 1..t.

READ is legal only while healthy with no existing pending request. A delay-one READ completes in that same successor step and leaves no pending request. A delay-two READ creates a successor at t+1 with due_tick=t+2, so any stored request is due on the next continuation boundary.

At a due boundary, successor clears pending before handling success or failure. Failure sets broken=True and appends no history. Success appends exactly one observation at the new tick and takes its reliability from the completion slot due_tick-1, not the request slot. REPAIR is legal only when broken and clears broken; WAIT cannot create a fresh failure when no request is due. Therefore broken and pending remain mutually exclusive.

A failure needs a read and each repair clears the broken flag. Hence failures<=reads<=3 and repairs<=failures<=3. Repair never restores a read budget. No continuation can duplicate an observation tick, because each successor advances tick and only one pending request exists.

These arguments apply to every source-supported schedule and every enumerated completion label, including branches that may later have zero probability. They do not assume a selected policy.

## Complete graph size

Count all legal continuation children at one reachable state, across actions. Terminal actions STOP, SUBMIT_0 and SUBMIT_1 produce stored terminal payoffs and are explicitly excluded from the graph queue.

| Reachable mode | Legal continuation children |
|---|---|
| healthy, no pending | WAIT has one; READ has at most three; total at most four |
| broken, no pending | WAIT has one and REPAIR has one; total two |
| healthy, pending | only WAIT is legal; due completion has at most three |
| tick six | no continuation |

There is no additional read-failure branch under an ordinary WAIT or REPAIR unless an observation is due. The pending/broken invariant excludes that combination for REPAIR.

Each edge increases tick by one, so the unmerged path tree has at most

\[
1+4+4^2+\cdots+4^6=5461<20000.
\]

The later edge-construction phase cannot introduce a new successor: its outcomes function returns either the same single None completion or the same failure/observation-0/observation-1 triple used in queue expansion. With immutable inputs and the fixed arithmetic contract, successor therefore produces the same canonical state key, which is already in the map. All continuation array indices are in 0..5 and all completion indices are in 1..6. Stored transition-table coverage and matrix shapes are separately checked by the numerical/model admission certificate. The selected recursive Oracle value helper is not invoked by this iterative graph constructor.

State deduplication cannot increase this count. Therefore the frozen full-state cap of 20,000 cannot reject an original source-supported graph because of its number of states. This does not prove that CPU, wall-clock, memory or archive budgets always succeed.


A sharper bound also tracks the remaining read budget. Let H(k,b), B(k,b) and P(k,b) bound unmerged subtree nodes with k ticks remaining, b reads left and healthy/no-pending, broken, or pending mode. All three base values at k=0 are one. For k>0,

\[
B(k,b)=1+B(k-1,b)+H(k-1,b),\qquad
P(k,b)=1+B(k-1,b)+2H(k-1,b).
\]

For b=0, H(k,0)=1+H(k-1,0). For b>0,

\[
H(k,b)=1+H(k-1,b)+
\max\{B(k-1,b-1)+2H(k-1,b-1),\
P(k-1,b-1)\ {\rm if}\ k\ge2\}.
\]

The two alternatives are the delay-one read's three completions and a delay-two read's pending successor. Permitting the delay choice independently at every state relaxes the globally fixed public schedule, so this recurrence is an upper bound. Exact integer evaluation gives H(k,3)=1,5,19,67,207,555,1317 for k=0..6. A separate recurrence for each of the 64 abstract six-slot delay words gives the same maximum 1,317, attained only by all delays equal to one. These are finite delay-control words, not sampled worlds or an enumeration of complete public schedules. The original cap remains 20,000.

A necessary refusal boundary is retained: if an external caller injects an unreachable state having both broken=True and a request due next tick, the original legal function can admit WAIT and REPAIR with three branches each. That artificial state has six continuation children. The original legal function is not a general external-state validator. Our four-child theorem applies only to states reachable from the original initial state; the qualification's separate invariant validator rejects the artificial state.

## Finite bookkeeping, physical inputs and policy

Elapsed time is a sum of at most six positive durations, at most nine on the two supports. Charges contain at most three read costs, three repair costs and six latency costs. All terms are nonnegative. The numerical certificate encloses their actual binary64 accumulation below two and every stored step fee below one quarter; subtraction cannot create a negative fee because round-to-nearest addition of a nonnegative charge is monotone.

The 43 public features are the original 36, six drives and prior distance. Their denominators are fixed nonzero constants; pending offsets and history indices are bounded as above. Histories are valid inputs to Oracle._uncached_mass: each observation tick is unique, lies in 1..t and has a binary label.

The additional 33 mass entries and nine bank entries come from at most six stored transition steps and causal normalized observations. Numerical positivity, normalization and posterior bounds are handled by the independently pinned certificate. Feature width is 43+33+9=85; finite inputs and the actual admitted weight bounds give |preactivation|<100 and |readout logit|<100 under its arithmetic contract. The bound on all hidden outputs requires the stated finite-tanh primitive contract. The prescribed native sigmoid likewise remains an explicitly bound primitive, not a conclusion of a graph-size proof.

The checkpoint coordinates put the 31 interior points first and append -1,+1. Therefore the original prior_mass argmin over the interior grid indexes the corresponding mass entries directly. An earlier audit inference based on a sorted 33-point layout was retracted; there is no prior-index defect and no corrective model edit.

Every nonterminal state has three legal terminal actions, so finite scores always define a legal first-index argmax. Because the graph is finite and edges advance tick, exact evaluation by rational arithmetic on its stored finite binary64 words terminates. No approximate qstar or floating optimal-action choice is needed to define that exact policy value.

## Identifier invariance

The only active direct public.id accesses are in validate_public, which requires a bounded nonempty string. Initial state does not copy id. Successor, legal actions and due times depend only on the explicit state and numeric public fields.

Legacy public_features reads state bookkeeping and the six numeric schedules; the joint extension adds only drives and prior distance. prior_mass, renewal NumpyPolicy.represent, OwnTableLaw, Oracle.belief/future_mass/posterior and outcomes do not use id. The value graph keys states by canonical(state). The physical cache key is tick plus completed observation tick, label and reliability. Neither key contains id.

The graph retains public as metadata, so graph hashes and artifact identities change on renaming. This does not change a graph's numerical contents or a policy's root value. WorldPolicy's optional compiled-artifact identity is not active in this worker and must not be confused with its numerical features. The original disk-packet Owner is not selected at all.

The AST record of direct id accesses is a useful control, but the invariance claim rests on the complete active delegation path just described; a token scan by itself would be insufficient.

## Semantic obligations and operational gates

The latent observation is the exact difference of two prescribed policy root values on the same original finite binary64 graph. No common-abstention replacement value is introduced.

Necessary semantic obligations are the original public support, admitted renewal model shape/table coverage, causal state invariants, nonnegative finite graph words, defined finite feature/readout arithmetic, and a fixed tie rule. The numerical certificate and fixed primitive/profile contract carry the numerical part. If that contract is not satisfied, output from a different arithmetic implementation is not silently treated as the same observation.

Several checks determine whether an actual run is eligible to support the statistical claim without changing the latent definition:

- CPU, wall time, retention limits, complete prefix capture and all requested indices;
- library/ABI identity, supported machine, main-thread/stack checks, owned buffers and stable floating controls;
- source and full-model integrity checks;
- floating terminal-mass, performance-difference and payoff residual checks;
- reference occupancy and descriptive belief-diagnostic completeness.

In particular, vg.evaluate's reporting residual thresholds are not definitions of exact rational policy value. A failure blocks the entire inference family. It does not authorize deleting that world, sampling a replacement, silently choosing another head or claiming a conditional accepted-world population.

The checked_mm comparison bounds apply to the active renewal physical path, whose products are nonnegative and have at most 33 terms. Selected but unused predict/WorldPolicy code contains different signed, longer dot products; no blanket claim over every selected function is made.

## Four-stratum statistical entry

The separate global driver requires all four fixed strata, all 640 assigned indices per stratum, the complete fixed 11-arm registry, and all expected pair definitions. It invokes the actual retained-artifact reader before evaluating any of the 16 primary gates. It binds the sampling/execution provenance and this source/numerical evidence. No incomplete subset can become a successful study.

Under independent source draws within each stratum, the previously frozen exact mean product and exact binomial tests apply to the complete latent sample. The event "all operational qualifications pass and a hypothesis is rejected" is a subset of the corresponding full latent rejection event. Thus whole-family failure does not inflate the stated error bound. This reasoning does not prove independent entropy, cloud/provider identity or successful completion; those have separate receipts.

The magnitude bound B is a lower-bound magnitude for paired differences, not the diameter of their cross-world support. A variable in [-B,+B] can have width 2B. The fixed product test uses D>=-B correctly and does not substitute B for a range width in an empirical-Bernstein formula.

## Qualification evidence

The accompanying checker reuses the unmodified original selected(), initial(), legal(), due_request(), successor() and public-feature definitions. It exhausts the finite control signatures for branching with representative history lengths and both reliability phases. It records all one-step cases and 64 delay-only integer controls, verifies current-at-due and failure/reset witnesses, and retains source and audit refusal controls.

This is an abstract control-state audit, not an enumeration of scientific worlds. It makes zero RNG, graph-build, matrix-product, hidden-forward, readout-forward, solver, gradient or model-write calls. Full private inputs and host paths are retained separately; this proof and its public scalar/hash projection contain no such paths.
