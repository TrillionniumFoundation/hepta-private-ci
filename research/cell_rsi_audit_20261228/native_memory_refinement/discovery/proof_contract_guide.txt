# Reading a HIA proof result

Every element of `hia_verify.result.checks` is a complete
`hepta.hia.agent.proof-result.v1` record. Keep that record intact when displaying,
exporting or consuming a conclusion. This rule applies to `proved`, `refuted`,
`unknown`, `unsupported` and `not_run`.

`proved` means the identified checker established the stated property for the
exact subject, within the stated profile, under the listed assumptions. It does
not establish global safety and does not grant permission to execute or adopt
an artifact. An operation's top-level `completed` means the request ended.

## Discover complete tool schemas before writing a request

Call `hia_describe(section="manifest")`, then read the returned manifest through
`hia_read`. Its `resources.tool_catalog` is an immutable copy of the **exact**
server tool catalog bytes: the artifact SHA-256 equals the returned
`catalog_sha256`. Read every page until `next_cursor` is null and verify that
digest before using the complete JSON document. Each catalog tool has its
original `inputSchema` and `outputSchema`, including every `oneOf`, `allOf`,
conditional requirement, bound, and closed-object rule. No repository checkout
or access to an installed filesystem is needed.

A connector may present a lossy type projection, such as
`unknown & unknown & unknown`, instead of those JSON schemas. That projection
does not replace the server contract. Validate requests and responses against
the discovered catalog; do not guess missing fields or remove constraints to
make a request pass.

The manifest's `resources.verification_examples`, also returned by
`hia_describe(section="examples")`, contains three schema-checked request
templates: `canonical_lowering`, `core_equivalence`, and `emitted_native`.
Each template lists the JSON-pointer fields to bind to complete actual values
returned by `hia_context`, `hia_candidate`, and `hia_emit`. The visibly
`unissued-example-*` references are placeholders; never submit them as issued
identities. Replace the request key with a unique key, then retain that exact
key and body for accepted or unknown recovery. The catalog and profile hashes
in a template belong to this discovered installation.

These are valid request **shapes**, not fabricated proof responses or execution
permissions. The canonical example explicitly asks a lowering claim that the
current profile reports as `unsupported`. Core equivalence requires a non-null
baseline. The emitted-native example binds both the actual native artifact and
its build receipt; its encoding and independent-refinement claims have distinct
meanings and remain subject to the discovered validation profile.

## Fields that carry the conclusion

| Field | Meaning |
| --- | --- |
| `subject` | Exact candidate reference and canonical Core hash, optional exact base reference/hash, immutable context and target profile, plus the selected canonical lowering, Agent plan or native artifact/build receipt |
| `property` | Stable property ID and the actual proposition being checked; `claim` remains the acceptance-policy ID |
| `profile` | Validation profile ID and content hash; the compatibility field `validator` has the same value |
| `domain` | The checker's concrete quantified or bounded domain and its result-specific diagnostic |
| `assumptions` | Explicit premises with stable IDs; an assumption is not a proved obligation |
| `checker` | Method and entry point, installed worker/backend/catalog hashes, Python implementation/version, and actual SMT checker/binding/library hashes when used |
| `unproved_obligations` | Properties left open by this method, distinguishing model-level machine obligations that were checked from complete hardware ISA refinement, caller/loader validity, resources and side channels that remain open |
| `evidence_artifact` | Retained checker evidence, including a complete binding to this result's scope and conclusion |
| `assumptions_artifact` | Retained copy of the exact subject, property, profile, checker and assumptions |
| `global_safety_proved`, `execution_authority_granted` | Always false |

The worker hash identifies the actual installed source inventory, including the
proof contract implementation. It is not a claim that the checkout is clean.
The optional SMT identity names the library and Python binding actually used,
not merely a requested solver version.

## What each existing method establishes

