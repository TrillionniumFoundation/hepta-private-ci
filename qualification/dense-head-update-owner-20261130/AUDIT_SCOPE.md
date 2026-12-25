# Cell, Circuit and learning audit coverage

This is a current-tree inventory plus focused implementation review, not a claim
to have inspected every line of the monorepo. GitHub repository metadata,
protected main, complete recursive tree, current relevant PRs and their exact
heads were read. Locally, the complete codex-rs workspace was materialized.

## Reviewed implementation boundaries

The focused review read the dense head, artifact codec, fitter and FP64 solver;
the original shared Encoder owner; diagonal readout artifact, learner and model
port; Cell prepare/decide/commit, shared batching, owner, journal and journal
codec; Cell update admission; Agentd shared terminal consumer and intuition
serving seam; and the native Circuit V1 compiler plus V2 definition/runtime
entry. References to the new model family were searched across codex-rs.

| Area | Current code evidence | Actual remaining boundary |
| --- | --- | --- |
| Shared Encoder and light Cell heads | `codex-rs/hepta-neuron/src/shared_encoder.rs`, `cell_head.rs`; one physical forward can feed several immutable per-Cell heads | No established seven learned specialist abilities or trained semantic shared encoder |
| Native Cell update | #7593 adds scoped prepare/infer/commit and diagonal learning; #7614 adds dense ridge and codec; this change connects dense learning to CellUpdatePortV1 | Dense family still lacks a running product caller and authorized adoption |
| Durable state | `cell_owner.rs`, `cell_journal.rs`, `cell_journal_codec.rs` preserve partitions, admission, model request, usage and witnessed replay | Candidate update replay in the new adapter is in-memory; persistent dataset/adoption lifecycle belongs to the host |
| Agentd cross-user source use | `shared_terminal_cell.rs` has actual owner-read Memory Replay support, Ledger dataset, registry and exact payload checks at train/load/predict | This is the separate tabular terminal family; it is not proof that dense Neuron weights improved B's new task |
| Intuition/NDU serving | `intuition_policy_serving.rs` and `intuition_policy_service.rs` authenticate canonical invocation and preserve durable policy acknowledgements | Presence of this serving path does not establish jointly trained Continuation Q, Belief, First-Passage/Reset and dense Cell control |
| Circuit execution | `neural_circuit.rs` compiles bounded versioned graphs to existing TaskFlow; `circuit_v2.rs` stores typed ports and advances existing Automation owner | This is executable orchestration, not learned neuron topology or demonstrated scaling emergence |
| FinalUse | Agentd browser/effect/production writer code uses real FinalUse authorities and signed bindings | The reviewed dense family has no such grant; unrelated effect paths cannot be counted as its FinalUse |

## Current branch evidence that must remain separate

- Main at `b738c187016371a60165fdf82ca2a57112f5082a` still lacks the native
  readout/fitter additions. Its Neuron/Infer-Core/Types trees equal d28's trees.
- #7593 `3c5f3cccf670c3e34ccd343ea5405313c936b0dc` adds the native Cell closure to
  d28. #7614 `efb8a3a80181220351141cae2caec328cbb78b3c` adds dense fitting on top.
- #7654 `13eac9bad03ff068b788bd903971be57e63f5eb0` executes actual native
  A-to-B messages with fixed authored tasks. Reported intact MSE is
  1.1861525095469005e-9; the flat same-Sparse arm is better at
  9.319034433019624e-11. Causal message use is demonstrated; a quality benefit
  from composition is not.
- #7559 `48ad021075fbd44663a8166468a151fc28359ed3` is the older combined
  native/Python Circuit candidate. #7583
  `04d0581ca6e8e0730824f6e4d43e7fc489784889` fixes numerical refusal and optional
  visible-history routing there. It is a divergent source stack, not current main.
- #7528/#7529 merge disjoint router sufficient statistics and retained bundle
  states. Their own reported scope is scripted graphs and numerical router
  fitting. They do not learn Cell weights or authenticate independent producers.
- #7508's actual retained ROG run performed 12 generations and trained 18 router
  coefficients; both small neural models' parameter hashes stayed unchanged.
- #7558/#7576/#7596 stage CrossOwner preview, Windows fixture ownership and a
  fresh use-boundary clock on another owner stack. Their reported predictions
  stay DENY_ALL and actual B FinalUse stays open.
- #7568/#7569/#7587 stage native terminal Outcome capture and durable capture
  attempts on the owner stack. A terminal event is not yet an independently
  useful full tool trajectory or measured cross-user learning gain.

The public-digits result in #7614 is meaningful but limited: native ridge and
the specified linear-head GD both reach 232/250 versus parent's 122/250; old-class
retention falls from 194/200 to 184/200. The original measured median child CPU
ratio 24.4035 and separately cost-inclusive accounting ratio 2.60265 cannot be
promoted to a general BP replacement speedup. The encoder was fixed.

## Blocking questions for a complete-system claim

One frozen model family and version must be followed through authorized source
collection, fitting, immutable candidate, recipient evaluation, router use,
cold inference, adoption and FinalUse, and then Chain acknowledgement. No
component-test sum substitutes for that exact composed-source experiment.

External B must use a task frozen before the A update, with unseen-task quality
and old-ability retention measured against the same parent. Teacher/expert calls
must be absent when claiming a teacher-independent model. A correct-message,
cut-message, permuted-message and strong flat comparison must have matched
parameters, data and total cost. The latest native Circuit observation currently
favors the flat comparator. Scaling claims need new independent tasks at fixed
total budgets, not merely more concurrent containers or more source accounts.
