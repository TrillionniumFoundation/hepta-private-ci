# Terminal-bias experiment: independent static review

Reviewer: `/root/weight_space_literature`. This review reads source and the already recorded constructed qualification; it runs no model, optimizer, law reconstruction, test suite, or H request.

## Version inspected

| File | SHA256 |
|---|---|
| PROTOCOL_FROZEN.json | 7f2a2d68df11b48fdaf0221541ef19cb219c59a836f335c7c6699fdb229f3874 |
| exact_sweep.py | 1658f42fe827d513f06d433004e63b68d385e52c021f39af803769247483d60c |
| finite_bias.py | f61f8d23029f40ad6a7109a624f8afee8ade593c2403c5ff30837675ce7a8839 |
| run_bias.py | 3a4eed50f18a633272c0dcfde25d0bc5d05b79d683909458ee8016e26dd3afa8 |
| qualify_sweep.py | 9e0be81dd073469d984e480698091b952b5f4b32c1a8bb3c84b5153578408250 |
| SWEEP_QUALIFICATION.json | 7a713364ed4af67690d3bfd81cebee5e2bc1065a5f9c748b559b208535feb386 |
| vendor/terminal_substitution.py | 1dd1c0c4ea5099ff13c623b0409ad6ee8f4f13f7c5c2be3ae41b53066a3f14d7 |
| vendor/objective.py | c7b632c21d53cdbcf1a9fe75fc1089289f7e76a1ba8b0631e47591cc70789c9d |
| vendor/route_t6.py | bfa7cfa90c0b96d687a0159e2ae446229e4a7e9944fb1d978294036a05ab91e8 |
| vendor/input_binding.py | 56fd1d40b6f49e9186a609116ea991ae68ed9bbe03ffc007dcf5001ff8004f5c |

## Scientific semantics

No material false-acceptance defect was found in the fixed finite-family mathematics or its linkage to the original root-law evaluator.

1. `prepare_law` independently reconstructs all 64 original A root distributions and checks normalized original occupancy, terminal probability mass, stored rewards, fees, eta and reward-roundoff identities before `RootSweep` uses them. These admission checks are necessary premises of the incremental engine; `RootSweep` alone is not a general validator for arbitrary dictionaries.
2. Each occurrence keeps its own incoming probability, posterior, charge, original action and complete law. A new action is shared across the CB class, including across worlds, but the old action is read separately for every occurrence. Consequently, different old A actions within one class are handled correctly.
3. The root table starts from the whole original terminal distribution. Only T6 weighted components are subtracted and replaced. All earlier STOP/submit mass stays in the table. STOP is a real third terminal action with its charge atom; it is not collapsed into a Call/Put sign.
4. The learned and independent laws remain separate complete root mixtures. They are not combined into per-transition adversarial choices. Risk uses exact Fraction arithmetic on these stored-law inputs. Stored-reward primary delta and ideal posterior-law mean are not silently equated: original reconstruction checks their roundoff correction, and final independent replays compare both distributions and metrics.
5. The default class-action cache is empty, so the first assignment correctly visits classes whose old actions differ by occurrence. Later updates telescope exactly; zero-occupancy components and duplicate full policies do not create a numerical objective change. The independent original replay validates all 64 roots for the unchanged projected control, a selected candidate when present, and both BCE controls.
6. The generator uses only prebias features and the original bias. The 159 dyadic offsets and at most 195 threshold-neighbor words form a finite pool; all identities are retained even when decoded action vectors duplicate. Selection uses the exact prescribed development gate, exact 64-root mean, exact distance to original bias, then unsigned F64 word.
7. The code recomputes the original 4x48 W2 matmul and checks all 15,066 original projected p/z and route words before constructing the pool. Final candidate validation parses the full serialized branch, changes only the last eight bytes, recomputes the 4x48 product for every stored hidden row, and invokes the original routing rule. It does not reconstruct prebias by subtracting old bias from a rounded stored logit.

The recorded 384 full-law replays are constructed qualification cases. They are not an additional 384 runs on the actual model or a new holdout.

## Specific engineering finding, pending correction

In the inspected `run_bias.py`, the private shadow cycle applies the candidate word, calls fsync/readback, then restores the original word in the normal path. Its `finally` only closes the descriptor. An ordinary exception between application and inverse write can therefore leave the owned shadow in candidate or partial state; the initial `Evidence.raw` entry still records the original image's hash. The successful-path receipt is accurate, but it does not establish rollback after failure.

