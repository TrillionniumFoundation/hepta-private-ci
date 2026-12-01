# Literal RN64 public feature vector: 43 coordinates

Status: source DRAFT. No compilation, numerical control, private capsule decode, H, head, exp, DP, provider call or entropy draw has been performed for this module. This closes a written source-interface gap. It does not establish the full85 input interface, an installed NumPy/native qualification, model quality or deployment authority.

## 1. Exact source and entry boundary

The reference is NumpyPolicy.represent in joint_deploy.py at private-ci def96748960a30eaf917bd43a368cfddddfd547f. It calls joint_task.public_features(public,state). That function concatenates legacy_task.public_features(public,state), public["drive"], and public["prior_distance"]. The legacy function builds36 scalar entries and converts them to a float64 NumPy array. The surrounding represent function also computes mass and bank; this module implements only its public43 result and does not run those other computations.

The new public_features43(law,work,prefix) receives the existing immutable LawCapsule33 type. Its private fields are obtained from the admitted capsule interface, with the two new read-only latency_word and repair_word getters from c4ca7d90dfcaade7b9fd93ac275a06ec83eb876e. The original13069-byte adapter prefix remains unchanged. No caller-supplied feature result or table selector is accepted.

An output owns43 private u64 words and borrows its originating immutable law. A mutable output-word setter is absent. This is a type-level origin relationship, not cryptographic authentication, provider authority or an automatic proof that a separately obtained mass/bank belongs to the same law. There is deliberately no85-coordinate assembler.

SourcePins are provenance anchors supplied by a trusted external controller. In the full-tree extension, a derived successor retains its root SourcePins while its controller changes. Therefore SourcePins.state is not claimed to be a hash of every derived controller. This module snapshots the actual complete controller/history and schedule supplied by its immutable law. Any claim of original-input authentication or path reachability requires the separate source extraction/derivation evidence and remains false here.

## 2. Complete coordinate mapping

Indices are zero-based. W(x) denotes the admitted original finite binary64 word. RN(a/b) is one scalar finite binary64 round-to-nearest, ties-to-even division with gradual underflow. Integers and booleans in the table are converted exactly to their word; their ranges are small and no rounded integer conversion is needed.

| Index | Original scalar expression | New literal operation |
|---|---|---|
| 0 | state["tick"]/6 | RN(exact tick / exact6) |
| 1 | state["budget"]/3 | RN(exact budget / exact3) |
| 2 | state["elapsed"]/9 | RN(W(elapsed) / exact9) |
| 3 | state["charges"] | Copy original word |
| 4 | float(state["broken"]) | Exact+0 or+1 |
| 5 | float(pending is not None) | Exact+0 or+1 |
| 6 | (pending["due_tick"]-state["tick"])/2 if pending else0. | Exact bounded integer subtraction, then RN(gap/2); absent is literal+0 |
| 7 | state["last_symbol"] | Exact-1,+0,+1 |
| 8 | state["last_reliability"] | Copy original word |
| 9 | public["latency_price"] | Copy original word |
| 10 | public["repair_price"] | Copy original word |
| 11 | public["failure_probability"] | Copy original word |
| 12 | public["duration"][0]/2 | RN(duration0/2) |
| 13 | public["reliability"][0] | Copy original word |
| 14 | public["read_price"][0] | Copy original word |
| 15 | public["read_delay"][0]/2 | RN(exact delay0/2) |
| 16 | public["duration"][1]/2 | RN(duration1/2) |
| 17 | public["reliability"][1] | Copy original word |
| 18 | public["read_price"][1] | Copy original word |
| 19 | public["read_delay"][1]/2 | RN(exact delay1/2) |
| 20 | public["duration"][2]/2 | RN(duration2/2) |
| 21 | public["reliability"][2] | Copy original word |
| 22 | public["read_price"][2] | Copy original word |
| 23 | public["read_delay"][2]/2 | RN(exact delay2/2) |
| 24 | public["duration"][3]/2 | RN(duration3/2) |
| 25 | public["reliability"][3] | Copy original word |
| 26 | public["read_price"][3] | Copy original word |
| 27 | public["read_delay"][3]/2 | RN(exact delay3/2) |
| 28 | public["duration"][4]/2 | RN(duration4/2) |
| 29 | public["reliability"][4] | Copy original word |
| 30 | public["read_price"][4] | Copy original word |
| 31 | public["read_delay"][4]/2 | RN(exact delay4/2) |
| 32 | public["duration"][5]/2 | RN(duration5/2) |
| 33 | public["reliability"][5] | Copy original word |
| 34 | public["read_price"][5] | Copy original word |
| 35 | public["read_delay"][5]/2 | RN(exact delay5/2) |
| 36 | public["drive"][0] | Exact-1,+0,+1 |
| 37 | public["drive"][1] | Exact-1,+0,+1 |
| 38 | public["drive"][2] | Exact-1,+0,+1 |
| 39 | public["drive"][3] | Exact-1,+0,+1 |
| 40 | public["drive"][4] | Exact-1,+0,+1 |
| 41 | public["drive"][5] | Exact-1,+0,+1 |
| 42 | public["prior_distance"] | Copy admitted1/8,3/8,3/4 word |

