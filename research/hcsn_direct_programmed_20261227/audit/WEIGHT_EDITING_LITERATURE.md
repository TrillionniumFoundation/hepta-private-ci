# HCSN stem foundation model: weight editing evidence and design implications

Research date: 2026-12-27 (client date). This note audits external research, not the private repository. Publication status below was checked against official proceedings or the authors' project page. Search coverage does not justify claiming that every paper released worldwide by this date was found.

## Executive finding

Directly compiling a known computation into neural weights is a legitimate approach. Tracr demonstrates that programs for operations such as sorting and parenthesis checking can be compiled into transformer weights. Existing model editing results demonstrate a different capability: altering selected associations or behaviors in a model that already has useful representations. They do not establish that filling a fresh 0.1B–1B architecture with formulas or factual rows creates broad language, multimodal, reasoning, or autonomous research competence.

For the user's strict no GPU training objective, the useful route is a **CPU weight compiler for an explicitly specified HCSN state machine**, with a stable dynamics core, typed interfaces, interpretable associative memories, and editable skill modules. The compiler can translate our declarative knowledge into typed facts, algorithmic operators and numerical constraints. All capabilities must then be demonstrated using held-out tests. The assistant's hidden parameters are not available for export or direct transplantation.

The most relevant 2026 trend is not unconstrained overwrite. It is constrained, modular, routed editing with separate preservation checks. A stem network shared by many cell types makes this separation particularly valuable.

## Verified literature

| Work | Verified venue | Main evidence | Implication for HCSN |
|---|---|---|---|
| ROME, *Locating and Editing Factual Associations in GPT* | NeurIPS 2022 | Localizes factual associations in pretrained GPT MLPs and uses a rank-one matrix edit. Its value construction still uses Adam and hidden-state statistics. | A typed key–value layer is programmable; do not copy the claim of end-to-end optimization-free construction. |
| MEMIT, *Mass Editing Memory in a Transformer* | ICLR 2023 | Distributes batch association updates across mediating layers. Target residual vectors are obtained using gradient descent. | Batch edits and layer allocation are useful, but semantic keys and values are inputs to the editing procedure. |
| EMMET, *A Unified Framework for Model Editing* | Findings of EMNLP 2024 | Unifies equality-constrained ROME and least-squares MEMIT under preservation–memorization; derives batched equality-constrained edits, reported up to 10,000 edits. | Use exact linear constraints for authored interfaces and state transitions. Rank/conditioning and feasibility must be explicit. |
| WISE | NeurIPS 2024 | Keeps pretrained knowledge in a main memory and edits a side memory, with a learned router and knowledge sharding. | Separate immutable stem logic and mutable memory. A trained semantic router cannot be silently assumed under no-training constraints. |
| AlphaEdit | ICLR 2025 | Projects edits into the null space associated with retained knowledge to limit interference. | Protect declared anchors/subspaces. A finite or approximate protected space does not establish preservation on every possible input. |
| MEMOIR | NeurIPS 2025 | Uses a residual parameter module, sparse activation masks and relevance matching to separate sequential updates. | Give each knowledge/skill family an editable partition and route only relevant events to it. |
| NMKE, *Edit Less, Achieve More* | NeurIPS 2025 | Distinguishes knowledge-general and knowledge-specific neurons, using attribution and dynamic sparse masks. | Keep shared stem features separate from cell-specific edits; count the change surface. |
| UniEdit | NeurIPS 2025 Datasets and Benchmarks | Broadens knowledge editing evaluation across domains and multi-hop neighborhood effects. | Test paraphrases, neighboring facts and induced consequences, not only exact edit prompts. |
| NeuralDB, *Scaling Knowledge Editing in LLMs to 100,000 Facts with Neural KV Database* | ICLR 2026 | Adds an explicit in-layer neural KV database and non-linear gated retrieval; reports batch tests on pretrained GPT2-XL, GPT-J and Llama-3, including scaling to 100,000 facts. | The most direct precedent for a dedicated editable memory module; 100,000 edited facts are not 100,000 newly learned general-purpose skills. |
| MoEEdit | ICLR 2026 | Protects router inputs using per-expert null-space updates and a block-structured solve to avoid routing shifts. | Cell specialization requires router-stability tests as well as edited expert tests. |
| SUIT | ICLR 2026 | Constrains key and value construction to edit-relevant feature subspaces. | Subject/relation/action/state fields should have explicit separation; isolate the actual edit target. |
| DiKE | ICLR 2026 | Decomposes subject representations into target-related and unrelated components; derives a rank-one update and evaluates fine-grained retention. | Changing one relation must preserve other attributes of the same entity, not just unrelated entities. |
| StableEdit, *More Edits, More Stable* | ICML 2026 | Studies running-statistic normalization, ridge regression, bounded update norms and asymptotic orthogonality under its assumptions; introduces warm-up and full whitening. | Track covariance/conditioning and normalize sequential writes. Its guarantee is conditional, not unlimited capacity. |
| M-ORE | ICML 2026 | Uses modality-specific locality statistics and a fixed orthogonal low-rank edit space, with a closed-form Sherman–Morrison recursion. | Keep text, event, image and audio feature statistics separate. Constant per-edit overhead is relative to history length for fixed dimensions. |
| CrispEdit | ICML 2026 | Explicitly constrains capability loss; uses low-curvature projections, Gauss–Newton geometry and K-FAC/matrix-free implementation. | Retention is a task-level constraint, not only a small matrix norm. The published method uses model/gradient information and is not a ready-made from-scratch compiler. |
| *Revisiting Parameter-Based Knowledge Editing in Large Language Models* | ICML 2026 | Reports interference and reasoning collapse in its evaluated settings, with a strong retrieval baseline. | Include simple typed retrieval and immutable-core baselines; do not infer competence from edit success alone. |
| Tracr | NeurIPS 2023 | Compiles human-readable RASP programs into transformers with known computation. | Supports the feasibility of compiling known algorithms into weights. The example programs do not establish a general foundation model. |

