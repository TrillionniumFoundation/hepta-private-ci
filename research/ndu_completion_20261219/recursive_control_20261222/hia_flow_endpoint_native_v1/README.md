# HIA Riccati flow endpoint: retained native qualification

Root independently checked **4,438/4,438** retained-evidence conditions. The original executable returned **194 successful point evaluations and 13 input/domain rejections**, with **27 interval pairs and 243 exact rational containment checks**. This review made zero new target, H, model, exponential or graph calls.

The frozen source uses the existing 128-bit limb helper and the original Hepta direct machine-code backend. Given integer coefficient e, aggregate magnitude z and mass M, it computes signed Q32 outward endpoints of the same bounded Riccati rational flow. It retains the complete numerator, denominator and Euclidean remainder. This entry does not compute exp, infer a conditional law, encode/decode a natural modality or optimize a full graph.

## Original stages

| Stage | Original H job | Result |
| --- | --- | --- |
| Materialize | rog/1a2baf970c1-49c7-3dea | H0, complete/durable, both EOF |
| Emit | rog/1a2bb006aad-49c7-3ec6 | H0, direct backend + GNU linker |
| Native | rog/1a2bb03639d-49c7-3f28 | H0, 207 original returns |

Target ELF: 67,112 bytes, SHA256 2cbe856924652fe0188cb01881f1f8947f4516017791c723c7afa25156902785. The 232-byte public ABI has a 520-byte private scratch allocation. Allocation failure was not forced. The six internal helper calls per successful entry follow the frozen control-flow graph; they were not separately instrumented.

## Exact source and execution identity

SOURCE.json retains all 42 frozen members and the 92-file execution closure, based on Hepta e8e4620c38ddad64a57a8fc54aed027fb85b82b7. The actual bundle has 150 members and retains original requests, start/status text, full streams, all 34 transported outputs, byte journals and failures. Delivery metadata is in DELIVERY.json; concatenate its four ordered UTF-8 parts before parsing. Whole actual: 8,425,902 bytes, SHA256 373989a15b55d2f133b24e3954f743a1e37df26b3ed3145560bf5a13e32fe183.

Root reconstructed every case independently with BigInt, joined all original raw returned bytes, checked complete N/D/R limbs and signed endpoint rounding, and checked original predecessor identities without JavaScript integer rounding. Runtime observations retain the 98 preobserved files and actual additional Python stdlib files separately. Exact before/after metadata and all 43 selector values are retained.

Two original SSH read errors and both initial local-review mistakes remain in the bundle. The earlier word128 experiment's two rounded fingerprint failures remain failures in its original evidence; this successor fixes its own lossless metadata path and does not rewrite that earlier result. Source admission has a separate 1,562-check review.

## Reproduce the retained review

Run `node REVIEW_RETAINED.cjs` in this directory. It only reads the saved evidence and computes the independent integer comparisons; it never invokes the native target, compiler, runtime host or a model. The command is supplied for reuse; Root ran the equivalent stored function once in the tool JavaScript runtime, not this Node wrapper.

These finite observations qualify the stated arithmetic entry and recorded stage contracts. They do not prove universal backend refinement, memory safety of an entire language, a natural multimodal model, physical costs or the full global optimization problem.
