# One prospective safe-action Q-only compilation

This plan applies to one compilation attempt on the original TRAIN64 reference. The full optimal-map/native-domain impossibility certificates and the three failed charges ablations are already known; the charge ablations have now independently passed read-only verification under plan `30e918227d02a55cb00e8a4a10cc676672c82197900a91106ffce55bbdcd910b`, result `ab3cdf70fc25dd41fc39637d2075829c5ad972a3546e944157a38f6e5a8acd3a`. This is training-domain construction, not a new holdout or a new representation benchmark. No fresh64 data enters the inputs.

The method and its limits are specified in THEOREM.md and PROTOCOL_DRAFT.md. This final plan fixes the implementation choices before safe-set enumeration, root-target selection or optimization. The compiler and all imported mathematical code are frozen together. A separate native execution script will be frozen before any candidate forward call; it may only implement the already fixed qualification below, and may not modify the candidate or select another target.

## Inputs and method

Use only true-trained model `608e4f54...`, fixed environment reference `776d8403...`, original 64 TRAIN schedules and all 32 retained no-op feature extractions under the existing features-v3 directory. The actual feature-reader implementation is **`052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1`**, as bound by its post-format execution freeze; the earlier pre-format source identity is not substituted. Bind the exact source files, binary, extraction request/response bytes, public schedules and reference. The original audit result `0cd5ee7a...bbb5` contains all 29,215 states.

The exact independent simplex-box DP implementation is copied unchanged from the successful independent TRAIN64 audit v2. Every cached hidden word must be finite and have magnitude at most one; every baseline action must be legal; every probability row must intersect the simplex. The native graph, endpoint bands and represented fees remain fixed.

Compute baseline value bounds and each one-step baseline advantage. The baseline action is exactly safe by identity. For two terminal actions use their common-posterior signed-reward difference. All other nonbaseline actions are safe only when the exact lower advantage is nonnegative. Across the 64 roots choose the single legal continuation or existing best fixed terminal with the largest strictly positive exact advantage lower bound; tie by TRAIN ordinal then action index. If none exists, report that condition and perform no solve or forward.

For every state and every unsafe action, require it to score below the baseline action. At the chosen root additionally require the selected positive action to beat every legal opponent. Immutable-terminal comparisons use the actual `(score,-index)` order. All variable-score comparisons use a final margin `delta=2^-20` plus `n_Q*2^-35` for native score rounding. The LP uses internal margin `2*delta` with the same rounding allowance; serialization acceptance uses the original delta. These values do not change after execution.

Only the three Q affine rows and biases (147 words) may change. Preserve the other 4,177 neural words, encoder, Belief, T/C/physical metadata and all non-network fields. Require exact Linf displacement at most16 and L1 at most128, biases included. This implies every new absolute Q coefficient is below17 and justifies the precomputed 97-operation error allowance.

## Single optimizer call and exact gate

After enumerating the full safe sets, write their byte pins, exact row descriptions, hidden words and the one selected root target to SAFE_SET_AND_TARGET_SEAL.json with optimizer_calls_before_seal=0. Build the exact-F64 sparse coefficients and downward-rounded RHS. Save the actual numerical matrix, RHS, objective and bounds before solving.

Call SciPy `linprog` **once**, method `highs-ds`, minimize L1 through147 auxiliary absolute-value variables. Options: presolve=true, time_limit=60 seconds, primal and dual feasibility tolerance1e-9, threads1, parallel=false. Set the numerical-library thread environment to1. No prior LP/FISTA candidate is used as a warm start. Save complete solver output including available primal/dual arrays and library versions. Infeasible/timeout/numerical status alone is not a rigorous impossibility proof. No alternate target, menu, retry or relaxation follows this call.

If the solver produces a finite proposal, perform one F64 addition to each of the147 original parameters, serialize, reload and compare actual words. Evaluate every final original-delta inequality in exact Fraction arithmetic and save all residuals. Check exact budgets and protected model fields. Numerical L1 minimization is not called exact optimality or L0 minimality.

Only result status **EXACT_PROPOSAL_REQUIRES_NATIVE**, with eligible_for_native=true, unchanged input pins and the complete exact gate true, authorizes the next evaluation. An exit code0 by itself does not. Any other status retains its evidence and stops this candidate's progression.

## Already fixed native qualification, if eligible

Freeze the one accepted candidate's exact bytes and a native runner before execution. Use the unchanged reference reader `136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf`, implementation `67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b`. Compare against the true-trained checkpoint in the fixed32 pairs covering all64 original TRAIN worlds. Complete and retain all pairs including refusals. No new world, subset choice or second candidate is permitted.

Independently verify each observed native action belongs to the frozen safe set, the target root chooses its prescribed action, all fixed Belief score words/graph data remain identical, and the exact parameter allowlist holds. Rebuild actual full-policy values and coupled differences from cached graphs. Report the external safe-set proof, exact serialized gate, native all-state gate, actual root gain and any unresolved states separately. Require actual native all-state acceptance for native qualification; never substitute a positive mean. The reference edit fee is zero and no live pointer is changed.

## Budget and preservation

Compilation: one existing ROG CPU,2GiB address space, parent CPU180 seconds, wall240 seconds, outer process timeout270 seconds. The solver's60-second time limit is nested within this phase. One new isolated directory and create-only outputs prevent silent overwrite. Recheck all input/source bytes before and after. The pure algebra controls already passed once in0.0012 seconds with zero model/data/optimizer/entropy calls; those controls are not benchmark-quality evidence.

Native qualification is a separate bounded phase, with32 calls at the reader's existing30-second mathematical budget and8MiB output limit per call. Its runner must separately enforce parent and child limits, capture output caps, reserve artifact space and reap only its own subprocesses on failure. Exact candidate/target and source freeze occur before the first call. Large raw evidence remains on ROG; compact manifests, certificates and receipts return.

Retain all failures. The earlier unknown read-only metadata job is not retried and does not represent this new scientific compiler. All experiment timestamps are actual UTC timestamps; the directory's20261204 suffix is a session identifier, not a claim about start time.
