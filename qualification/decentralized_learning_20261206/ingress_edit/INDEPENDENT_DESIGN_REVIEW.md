# Independent design review before HCSN ingress fitting

**Assessment: the frozen design is suitable for the declared mechanism comparison.** This review examined the complete source and protocol before running its fit or fresh evaluation. It did not fit a head, execute the HCSN forward/adjoint, generate fresh episodes, or inspect any result from this new experiment. It reconstructed only the declared random initializer gains to confirm that all six baseline gain pairs lie inside the stated search box. Results remain unknown.

## Reviewed source identity

| File | SHA256 |
|---|---|
| engine.py | `02f9f4eb69e9320325087f6af39b449c4790f86a7bdea836ff68d8ba8bcf19cb` |
| run_study.py | `dabb2fde712cccd9f01c2325d85721f80cd3623606ba2ed4c6f4fd2187e5f5f4` |
| PROTOCOL.md | `ee5a7ea473770832351a3212272dde9db16f72545e2f670b41846be8de706965` |
| UPSTREAM.json | `5e769f0994f15592509ec7e97762c8f2bd0af1761fb0f2d70429522be1e29912` |
| fetch_sources.py | `6081d166c5cd4817f34f9948ff08800209d92dfa1b1ea630d444ea4ec97ffb3e` |

This file's own hash is intentionally omitted here. The execution's source identity and subsequent Git commit bind it. The source loader checks both the Git blob hash and SHA256 for all seven upstream files at commit `951e6f06b6b5a0595a3714df7767426f8e71c546` before importing them. Publication before fit, followed by publication of fitted candidates before fresh access, must be established by the actual Git operations; a 40-character `fit_commit` argument alone does not establish remote publication.

## What is controlled

The comparison preserves eight Cells, 28 probability coordinates per Cell, the original transition/reset law, 40 local steps, three-value messages, source input ownership, source/sink self-feedback, and exactly two cross edges from the sources to sink 7. The eight fitted readout coefficients are two affine blocks selected by the sink's own query. The readout never receives source observations directly.

All three search arms operate on the same three-dimensional hidden parameter family: absolute A gain, absolute B gain, and a common shift of the two source biases. This is at most four changed stored scalars, not three stored scalars. Gain signs remain fixed. The original hidden baseline receives the same head-fitting recipe and remains eligible when all proposed edits are worse or violate the B filter.

The protocol explicitly recognizes the diagnosis as development knowledge: the first three template gains and preceding state-probe findings motivated the finite program family. The additional templates 65311, 65317 and 65323 are fixed before fitting. They add evidence about transfer of that fixed family across initializations; they do not convert it into autonomous discovery of an unknown circuit. These are initialized HCSN reservoirs, not language-model or HeptaTrader checkpoints.

## The head objective and the gradient are consistent

For each template the center and scale are computed once from the baseline training features, quantized to FP32, and held fixed for every candidate. With design matrix D(theta), the fitted head minimizes

`J(theta,w) = ||D(theta) w - y||^2 / (2 n) + lambda * w' P w / 2`,

where lambda=1e-6 and P penalizes all six slopes but not the two intercepts. Both query branches have training observations. Positive ridge therefore gives a unique head minimizer: a zero quadratic form forces every slope to zero and then each populated branch's intercept to zero. A fixed positive scale floor avoids division by zero.

At an exact head minimizer, the envelope gradient equals the derivative of this objective with w held fixed. The backward recurrence correctly seeds the sink state from the query-specific affine slope and fixed scale, passes through the original physical adjoint and tanh drive, accumulates both input/bias gradients, and propagates recurrent message dependence. This mathematical argument does not by itself establish numerical derivative accuracy.

The final driver explicitly calls `objective_gradient(..., quantize=False)` for Adam and finite-difference qualification. Thus it differentiates a continuous FP64 surrogate. Proposed candidates are separately rounded to FP32 and selected using actual FP32 deployment predictions. This corrects the earlier ambiguous path that rounded hidden parameters inside the gradient call without differentiating the rounding operation. No straight-through derivative is claimed.

