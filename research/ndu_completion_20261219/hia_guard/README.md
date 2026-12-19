# Isolated HIA completion-mask and budget-guard audit

Date: 2026-12-19. Research evidence only; no adoption or selected-generation change.

## Result

The installed HIA provider accepted a real primitive Core v1 program, independently issued its scoped Core-admission receipt, and emitted a Linux x86-64 shared artifact with the direct HIA backend. The emitted program was not executed. A subsequent encoding-check/native-refinement request was accepted, but its original job could not be observed to a confirmed terminal result; those claims remain UNKNOWN.

This establishes an available isolated import → Core verification → direct shared emission path for this particular integer kernel. It does not establish HIA model training, tensor execution, semantic multimodal completion, general native correctness, or a production integration.

## Kernel contract

Entry: admissible_actions(completed_mask: u8, required_mask: u8, budget: u64, spent: u64, refine_cost: u64, emit_cost: u64) -> u8.

The result is an action bit mask: 1 permits Emit, 2 permits Refine, 3 permits both, and 0 permits neither. It is a pure guard; it neither spends budget nor emits content.

If spent > budget, the result is 0. Otherwise let remaining = budget - spent:

- Emit is permitted exactly when (completed_mask & required_mask) == required_mask and emit_cost <= remaining.
- Refine is permitted exactly when refine_cost > 0, refine_cost <= remaining, and emit_cost <= remaining - refine_cost.

All subtractions use int.sub.checked and occur only after the guarding comparison. The program uses five acyclic blocks, 20 operations, one exported function, six scalar ABI words, and no allocation, loan, foreign call, floating point, or loop. This is within the discovered unsigned scalar acyclic profile's declared structural limits.

This contract prevents arithmetic overflow by checking subtraction capacity instead of adding spent + refine_cost + emit_cost. The producer-level mathematical argument is simple: budget >= spent makes the first difference representable; the second difference executes only when remaining >= refine_cost. Core admission checks legal program structure and effects; it does not by itself prove this application-level argument.

Completion bits are caller-supplied observations. The kernel does not infer or validate whether a text/audio/image/video output is semantically complete. A caller may conventionally use bits 0–3 for these modalities, but this kernel does not impose that meaning. An empty required mask is vacuously complete, and extra completed bits are ignored.

Refine eligibility is only the immediate fixed-cost reserve condition. The completion-aware NDU solver must still establish future terminal feasibility, remaining depth, successor validity, and optimal utility. No horizon argument is included: the caller must conjoin its depth/termination check. In particular, a returned Refine bit is not proof that a future complete output exists. The positive refine-cost requirement excludes a zero-cost budget loop, but this guard has no control over the external caller's state update.

## Exact retained identities

| Item | SHA-256 |
| --- | --- |
| Installed catalog | 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8 |
| Source UTF-8 artifact | d5d49cc7ae7a82dbea53c241c8bd162398df4fbaebc5626f4fcb94f7b2ac0466 |
| Canonical admitted Core | 233d66df8737b88a46371ba5a1ef05d9d248355b2225de62c0b77389eb44589c |
| Frozen context | 2f62244ab00202daf960491e3a54a8e7f58637ba0f6bd8764489cf16a3f3ba68 |
| Core-admission receipt | d40b11c808324168743f033fb7a48bbeec72fe121eb280188b715d01ffd0a1ea |
| Shared native artifact | 68ef3e9df9d4bb8eb4ccc66afca31baeadae74de5667ba2694788bb43f431164 |
| Build receipt | 60d766e9f144c2bb0e30a7b5e6d3e194ed6325495eb01b3d9d25becd30c986f2 |
| Workload artifact | c4f5c8f1fddd260a8ac7b5a2ff3b1c6cedfcec2ceb679e8ebeaf23dab151dfe5 |

The local canonical file was read back from the exact candidate artifact and its SHA-256 independently recomputed to match. The pretty source and canonical Core differ only by their accepted representation/canonicalization.

Native artifact reference: hia://artifacts/8237551003af40e8bb12662166e285f7, id a-73d6df3e8916407fb5e64cd3ecee8e7b.

## Evidence and limitations

The complete scoped proof record is retained in evidence/core-verify-response.json; do not copy its proved status without its subject, property, profile, assumptions, checker, and unproved obligations. It reports core_admission only, with method hepta.hia_program.verify_program. Its execution_authority_granted and global_safety_proved fields are false.

The emit receipt reports codegen_backend=hia-direct, llvm_codegen_used=false, external_assembler_used=false, linker_used=true, native_execution_observed=false, and adopted=false. Code generation is not execution or a workload pass.

workload.json retains 18 intended boundary cases, with independently calculated expected result masks, including incomplete and complete masks, exhausted budget, invalid spent > budget, zero refine cost, zero emit cost, and u64::MAX arithmetic boundaries. These cases were retained in the context; they were NOT evaluated. No workload success rate or timing is claimed.

The separate native verification request asked for encoding_check and lowering_refinement against the exact emitted artifact/build receipt under the discovered validation profile. It was accepted as x230 job 1a28d8f5230-774e-7fa8, request key ndu-ec2b-completion-native-verify-v1, request SHA-256 49c8f2f54328d1dc0df12d54f2d9e9b02b3d4b2377b35deebdeb998da8007ed6. Observing that original job returned FileNotFoundError for its retained job directory. Repeating the identical HIA request/key returned HIA_OPERATION_UNKNOWN and instructed observation of the same identity. No replacement job/key was allocated. The request, acceptance, process-status failure and recovery result are all retained in evidence/.

Therefore encoding_check and independent native lowering_refinement are unconfirmed, not proved and not refuted. The discovered refinement profile is limited to an unsigned scalar acyclic single-function shared ELF model, and even a future successful result would leave checker/solver soundness, complete hardware ISA correspondence, real caller/loader validity, external resource exhaustion and side channels open.

Root repeated read-only observation of the same original x230 job before final
publication. The retained job directory was still missing; see
evidence/native-verify-final-observation.json. No replacement execution was
launched, and UNKNOWN remains the appropriate status.

## Operational scope

The normal administrator-installed profiles were used without changes. effective_config discovery reported host capability flags; those were not treated as execution permission. All HIA actions used published retained artifact/profile identities. We did not call evaluate, adopt, rollback, change selected generations, modify runtime authorization, or load the emitted artifact.

The assembly grammar's original asynchronous observation could not be recovered, so the program was authored in the independently read, normative primitive Core JSON subset. This is actual accepted HIA Core, not invented assembly syntax.

The frozen objective uses artifact_bytes with required core_admission and encoding_check. No optimization or superiority claim is made; because encoding_check remains unknown, the objective is not reported as fulfilled. The cost policy explicitly leaves external model/discovery costs unknown and external_costs_complete=false.

## Next concrete step

Recover the exact original native-verification observation through the normal provider. If the provider cannot restore that retained operation, keep the native proof open and investigate the job-observation durability issue through normal runtime maintenance. Do not relabel emit success as proof. Production wiring remains a separate change: the Rust owner and completion-aware solver must remain the authority for fresh feedback, full future feasibility, remaining horizon and atomic budget updates.
