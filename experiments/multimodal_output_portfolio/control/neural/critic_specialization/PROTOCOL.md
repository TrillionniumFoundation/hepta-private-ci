# Frozen critic specialization v1

## Purpose and fixed scope

This no-training experiment tests a concrete alternative to the free-query counterfactual. All twelve residual-v1 generators/adapters and their old critics stay frozen. Exact feature repetitions and stage constants are removed from the first critic affine layer. Control-v2 and its data are unchanged.

Use fresh seed940101 IID512 and seed940202 OOD512, the original sixty/four clean factor support. Run all seeds11/23/37, both cores and both latest/initial_only arms. There is no fitting, hyperparameter choice, checkpoint selection, gate or follow-up data-dependent expansion. The frozen v1 fixed path is only a comparator; it is not reselected on the new data.

## Algebraic transformation

The old critic is255->8->5 with Tanh after its first layer. Features are four12-dimensional latents, four48-dimensional core tuples, eight decoder summaries, four counts/2, and remaining-budget/B, depth/2, .01. Whenever f=R*psi+c, the first layer W*f+b becomes (W*R)*psi+(b+W*c). Tanh and the second layer remain unchanged. This is real-arithmetic algebra on the specified feature subspace, not bitwise float32 equivalence or all-machine-input proof.

At root all four latent/core copies coincide. Unique features are one latent12, its core48 and the original eight summaries:68. Sum old duplicate coefficient blocks; copy summaries; fold counts/budget/depth/price constants into bias. Root becomes68->8->5, costing584 dense MAC.

After first action m, branch m is updated and the other three coincide. Unique features are updated branch60, unchanged branch60 and summaries8:128. Specialize coefficients and tail constants separately for each m. Each terminal is128->8->5, costing1064 dense MAC. Retain four terminal copies and execute only the relevant one. Report all4905 registered specialized parameters versus4186 old parameters, as well as lower executed MAC.

Transform first-layer parameters in float64 then cast to float32; copy the second layer. Tail constants use the same float32 tensor operations as the original feature builder. Retain weights, shapes, constants, source/transformed hashes and transformation accounting. No optimization steps occur.

## Virtual and actual ledgers

Preserve old virtual budget features/masks:2080 per queried stage. Terminal virtual remaining is25184-10368-2080-action_cost[m]. STOP is first in argmax ties. Virtual costs remain conservative relative to actual compressed costs; the policy is not retuned to lower fees.

Actual initial MAC10368, actions[3504,3504,3600,5328], kappa=.01/18336, hard cap25184 remain fixed. Specialized root costs584, terminal1064 only after a first action: immediate STOP costs10952; a nonempty path pays1648 query MAC. All Linear calls are metered. Feature construction, scalar/special operations, memory and parameter transformation are not total-FLOP claims. Separate synchronized phase timing from MAC; no automatic end-to-end speedup follows.

## Evaluations and evidence

Evaluate legacy, specialized and frozen-v1 fixed on both splits from independent initial state copies. Executors receive no true targets. Targets score outputs afterward.

Retain actual raw scores, query masks, compact68/128 features, first-action specialization identity, virtual/actual ledgers, traces, modality losses and utility. Paired numerical arrays use explicit policy axis [legacy,specialized], retaining every value while compressing duplicate data. For every query reconstruct original255 features and require exact equality to the original feature builder at that state.

In a separately metered diagnostic phase, evaluate the old critic on reconstructed features from specialized execution. Compare scores and argmax with the actual compressed query on the same state. Diagnostic old-critic execution is additional paid experiment work, never free deployment work.

Preserve every score/argmax/trace disagreement. Matching old/new traces should give a net difference equal to query-price saving within observed arithmetic. Divergent traces retain both outcomes; never force legacy actions or call that outcome pure fee savings. Decompose every gap into quality, action cost and query fee. The old selected fixed path is not the strongest fixed policy newly selected on these splits.

## Execution and binding

CUDA mandatory;90-second cooperative source work bound and separate provider timeout. Bind the same original/residual sources, result/manifests and checkpoint SHA/size used by control-v2. Use weights_only loading; verify all frozen tensors before/after. Retain partial results/logs on any failure. Commit source/protocol before execution.

Output result.json, twelve transformed-controller checkpoints,24 compressed evidence files and a SHA256/size manifest. No recursive NDU, human utility, general weight-training replacement, foundation-model scaling or global optimality claim follows.

Invocation:

    python run_specialization.py --base-source run_neural_portfolio.py --residual-source run_residual_refinement.py --base-results ORIGINAL_DIRECTORY --residual-results RESIDUAL_DIRECTORY --protocol PROTOCOL.md --output specialization_outputs --request-id FROZEN_REQUEST_ID --max-seconds 90