## What “closed form” does and does not mean

In ROME, the update insertion is analytic, but Appendix E.5 explicitly computes the desired value vector with Adam (maximum 20 steps). It also estimates second-moment statistics from 100,000 hidden states. MEMIT's Section 4 computes the desired layer residual with gradient descent. Calling either complete pipeline “no optimization, no inference, direct filling of knowledge” would be inaccurate. A CPU implementation is possible in principle, but moving training/optimization from GPU to CPU does not make it direct weight authorship.

Under the strict user request, semantic targets should instead come from explicit specification: typed facts, finite-state transitions, formulas, unit-aware quantities, deterministic inference rules and skill contracts. An authored event schema can then map these into known coordinates. A natural-language parser, visual encoder or general reasoning controller must not be assumed merely because a tensor has the right shape.

## Proposed HCSN-specific transfer principles

This is a design recommendation inferred from the literature, not a claim that the cited papers already implement HCSN.

1. **Stable continuous-time core.** Keep an auditable flow operator, boundary-crossing/reset logic and resource state separate from facts. Use analytic exponential propagation only for a regime in which it is actually exact, such as piecewise-constant input into a linear flow. A stochastic first-passage distribution is not obtained by taking a deterministic threshold crossing formula and renaming it.
2. **Typed associative memory in the model.** Distinguish subject, relation, time/version, modality and cell-role coordinates. Direct writes go into parameterized KV modules, with declared query semantics and explicit no-match behavior. A lookup mechanism can be useful as a stem primitive without being described as general natural-language understanding.
3. **Separate shared and differentiated modules.** Shared stem dynamics and interface definitions are protected; cell specialization occupies disjoint or explicitly overlapping edit spaces. Test whether an expert edit changes the dispatcher, cell identity or cross-cell message semantics.
4. **Parameter-field regularization as a constructive prior.** Use a positive regularizer expressing smoothness, locality or coupling across a specified parameter graph. Boundary constraints plus this regularizer can select a well-defined least-change extension. They do not identify arbitrary unseen semantic behavior from two endpoint examples.
5. **Edit transactions.** Each write records provenance, input coordinates, affected modules, exact/tolerance constraints, expected side effects, retained anchors, condition estimates, before/after evaluations and a reversible delta. Failed constraints leave the prior revision active.
6. **Genuine scale accounting.** Record stored scalar count, bytes, active scalar count per inference, editable scalars, independent construction coefficients, number of installed facts/skills and measured task competence separately. Repeating or padding a small operator into 1B entries does not establish 1B independent learned features.

## A concrete analytic edit for a typed module

This derivation is ordinary linear algebra supplied for implementation, not a quoted theorem from one of the papers.

Let `W` be an `m × d` authored readout. Protected keys are columns of `Kp` (`d × np`), edit keys are columns of `Ke` (`d × ne`), and desired edit outputs are `Ve` (`m × ne`). Let `U` (`d × r`) be an orthonormal basis of the null space of `Kp.T`. All edits of the form

`Delta = B @ U.T`

preserve the protected keys, because `Delta @ Kp = 0`. Set

`X = U.T @ Ke`, `R = Ve - W @ Ke`.

Then solve the small problem

`min_B ||B @ X - R||_F^2 + lambda * ||B||_F^2`.

For `lambda > 0`, the unique solution is

`B = R @ X.T @ inv(X @ X.T + lambda * I)`.