Each of the six templates must pass all six central-difference comparisons, covering three axes and steps 1e-3 and 1e-4 at theta=(4,4,6), for **36 checks** in total. These checks use their declared separate development data. Any failure must stop and preserve the attempt under the original tolerance. Checks at one interior point validate this implementation locally; they do not guarantee optimizer convergence or accurate derivatives at every possible parameter value.

## Equal validation budget does not mean equal compute

Each search arm receives 16 candidate observations on the same 64-row validation set, the same head recipe, the same B-error filter, and the same unchanged baseline fallback. Selection uses the first minimum of combined MSE among candidates whose B validation MSE is at most baseline+0.005. The baseline is considered before proposed candidates, so an exact tie does not replace it.

Program16 supplies a structured prior through 16 fixed points; random16 samples the declared box; adjoint16 uses 16 fixed-hyperparameter projected Adam steps and additional training forwards, backward passes and head solves. These are deliberately different search procedures. Their wall time, numerical work and information from training are not equal. The fixed learning rate and 16-step budget also do not establish that this is the best possible BP configuration.

The driver now rotates method order with `slot % len(METHODS)`, so the three orders each occur twice across six templates. It preserves every completed candidate and trace. Whole-process and method receipts must be reported alongside quality, including qualification and serialization costs where recorded. Costs of discovering the program family, previous failed studies and source retrieval are separate from method execution; no claimed system-wide speedup should silently omit them.

The B threshold is a development selection filter, not a statistical guarantee of retention on arbitrary future tasks. Fresh B outcomes must be reported per template, including regressions, and a fallback must be identified as a fallback rather than a successful hidden edit.

## Runtime and isolation qualification

Before fitting methods, each template compares the new stride=1 forward with the original Network32 on eight development episodes. Both full state arrays are retained. The maximum absolute state difference must be no greater than 2e-5. This measures the alternate sink dot-product reduction path; it is explicitly not a claim of bitwise backend identity.

Cutting either source edge must make the complete sink state bitwise invariant to flipping that source's content. There are two such counterfactual isolation checks per template, with all four resulting sink states retained. Source self-feedback stays current. The original-backend reference forwards have their own counters rather than being omitted from cost.

The stale-message implementation refreshes only the six source values transmitted to sink 7 at the declared stride. All source self-feedback, sink self-feedback and local physical steps remain current. The same arithmetic reduction path is used across strides. Consequently these comparisons vary cross-edge message age, without silently reducing local integration steps or enlarging the state.

## Fresh data and expected coverage

Fresh ID seeds are 195201, 195203, 195209, 195311, 195317 and 195323. Fresh OOD seeds are 205201, 205203, 205209, 205311, 205317 and 205323. Every split has 1024 episodes. The OOD transformation scales A, B and targets by 1.5, leaving the timing and query unchanged.

Six templates times two distributions times four methods (including frozen) times four communication strides produces **192 score rows**, with no fresh head fitting. The same frozen selected candidate is evaluated at strides 1, 2, 4 and 8. The payload arithmetic, 960/480/240/120 bytes per episode, is correct for two edges, three FP32 values, and 40 steps. It does not measure a real WAN, congestion, packet overhead, asynchronous workers or physical deployment throughput.

All 192 rows, selected parameter identities, A/B errors, invariants, source drive ranges, saturation fractions and resource receipts should remain available. Fresh arrays must not choose gains, bias, normalization, ridge, graph, or a new candidate. Comparing the reported method outcomes afterward is permissible reporting, not a license to refit on them.

## Interpretation after execution

A positive result can show that this bounded structural edit improves access to previously encoded information through the existing three-feature path, relative to this frozen baseline and these budgeted comparators. It cannot show that the original sink state contained no A information: the separately replayed state28 evidence already contradicts that stronger explanation.

Changes in source gain and bias can alter both input sensitivity and the dynamical operating region; source drive and saturation diagnostics should distinguish these mechanisms where possible. Better task MSE alone does not identify a unique causal internal mechanism.

This is not a complete reproduction of WeightCode's LLM-directed search, a proof that BP is unnecessary, training of a foundation model, a real cross-user transfer experiment, or a proof of decentralized contribution value. A negative result is still informative about this fixed program family. The protocol correctly keeps production trajectory capture, real worker execution, version-bound adoption, economic verification and consensus obligations open until their own evidence exists.