All assignments occur in this index order. Slot data is read in order0..5; the six drives follow the entire legacy36 block, rather than being interleaved with its slot features. Coordinates1 and2 are not replaced by approximate reciprocals. Every division in the original expression remains an explicit literal64::divide. The pending integer subtraction is not replaced by an F64 subtraction. No multiply/add/FMA is introduced.

## 3. Field admission and information boundary

The module stores the bounded complete public inputs before value/causality admission, then verifies:

- six slots; tick0..6; budget0..3; history at most3;
- positive finite durations at most2; drives in{-1,0,1}; reliabilities in[1/2,1]; read delays1 or2; finite nonnegative read, latency and repair fees;
- failure probability in[0,1] and the original three exact prior widths;
- finite nonnegative stored elapsed and charges; last symbol in{-1,0,1};
- a pending request has source<tick<due<=6, uses its original read delay, and is neither broken nor terminal;
- history completion ticks strictly increase and do not exceed the current tick; each source/due relation and completion reliability matches the public schedule; last_symbol and last_reliability exactly match the last successful observation, or the source defaults0 and1/2;
- terminal/submitted consistency under the capsule contract.

These repeat the public-only shape and causality subset of the existing admitted capsule. They do not reconstruct an action sequence or prove reachability. A syntactically admissible but unreachable controller is not labelled reachable.

All Controller fields are retained in InputSnapshot. tick, budget, elapsed, charges, broken, pending, last_symbol and last_reliability directly affect the feature vector. terminal, submitted, pending.source_tick and history records constrain/describe the admitted controller but introduce no additional feature. Historical source_tick, observation_tick, observation value and reliability are preserved rather than silently dropped or used as future labels. The separate joint_task.history_features12 function is not called by NumpyPolicy.represent's public43 path and is not appended.

Stored elapsed is used as is; it is never recomputed with sum(duration[:tick]) or a new addition tree. Stored charges are copied, not reset to zero and not rebuilt from a guessed history. Consequently a difference between saved state accumulation, Oracle._state or another creator remains visible instead of being hidden by normalization.

All six duration/drive/reliability/read-price/read-delay values are public exogenous schedule information, including slots after the current tick. Their future schedule index is not a hidden-state observation. The module does not access a future observation, source packet, hidden sign, teacher posterior, mass, bank, transition table, model weight, H or label. The full model/public/state bytes and packet-path validation remain the responsibility of their source admission; a source hash in a capsule is not permission to bootstrap a hidden truth asset.

## 4. Conditional scalar equivalence

Assume the input words and bounded integers equal the corresponding original policy-facing public/state values, that their original scalar operations follow finite binary64 RN-even with gradual underflow, and that the literal64 operations satisfy their separately stated reference theorem.