| Method | Positive conclusion | Obligations that remain open |
| --- | --- | --- |
| Core admission | The installed whole-program verifier accepts the exact canonical Core bytes | Soundness of that verifier, behavior relative to a base, native behavior and all external execution assumptions |
| Canonical Core identity | The exact admitted base and candidate bytes are identical; reflexivity under the same Core model | Model soundness, native execution and termination outside the stated profile |
| Complete finite domain | All declared-width inputs in the supported pure scalar acyclic domain have equal return status, values, first trap and Core resource observations | Interpreter/model soundness and every native-level property; a partial enumeration is `unknown` |
| Compositional scalar/effect checking, primitive v1-v7 | `hia.optimization.scalar-effects.v1-v7.v1` checks scalar/effect/first-trap obligations while preserving whole-module interfaces, CFG and ordered resource/call barriers | Checker/solver soundness, unsupported rewrites, native behavior, termination and VM instruction-tick equality |
| [Compositional scalar CFG checking, primitive v8/v9](HIA_SCALAR_CFG_OPTIMIZATION_V8_V9.md) | `hia.optimization.scalar-cfg.v8-v9.v1` checks declared-width scalar rewrites, first traps, simultaneous CFG transfers and every body in an unchanged acyclic scalar call graph; structural loops are supported | Checker/solver soundness, resource-bearing values and returned loans, call/CFG rewrites, native behavior, termination and VM instruction-tick equality |
| [Compositional scalar/resource checking, primitive v8/v9](HIA_V89_COMPOSITIONAL_OPTIMIZATION.md) | `hia.optimization.scalar-resource-relations.v8-v9.v1` checks scalar rewrites under unchanged resource/call barriers and CFG, including exact returned-loan origins, related resource graphs, recursive finite call prefixes and v9 word-memory model obligations | Checker/solver and resource-model soundness, resource/interface rewrites, native behavior, termination and VM instruction-tick equality |
| Independent scalar-call Core equivalence | Every common typed ABI input normally returns the same complete value in the two exact nontrapping primitive v8/v9 call closures | Checker/solver soundness, baseline specification authority, machine refinement and execution cost; only the explicitly selected scalar-call execution profile admits this method |
| Explicit machine choices | The exact plan preserves the checked canonical CFG, value lifetimes and path effects relative to canonical lowering | Correctness of canonical lowering, encoder/relocations and actual hardware execution |
| Canonical lowering refinement | This Agent profile returns `unsupported` | The requested Core-to-machine refinement has not been established |
| Encoding check | Exact retained native bytes and object identity match complete reemission/linkage by the same installed implementation | Common encoder/lowering defects, independent ISA validation, ABI/FFI/loading safety and native resource bounds |
| Independent native refinement | Exact retained shared ELF refines its single-function unsigned scalar acyclic Core in the independent Core/x86/ELF model, with modeled memory bounds, SysV saved state and terminal outcome coverage | Soundness of the models/solver, full hardware ISA refinement, real caller/stack/loader/abort validity, real resource exhaustion and side channels |

A frozen-workload evaluation is observational evidence for those cases. Passing
that workload does not produce an all-input equivalence conclusion. An
`encoding_check` is a same-implementation reconstruction check; it must never be
presented as independent translation validation. The Safe Core validator is
invoked explicitly by `lowering_refinement` with a `native_artifact` subject.
The request must name the exact artifact and its build receipt. Its method is
`independent_safe_core_machine_validation`; canonical-lowering requests still
return `unsupported`, and plan conclusions retain their conditional scope.

### Compositional optimization profiles and backend boundaries

The three compositional profiles are separate admissions selected from both
actual verified programs. The [profile descriptions in the checker](../hepta/hia_optimization.py)
retain the legacy primitive v1-v7 resource boundary; the
[scalar CFG guide](HIA_SCALAR_CFG_OPTIMIZATION_V8_V9.md) and
[resource relation guide](HIA_V89_COMPOSITIONAL_OPTIMIZATION.md) describe the two
explicit primitive v8/v9 profiles. Changing a schema header or rewriting a
retained receipt cannot qualify a different profile. Composite lowering is
outside both modern profiles.

