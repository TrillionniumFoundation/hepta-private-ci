# Concrete public-state and encoder-credit connection

## Outcome

The mathematical finite-budget result now has a small executable source adapter to the actual R3 interfaces. It preserves the full public plant state and exposes the derivative at the existing cached-embedding boundary. A separate autograd primitive can carry such a cotangent into a real fresh parameter graph once that encoder provider is qualified.

This batch does not modify a frozen study and does not claim a new model, Python, HIA or native execution. The new Python is source-reviewed by its author and accompanied by five prepared tests. The pure-JavaScript source/contract/arithmetic verifier actually passed 3118 checks. An independent source peer and native qualification are separate gates.

The main remaining boundary is concrete: the recorded foundation encoder exported detached vectors under inference mode. It supplied no backward graph. Creating a differentiable copy of those vectors yields input sensitivity, not a gradient of the foundation encoder's parameters.

## 1. The actual chain and its information boundary

| Actual component | Input and output | What the source establishes |
|---|---|---|
| Historical encoder, 07ba1c6ca18c173835879fe355edb44ce5f7bd21 | A public modality's bytes through the real processor/tower; 768 pooled and 768 normalized F32 words | The function takes no target, split or packet identity. Its forward is under inference_mode and exports NumPy bytes. |
| Cache loader, ca73850f68c5376e256ae06c2db56c0aa76d4ce4 | Verified input/forward/unit identities to four 768-vectors | It constructs a new ordinary torch.tensor, not a live encoder graph, and records zero new encoder forwards/VJPs. |
| NeuralMedia.initial, 281650ab9c84f747bf87d44b771c5837e12ae51b | Four separate 4x768 affine/tanh blocks to a 16-word latent | A typed trainable fusion adapter is present. This is a much narrower object than a trainable foundation encoder. |
| Policy | 16 latent words, two budget coordinates and four mask words | It is a shared restricted policy. Full raw payload history is not directly its feature input. |
| Actual residual producer | Latent, current raw payloads, decoded feedback, allocation and budget | Residual updates consume the previous payload values. Text is copied from the current public text. A latent-only state would discard explicit dependencies. |
| Actual scorer | Complete generated tree and separately supplied targets | Targets enter quality/utility only after the target-free tree is built. |
| R3 proxy | The same point and a continuous anchored loss | Actual leaf masses, public partition, allocation and serialized feedback remain frozen. This is deliberately a shadow derivative. |

The modality order is text, image, audio, video. A four-by-768 input cache contains 3072 features. That is a different tensor and operation from the separately qualified 3072-coordinate image output head. The HIA head's four complete input cases are not four modality-specific head qualifications.

The inherited actual producer accepts restoration with all four modalities already present and structurally complete. It explicitly rejects missing-modality or first-generation inputs. This adapter retains that boundary.

## 2. What is Markov for the frozen finite plant

Fix the exact source closure, runtime profile, shared parameter checkpoint, codec, residual gate, allocation family and price. Consider the remaining two-decision process.

Its transition can be determined from the complete public root/history, current latent, all current payloads, feedback, mask and remaining budget. Each pre-flow uses the current state/control; numeric heads use a fresh registered innovation; residual updates use the current payload; codec feedback is public; post-flow is determined by those observed values. The next innovation is independent with the declared law. No hidden mutable recurrent buffer or target enters these model functions.

The private innovation sign is therefore not needed as a new policy observation when its future influence has already passed through the emitted public bytes and public post-state. If two signs produce the same public continuation, the source's validator checks deterministic continuation and retains both probability masses. Adding the private sign to the public key would change the information problem.

The resulting state argument is exact for this fixed finite plant contract. It is not a claim that an arbitrary 16-dimensional encoder latent is a sufficient statistic. In particular, the residual function still receives raw parent values, and STOP quality depends on the retained payloads and the hidden target law. Different payloads with an identical compressed latent cannot be discarded without a separate reachability/lumping argument. The representation fixtures exhibit that loss of information; they do not assert that a collision occurred in the actual bank or within a particular parameter ball.

Reward sufficiency also requires the correct conditional law of targets. For the finite scored cohort, the assessment groups identical public histories and keeps conditional target outcomes in the scorer. A deployment distribution or learned belief over hidden targets is an additional modelling obligation. It is not supplied by exposing targets to the actor.

The new key includes runtime identity as well as source and checkpoint. Equal weights and words on different backends are not automatically the same plant. This identity separation is not a uniform numerical-error proof.

The actual policy remains a function of its compressed features. The finite-budget Bellman result over all policies on a sufficient state is an upper relaxation unless representability by the common neural parameters is separately established. Adding a sidecar state record does not enlarge or train the old actor.

## 3. Implemented source API

The only new implementation is public_state_encoder_bridge.py. It imports no project module by an unverified path; the caller passes the already qualified modules. Its fixed SOURCE_BINDINGS records the important source anchors. The separately required source_closure_sha256 binds the complete authenticated scientific closure, including imported helpers; the anchor list is not presented as that complete closure. Source authentication, runtime ownership and external resource limits remain the caller's responsibility.

### A. Public state

PlantBinding binds the shared checkpoint, a public-only cache identity, actual runtime profile and complete source-closure identities, family, exact residual gate and exact price.

binding_from_public_actors reads only the three original actor fields: inputs, embedding and mask. It sorts the public records and hashes their length-delimited bytes. It does not use the target-bearing BANK_MANIFEST, packet IDs, split labels or targets as policy context. The existing original cache loader remains responsible for proving input-to-encoder-output lineage.

PublicState is immutable. Its 32768-byte payload cap matches the original codec. Its key includes literal root/history and all four current payload byte strings, not their 16-word compression. public_states_from_tree delegates to the real core.validate_tree, then reads the current states at the root and two child STOP locations. It does not pass the audit leaf path or private sign into state fields.