Every integer used here is in[-1,6] and is exactly representable. Every denominator2,3,6,9 is an exact positive normal word. The original pending difference is an exact bounded integer operation. Each division is therefore the rounding of the same exact real quotient, in the same expression position, as its source scalar. Since there is no reduction or contraction here, there is no hidden addition order to choose.

All remaining float64 coordinates are copied or converted from exact small integers/booleans. Copying a finite word preserves its sign and payload. Nonnegative admission treats negative zero as numerically zero but does not rewrite it: copied-0 remains-0 and RN(-0/positive) remains-0. A Python integer zero, float(False), and the absent-pending0. literal are+0. A positive minimum subnormal duration divided by2 correctly ties to+0; no DAZ/FTZ shortcut is substituted.

All quotients are finite because their input is finite and every denominator is at least2. Thus correct-reference execution can refuse due to an explicit resource/shape/causality condition; it cannot legitimately saturate a quotient. Nonfinite values, violated range/history conditions, operation/bit exhaustion and internal invariant failures are explicit Result errors. The theoretical claim is about the declared scalar reference. It does not certify an installed Python/NumPy runtime's floating mode, compiler code, serialized JSON parser, all dtype/shape routes or every unadmitted source state.

By induction on the43 assignments, each returned word equals the corresponding source RN64 word under these assumptions. Appending the six drives and prior preserves the exact source concatenation order. This establishes the public43 component only; the other42 mass/bank components, the assembled85vector, H49, tanh, terminal exp, Bellman path, world outcomes and private checkpoints are not qualified by this argument.

## 5. Failure preservation and bounded work

The caller supplies one FeaturePrefix and the cumulative literal64::Work. Work is not reset; source arithmetic budget spent earlier in a larger pipeline is not refreshed.

A fresh prefix first stores source pins, actual slot/history counts, scalar start counts and then the bounded public input snapshot. Before every feature computation it records index, source label, optional slot, operation recipe and operands. A returned word is placed in the current record before the finite/count/final gates, then appended to the returned prefix. A failed division leaves its literal Work last-operation operands/phase/error plus all previous feature words. A final count failure leaves all43 returned records intact but completed=false. A started or otherwise nonempty prefix returns PrefixReused before new input fields are written, marks the refused reentry and preserves its original data. Any failure during the admitted call also retains the phase at which it failed.

Success has43 feature attempts/returns and exactly15+1[pending] divisions: three initial scalar divisions, twelve duration/delay divisions and the optional pending division. It has zero RN add/subtract/multiply/FMA calls. All source metadata, integer range checks and word copies remain work even though they are not charged as RN arithmetic primitives.

The snapshot is bounded to six public slots and three historical observations; no1089-word transition matrices are copied. There are at most43 returned FeatureRecords and one current record. Scalar finite division uses the existing checked integer-ratio implementation; the interface does not add an unbounded Fraction, hidden mass cache or implicit per-call Work constructor.

This library does not fsync, catch process death, own an execution deadline, serialize artifacts or prove a physical memory/time limit. The enclosing future owner must retain prefix and Work on both Ok and Err before interpreting completion. Allocation failure/process interruption can have an externally unknown outcome; this DRAFT does not label it a clean refusal. No execution request or owner is included here.

## 6. Integration and unchanged qualifications

public_features43_lib.rs is a separate draft library entry. It imports the existing wide_dyadic, literal64 and source_interface files and the read-only-getter law_adapter_tree extension. It does not import function_tree or modify the existing source/lib.rs, rn_interface_draft/lib.rs, qualified5b84 core, tests or workflows. source_interface's historical absent-public43 marker remains unchanged; this independent file is the new implementation and must not relabel the old source as having contained it.

Source bindings pin all dependencies and the three original Python sources. No existing public map/RN49/terminal controls are rerun or claimed to qualify this module. Any later compilation, manufactured control, original-input gate or full85 assembly requires a separate explicit plan. All quality, original-dispatch, reachability and execution-authority flags remain false.