The scalar CFG profile allows scalar trap effects and requires null
returned-loan contracts and an acyclic call graph. Its scalar encodings check
wrapping and checked overflow, signedness, casts and the first specified trap.
The modern resource profile preserves the complete interfaces, formal loan
origins, ordered effects and releases, and allocation-attempt order. Its call
relation covers finite completed recursive call trees without assuming
termination. Valid changes to a loan origin or resource barrier remain outside
this scalar-rewrite relation; invalid programs fail ordinary Core admission.

The v9 word-memory obligations establish the modeled full-u64 range, byte-order
and failed-store relation for unchanged word operations. They are replayed
within the same request budget and do not establish LLVM implementation or
final-machine correctness. The LLVM build path binds the exact candidate,
target, kind, profile and final bytes, with
`backend_refinement_proved: false`. Its compiler, linker, loader and hardware
assumptions remain explicit.

The direct scalar build path separately offers
`machine_validation="safe-core"` for a shared x86-64 artifact within the
existing unsigned, acyclic, single-function final-ELF model. The default
`machine_validation="none"` leaves that obligation open. Neither the direct
build binding nor its optional narrow machine check broadens the Agent's
independent-native-refinement domain below, or proves a general resource,
recursive-call or whole-language backend relation.

## Requesting independent native refinement

Read `validation.independent_native_refinement` in the discovered validation
profile and the `machine_validation_guide` resource. The Agent projection is
`hia.agent.safe-core.scalar-supplied-elf.x86_64.v1`: final shared ELF, one
unsigned scalar acyclic function, and an empty foreign export manifest. The raw
validator's borrowed-buffer support is not exposed through the Agent scalar ABI.
The profile records the raw checker ID and all fixed limits.

After `hia_emit`, request `lowering_refinement` for the returned
`native_artifact` and `build_receipt`. The build receipt retains an immutable
`object_artifact` with the hash of the object actually emitted in that build.
The verifier reads and checks that object, the final ELF and canonical Core.
It never invokes the emitter or linker to manufacture replacement proof inputs.
Object-only output and Core/ELF/instruction shapes outside the model are
`unsupported`; missing or mismatched retained build identities are rejected.

The retained evidence includes the raw validator report, actual solver
binding/library identities, the independent consumer's source inventory and
digest, and immutable SMT query artifacts. A proof requires the exact five
ordered obligations: caller-contract nonvacuity must be `sat`; memory bounds,
SysV state, terminal outcome coverage and Core-to-final return/abort/caller-byte
refinement must each be `unsat`. A concrete violation `sat` produces `refuted`;
an exhausted budget, missing solver or incomplete check remains `unknown`.
Even a last successful query cannot publish `proved` after the deadline.

The scoped native proof can satisfy a required `lowering_refinement` objective
only for that exact native artifact and build receipt. It does not establish
base-to-candidate equivalence or grant adoption/execution authority. Decoder,
Core model and solver soundness, the real loader and caller contract, complete
hardware ISA refinement and resources outside the model remain explicit.

## Changed Core in checked execution modes

The scalar-call, selfhost scalar shared and selfhost scalar leaf execution modes
require a proved baseline-to-candidate `behavior_equivalence` when their canonical
Core differs. Both evaluation and adoption enforce the actual baseline SHA even
if the objective omitted this claim. Same canonical Core keeps its original
acceptance policy. Workload agreement or the candidate's machine proof cannot
substitute for this separate relation.

For scalar calls, `independent_scalar_call_core_equivalence` retains the three
ordered raw SMT2 queries for input-domain nonemptiness, total normal returns on
both sides and equality of complete returned values. Both actual closures use
one typed ABI input list, with no path-intersection premise. Its strict domain
excludes every checked/trapping operation, trap terminal and resource effect;
it never equates different trap codes by collapsing them to abort. Concrete
counterexamples are replayed against both actual Core programs. The original
preparation, solver, replay and identity work share one remaining wall budget.

This method is consumed only for a Core subject with the exact non-null base,
through the existing `validation` resource and claim. Source, solver, raw query
bytes, actual retained programs and the complete scoped conclusion are checked
again on receipt consumption. This is an owned checker execution record, not an
externally supplied SMT certificate that independently proves the checker sound.
The two selfhost u8 modes keep the existing complete finite-domain method. See
[HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md](HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md) for
the exact new Core domain, unchanged inputs and independent open obligations.