A new inference caller can assemble the interface in this order:

1. Restore the original qualified source/runtime/checkpoint and public actor cache.
2. Derive one PlantBinding from the same actual shared model and public actor collection.
3. Call the existing target-free build_tree under that model and declared family/gate.
4. Call public_states_from_tree on that live tree and binding.
5. Verify that the shared checkpoint remains equal to the binding; send targets only to the separate scorer, if scoring is requested.

This is an explicit recipe for a new caller, not a claim that an old frozen caller already used the new module. The helper's current actor collection is the same bounded eight-root research collection. A single-input deployment contract would need its own declared population/aggregation context.

### B. Cached embedding credit

r3_cached_embedding_credit_train8(core, model, packets, expansion_bundle, family, check) uses the actual original r3_read_point. It requires the full frozen expansion bundle, fixed expansion checkpoint SHA, original price one, the same eight distinct public roots and positive gate. It checks the complete model checkpoint, not only h0 or actor words; head-only changes could leave those actor words unchanged.

For each root, it makes a copied differentiable embedding leaf and calls the unchanged r3_proxy_context. It obtains the two objective cotangents through torch.autograd.grad(objective / 8, embedding). Each returned tensor is four by 768; each already includes the external root weight.

The expected forward/derivative work is exactly:
initial8, policy24, pre_flow24, post_flow16, head144, decode24, input VJP16.
The original full compact assessment is restored separately before this work. A new native caller must account for all of these operations and checkpoint reads.

The function preserves the original embeddings, shared checkpoint, parameter requires_grad flags and accumulated gradients. It restores the preexisting counter stage even if an exception escapes. It returns the existing proxy record plus complete cotangent words. It performs no optimizer step.

The output expressly reports zero foundation-encoder forwards and zero foundation-encoder parameter VJPs. It also records that the rejected expansion point is not an accepted update. The derivative remains that of the R3 shadow: it does not restore the probability, allocation, alias or integer-codec derivatives intentionally held fixed in R3.

### C. Parameter graph pullback

parameter_vjp_from_unit_graph requires:
- a CPU F32 nonleaf four-by-768 graph with an actual grad_fn;
- whole byte equality to the declared expansion embedding;
- an explicit unique tuple of trainable parameter leaves;
- real autograd connectivity to every selected parameter;
- finite correctly shaped returned gradients and no accumulated .grad mutation.

It rejects a detached cache leaf, mismatched forward bytes and unused selected parameters. The primitive consumes its tape once (retain_graph=False). Two objective arms therefore need separately qualified tapes or a separately designed multi-VJP lifecycle; the caller cannot silently reuse a freed graph. It neither creates nor authenticates a foundation encoder by itself. Nonleaf status can be obtained from a trivial algebraic graph; only an independently qualified provider/forward record can identify a graph as the actual encoder.

For future encoder training, the provider must supply a fresh differentiable forward from the original public bytes through the fixed processor and encoder source/weights, with the selected parameter set and exact returned unit vector bound to the request. Its tape then receives these cotangents, and shared parameter gradients are summed across roots/modalities. The already included factor1/8 must not be applied again. Any parameter update needs a new declared optimization/radius/resource contract and full actual output acceptance; no original theta-ball rule silently covers a separately changed encoder.

## 4. Why the cache alone cannot supply the missing derivative

Consider the smooth unit-vector family
E_a(t)=(1,a t)/sqrt(1+a²t²).
At t=0, both a=1 and a=2 produce the same cached vector (1,0). Their derivatives are (0,1) and (0,2). The same downstream cotangent (0,1) therefore gives different parameter gradients1 and2.

This exact example is not a claim about two observed foundation checkpoints. It proves that a unit-vector value alone does not identify its upstream Jacobian. The original raw pooled vector does not supply all parameter-dependent hidden states or the Jacobian either. With actual source/weights/inputs one can recompute a qualified graph; one cannot relabel a cache leaf as that graph.

The exact verifier also checks the real-normalization pullback at pooled(3,4). For cotangent(1,0), unit=(3/5,4/5), the derivative to the pooled vector is(16/125,-12/125), orthogonal to the radial direction. This is a smooth real formula at norm5, not a claim about the derivative of serialized binary32 bytes or all branches of a library's epsilon normalization.

## 5. Verification completed and remaining gates

Completed in pure JavaScript:
- Whole identities for thirteen bound source/protocol inputs.
- The entire 71983-byte inherited R2/R1 prefix is exactly preserved in the selected R3 source.
- Actual signatures and key source operations match the new calls.
- Public-state contract fixtures keep current bytes, budget and plant/runtime context while excluding private sign and target-only identity changes.
- All3072 coordinates of a sparse actual-layout fusion pullback are checked with exact rational arithmetic, including the masked modality and the single root-weight factor.
- The identical-cache/different-Jacobian example and normalization pullback are exact.

The complete result reports3118 checks and preserves all finite findings. It does not execute Python or Torch.

Five prepared Python methods cover state representation, missing/mismatched/disconnected tapes, and cotangent composition through the actual NeuralMedia.initial method. The gradient fixture uses a declared synthetic sparse adapter and public unit vectors; it is not an original trained checkpoint or a foundation encoder run. There is no mocked model, hidden skip or scientific-result claim.

Remaining actual gates are explicit: compile/import this new module against the frozen original closure; execute the five prepared methods; run the full R3 credit entry only in a separately budgeted native diagnostic with its complete real expansion/packets; and qualify a real fresh foundation-encoder tape before reporting foundation parameter credit. HIA's completed forward-only byte ABI does not already provide this automatic-differentiation path.

No H call, native/model execution, reference write, scientific registration change or new fixed-repository coverage count was made by this batch.