The parent accepted this finding before scientific dispatch and plans a narrow helper: restore a known candidate (or a recognized owned-prefix partial write), preserve a known original, reject unknown off-mask bytes or changed length, and record unresolved state. Ordinary exceptions and explicit unknown-image refusal should be checked on synthetic bytes only. No process-crash, SIGKILL, power-loss or cross-process atomicity guarantee should be added. The fixed native transaction subsystem is a separate qualification.

## Pre-execution implementation clarification

The frozen text states F64 addition of the dyadic grid subject to an exact radius four. The code additionally clamps rounded grid endpoints inward to the nearest in-domain representable boundary. Zero offset preserves the original bias word. This should be made explicit in a pre-execution clarification while preserving the original protocol bytes; it is a deterministic serialization rule and must not be described as an outcome-driven candidate adjustment.

## Reporting limits

- Exhaustiveness applies only to the generated finite pool and the actions actually decoded on the admitted platform. Threshold plus/minus one ULP does not prove coverage of every F64 decision cell or of the rounded sigmoid's STOP region.
- The exact root-risk result is conditional on the fixed original law/occupancy/posterior evidence and unchanged prefix. It is not a proof about every original model parameter, every state-local NDU gate, new worlds, or a fresh holdout.
- BCE_CLOSED and BCE_Adam share one scalar surrogate, targets, measure and interval. The primary finite search instead optimizes the full root development gate. A difference between primary search and BCE cannot by itself be attributed to absence versus presence of gradients.
- The bias belongs to a pre-existing separately serialized projected Belief branch. Shared original A weights and all prefix actions remain untouched; this is not a repair of the full encoder/Reset/Continuation-Q system.

A follow-up review should be restricted to the new shadow helper and its exact call site after the pending correction. No further scientific execution is required for this static review.

## Narrow follow-up: finding closed before scientific dispatch

The follow-up inspected only these replacement/additional files:

| File | SHA256 |
|---|---|
| shadow_cycle.py | ad0827b3eff2d069ec9764c8d4ca2391cd41c06200ac07b12cf6247b11450ca4 |
| run_bias.py | cc068a8b49882a3faf5043b9e7202f8e3a917161ec1ee2fe66395c894c70193f |
| PROTOCOL_CLARIFICATION.json | d36ca97a1b231eb1e11346970821e8411999e678ee08082976556d0986dbc50f |
| SHADOW_QUALIFICATION.json | 73927049faaa870eed818443474c480fcffd48db41cbce9a046ca40383314180 |

The helper now places the apply operation and its readback inside a `try/finally`. The finally branch accepts only the exact original image or, after a recorded local write intent, the exact candidate and one of the nine possible prefixes of the final eight-byte write. It restores the latter cases to the original bytes and verifies the result. An unexpected off-mask byte or different length cannot match that known-image set and is preserved with a refusal. Ordinary exceptions remain exceptions after successful restoration; restoration I/O failures cannot produce a successful `restored=True` return.

The runner calls this helper with the complete original and candidate 34,592-byte branch images, closes the descriptor separately, and records a successful arm only after the helper returns. The shadow is registered in the evidence manifest before the cycle and is back at the recorded original image on success. This closes the specific ordinary-exception window identified above within the stated single-owner synchronous scope.

The separately recorded six-case synthetic qualification reports one normal path and three ordinary/known-partial failure paths restored exactly, with two unknown-image paths preserved and refused. The reviewer read that original receipt but did not rerun it. Its scope does not include hard kill, power loss, arbitrary competing writers, or guaranteed recovery after an unrecoverable I/O failure.

The new pre-execution clarification explicitly records inward endpoint clamping and original-word preservation at zero offset. The original protocol bytes and scientific source family remain unchanged. No further blocking issue was found in this narrow follow-up.

During a workspace loss, the original 6,297-byte `SWEEP_QUALIFICATION.json` was recovered from this review's complete earlier tool stdout. Its SHA256 matched `7a713364ed4af67690d3bfd81cebee5e2bc1065a5f9c748b559b208535feb386` exactly. No replacement qualification or scientific run was performed for that recovery.