## Consumption and recovery

Emission, evaluation and adoption read the server's retained receipt. The server
rechecks the exact candidate and base Core identities, context, target, selected
subject and validation profile. It validates every required scope field and
compares the result against the retained checker conclusion and assumption
record. A rewritten checker identity, weakened assumption, removed obligation,
relabelled status or receipt for another subject cannot satisfy a required claim.

Old receipts without the complete scope are rejected; rerun `hia_verify` under
the installed catalog and profiles with a fresh request key to obtain new
evidence. Cached verification responses are subject to the same scope and
retained-conclusion checks; their original journal records are not rewritten.
Old builds that did not retain the original object cannot gain an independent
machine proof by reemitting an object later; emit a new build under current
discovered identities and verify that build.
Do not patch a
serialized receipt or add a producer-supplied `verified: true`. Use
`E_HIA_PROOF_SCOPE` as a request to regenerate verification evidence, not as
permission to weaken the acceptance objective.

`refuted`, `unknown`, `unsupported` and `not_run` retain their full scope and open
obligations. None can satisfy a required proof. Even a complete `proved` record
is one input to the existing context, workload, resource and conditional
generation/epoch gates.

## Public scalar validator results

The direct Python APIs `validate_translation`, `validate_scalar_calls`,
`validate_bounded_translation`, `validate_scalar_totality` and
`validate_scalar_call_totality` use the same six mandatory concepts:
`subject`, `property`, `profile`, `assumptions`, `checker` and
`unproved_obligations`. Their additive envelope is identified by
`proof_scope_schema: hepta.hia.scalar-proof-scope.v1`; their existing result
schemas and compatibility fields remain available. Every `proved`, `disproved`
and `unknown` result carries this envelope, including invalid input, unsupported
shape, missing solver and exhausted proof budget. Unavailable identities are
explicitly null; an unknown result is not evidence that its requested property
holds.

| Direct API | Exact property and selected subject |
| --- | --- |
| `validate_translation` | All typed arguments preserve return values or the first specified Core trap for the selected before/after functions. |
| `validate_scalar_calls` | The same property for the independently traversed bounded direct-call closures, including the identities of both complete Core programs. |
| `validate_bounded_translation` | Every typed input respects the stated feedback-edge bound, and the candidate preserves the original return values or first trap. The bound is proved separately; it is not an assumption supplied by the producer. Its nested equivalence result also carries its own scope. |
| `validate_scalar_totality` | Every typed input reaches a normal return in the selected acyclic scalar function. |
| `validate_scalar_call_totality` | Every typed input reaches a normal return through the selected bounded direct-call closure. |

Subject hashes come from fresh canonical verification. The existing
`input_sha256` identity uses canonical primitive JSON; incidental JSON whitespace
is not a different primitive program. If canonical verification has not completed,
that canonical subject identity is unavailable. No validator broadens the
qualified Core v1-v7 scalar semantics merely because another Core version parses.
Equivalence of a program that traps remains possible and leaves normal-return
totality open.

`checker` names the actual Python entry point, the enumerated source-file hashes,
the Python implementation/version, and the actual Z3 binding and loaded native
library identities. The source inventory is observed before checking and
rechecked before publishing a proof or counterexample. Missing or changed
identity leaves `unknown` and clears proof claims. This remains a trusted
executable SMT checker; the source inventory does not attest imported memory or
prove the Python/SMT implementation sound. Execution of those bytes and the
absence of concurrent tampering remain explicit assumptions.

These Core queries leave compiler-to-machine refinement, ABI/FFI/loading,
physical resources, other public exports and concurrency outside their
conclusion. They never grant execution authority. Finite workloads and host
checks do not acquire this SMT proof label.

`verify_translation_receipt` and `verify_bounded_translation_receipt` reconstruct
the required query from the current verified programs and require the recomputed
scope. Receipts with missing, broadened or changed scope are rejected, including
changes to the bounded result's nested equivalence scope. Rerun the validator to
replace older unscoped evidence; do not add fields to an old serialized receipt.