Use a linear solve, not an explicit inverse. With `lambda = 0`, the minimum-norm least-squares solution is `B = R @ pinv(X)`. Exact fit is feasible iff `R = R @ pinv(X) @ X`. With full column rank `X`, any requested outputs are feasible. With rank deficiency, some edits are incompatible. If protected keys span all `d` dimensions, `r = 0`: there is no remaining direction for a nonzero exact-preserving edit.

For a new key `k`, retention has only the local bound `||Delta @ k|| <= ||Delta|| * ||U.T @ k||`. Preserving known anchors does not prove invariance for arbitrary new keys. Multiple nonlinear layers can change future keys; the preservation equation must be checked at the actual deployment interface after the whole model change.

For a fixed feature space and ridge regularizer, a CPU recursive least-squares writer can maintain `A_inverse` and apply a rank-one Sherman–Morrison update. This changes an optimization problem into an analytic incremental solve; it still learns only the supplied input-output constraints and does not create missing target knowledge.

## Evaluation requirements for the stem use case

The repository audit should bind these categories to actual cell/neuron API names rather than inventing a replacement ABI.

| Dimension | Required evidence |
|---|---|
| Direct construction | No optimizer/backprop steps in the weight-writing path; reproducible source-to-tensor build; all values have a declared origin. |
| HCSN dynamics | Agreement with an independent numerical reference, semigroup behavior in the applicable regime, stable long-horizon states, well-defined reset and simultaneous-event semantics. |
| Knowledge edits | New relation correct; old relation replaced; same subject's other attributes retained; unrelated keys retained; contradictory edits explicitly resolved; unknown input does not fabricate a match. |
| Composition | Held-out multi-step chains and action compositions beyond directly installed rows. Exact prompt lookup is reported separately from generalization. |
| Sequential retention | Long edit sequences, order permutations, deletions, corrections, saturation and ill-conditioned keys, including rollback. |
| Cell specialization | Shared stem behavior retained; role-specific operation works; dispatch distribution stable; invalid cross-role operations rejected by the actual interface. |
| Multimodality | Independent modality encoders tested on held-out real data; tensor input support alone is not multimodal understanding. |
| Scale | Real allocated tensors/checkpoints for 0.1B/0.5B/1B, active execution path and measured latency/memory; no padding reported as functional growth. |
| Language and reasoning | External held-out benchmarks, simple retrieval and symbolic baselines, plus contamination checks. Broad claims require this evidence even if the internal controller is non-autoregressive. |
| RSI | A versioned capability improvement survives independent regression, runtime/resource constraints and adversarial task variants. Editing weights by itself is not evidence of recursive self-improvement. |

## Source index (verified URLs)

1. ROME author project / publication confirmation: https://rome.baulab.info/ ; paper https://arxiv.org/pdf/2202.05262 (the PDF is the NeurIPS 2022 paper; not an unpublished citation). Relevant PDF passages: Appendix E.5, printed page 25, value optimization and second moments.
2. MEMIT author project / ICLR 2023 confirmation: https://memit.baulab.info/ ; paper https://arxiv.org/pdf/2210.07229 . Relevant Section 4 residual optimization.
3. EMMET: https://aclanthology.org/2024.findings-emnlp.903/ .
4. WISE: https://proceedings.neurips.cc/paper_files/paper/2024/hash/60960ad78868fce5c165295fbd895060-Abstract-Conference.html .
5. AlphaEdit: https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html .
6. MEMOIR: https://proceedings.neurips.cc/paper_files/paper/2025/hash/809a560bf60984be05180c071c352eaa-Abstract-Conference.html .
7. NMKE: https://proceedings.nips.cc/paper_files/paper/2025/hash/d1bfaf1bbefb344df643997689b46613-Abstract-Conference.html .
8. UniEdit: https://proceedings.neurips.cc/paper_files/paper/2025/hash/6cc6c2be42c838827d2f1d12baa05539-Abstract-Datasets_and_Benchmarks_Track.html .
9. NeuralDB: https://proceedings.iclr.cc/paper_files/paper/2026/hash/73cadd87a4070ad4d836e9cacac22670-Abstract-Conference.html .
10. MoEEdit: https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html .
11. SUIT: https://proceedings.iclr.cc/paper_files/paper/2026/hash/f1cc9432a87ecaa190fef562c409fcbf-Abstract-Conference.html .
12. DiKE: https://proceedings.iclr.cc/paper_files/paper/2026/hash/835ced593e668e39f19c9ad2f4ee5683-Abstract-Conference.html .
13. StableEdit: https://proceedings.mlr.press/v306/ma26f.html .
14. M-ORE: https://proceedings.mlr.press/v306/li26ji.html .
15. CrispEdit: https://proceedings.mlr.press/v306/ikram26a.html .
16. Interference/retention counterevidence: https://proceedings.mlr.press/v306/ren26p.html .
17. Tracr: https://papers.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html ; author page https://deepmind.google/research/publications/22295/ .

