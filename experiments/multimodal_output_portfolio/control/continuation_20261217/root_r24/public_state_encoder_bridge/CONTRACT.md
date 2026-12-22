# Public-state and encoder-credit bridge: new opt-in contract

This is a new source-only adapter. The frozen J1/J2/J4/R1/R2/R3 files, studies, candidate choices and accepted scores are unchanged. ROOT owns any later native qualification and dispatch.

## Bound actual interfaces

- NeuralMedia 281650ab9c84f747bf87d44b771c5837e12ae51b: four cached 768-vectors enter four separate 4x768 affine/tanh blocks, producing a 16-word initial latent. Policy sees latent, two budget coordinates and four mask words.
- J4 b3bc4f487cf3256f1013ea254d7a89b55850b57c: allocation counts affect the 44-input flow and coordinate gains. Public child history appends allocation and four literal emitted payloads, without the private innovation sign.
- R3 27a83e4f1de683f6315143cc554983ebfd31b722: its first 71983 bytes are the existing R2/R1 source abb487def11865ce85d0bab604ab6531e1163ffd. R3 still uses the inherited actual target-free seven-leaf producer. Its new proxy freezes actual masses, allocation, classes and feedback.
- Actual encoder source 07ba1c6ca18c173835879fe355edb44ce5f7bd21: processor_arguments receives only mode and public input bytes plus codec/runtime objects. one_forward performs inference_mode pooling/normalization, writes raw and unit F32 words, and does not preserve a backward tape.
- Actual J1 caller ca73850f68c5376e256ae06c2db56c0aa76d4ce4: load_bank verifies original input-to-forward-to-unit links, reconstructs ordinary detached 4x768 tensors, and reports zero new encoder forwards/VJPs.

These are code/data interfaces, not proof that the 16-word latent is a sufficient statistic of arbitrary multimodal data.

## Public plant state

The new immutable PublicState keeps:
1. a frozen plant binding (actual shared checkpoint; public-only encoder-cache identity; fixed runtime-profile and full source-closure identities; family; exact residual gate and price);
2. complete literal public root and public history;
3. remaining budget, current latent, actual feedback, mask;
4. all four current payload byte strings.

The binding helper hashes only the existing three public actor fields, sorted canonically as public records. It must not hash a target-bearing BANK_MANIFEST and expose that digest as a policy feature. Targets, packet IDs, split labels and private innovation labels are absent from the new state key.

public_states_from_tree invokes the original complete validate_tree before reading the three live decision states. It takes actual current payloads at leaf indices 0, 1 and 4, not source hashes in place of payloads. The outer caller must already authenticate the exact imported source closure, actual runtime profile and checkpoint/cache lineage. Runtime identity keeps different backends from sharing plant-state keys; it does not prove a uniform numerical-error bound. The 32768-byte per-payload limit matches the actual codec. SOURCE_BINDINGS names important anchors; source_closure_sha256 must identify the separately verified complete scientific-module closure, including all imported helpers. This adapter does not authenticate its own imports from module names or a hash-shaped declaration.

For the frozen two-step plant, fixed source/weights and the full public state determine the future emission/codec/residual law under each permitted control and fresh independent innovation. A private sign need not be revealed when its only future effect is through already-observed bytes and reconstructed latent. The complete-history interpretation is well-founded; remaining budget decreases.

Sufficiency for reward additionally needs the correct conditional law of hidden targets. Actual scoring keeps targets outside the actor and groups equal public histories. It does not authorize feeding targets to inference. The Bellman theorem concerns unrestricted admissible policies on a sufficient state. The actual shared actor is a restricted function of h, budget and mask, so its optimum is not identified with that relaxation.

No test here claims a latent collision was observed in the frozen bank or proves all possible encoder inputs are distinguishable.

## Executable credit boundary

r3_cached_embedding_credit_train8 calls the unchanged r3_proxy_context once for each of the same eight distinct roots. A copied cached embedding is an explicitly new differentiable leaf. It obtains two 4x768 cotangents per root with torch.autograd.grad(objective / 8, embedding), yielding 16 input VJPs. It changes no shared weight, requires_grad flag, accumulated parameter gradient, checkpoint, allocation or recorded input.

This derivative is precisely the R3 anchored shadow derivative. Its probabilities, public partition, allocation and serialized feedback stay frozen. It does not become the complete actual-objective derivative from the finite-NDU theorem, and it does not run the foundation encoder.

Expected work: initial8, policy24, pre_flow24, post_flow16, head144, decode24, input backward16; no parameter update. The API takes the complete expansion bundle, calls the original r3_read_point at the fixed R3 expansion SHA and price one, and checks the full model checkpoint against that same SHA. Matching h/policy alone cannot establish head-weight identity. Existing complete compact restoration and expansion-word gates run first. This expansion is not relabelled an accepted update. The caller must budget these additional operations in a new protocol, not charge them as an original R3 probe.

parameter_vjp_from_unit_graph is a separately callable graph primitive. It requires a nonleaf differentiable 4x768 graph, exact equality to the declared expansion unit words, an explicit unique parameter tuple, and real autograd connectivity to every selected parameter. It rejects a cache leaf and unused parameter sets. It returns gradients without accumulating .grad or stepping an optimizer.

Nonleaf status alone is not encoder authentication. Before reporting foundation-encoder credit, the caller must also bind an actually executed fresh encoder forward, its original public raw inputs/processor tensors/source/weights, exact unit output, selected trainable parameters, and the backward invocation/resource record. A hand-built nonleaf graph is only a mathematical fixture. The currently recorded encoder cache cannot satisfy that fresh-tape contract.

Do not multiply the returned cached-embedding cotangent by 1/8 again. It already includes the external-root weight. Shared encoder parameters receive the sum of per-root/per-modality pullbacks; different cached input tensors themselves are not merged into one gradient vector.

## Frozen checks for this source batch

Pure JavaScript:
- whole source bindings and actual method signatures/call sites;
- literal public state differs when current bytes, budget or plant context differ despite the same latent;
- equal public history does not acquire the private innovation sign;
- public-only binding is invariant to target-only changes and actor ordering; a target-bearing manifest digest is not substituted;
- exact sparse 4x4x768 fusion pullback with binary mask and one root weight;
- identical cached unit vectors admit different upstream parameter Jacobians, so a cache alone cannot determine encoder gradients;
- exact normalization pullback at pooled (3,4), clearly limited to the smooth real normalization formula.

Prepared Python tests use the actual NeuralMedia.initial implementation for the local cotangent composition. They do not run the foundation encoder, full R3 proxy, media codecs, a model optimizer or a scientific study. Contract-only raw byte fixtures are not represented as decodable natural media. Python compilation and all native test results remain pending.

The full R3 credit entry also remains pending actual native qualification with the original complete checkpoint, packets, compact expansion and runtime. No H, Python or native execution is performed by the author of this batch.
