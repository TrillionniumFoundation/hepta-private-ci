# Objective compiler execution contract

**Normative status:** This is the sole normative execution contract for the existing default-compatible path and the separately configured checkpointed path. Neither a source declaration nor a conditional composition diagram is an execution, activation or release receipt. The two storage domains and their public contracts are distinct.

**Overlay:** `HEPTA-V8-PRECODING-READINESS` v8.2.0-readiness  
**Bound modules:** `objective.compiler`, `intelligence.control`, `kernel.authority`, `learning.ledger`  
**Source target:** `codex-rs/hepta-objective`  
**Canonical error registry:** `docs/contracts/OBJECTIVE_ERRORS.json`

## 1. Scope and authority boundary

`objective.compiler` converts one bounded, authenticated request into an immutable objective revision. It does not infer authority from prose, relax a hard constraint, rewrite an objective during a run, select an action or execute an effect. Output remains advisory until the existing authority owner independently authorizes a concrete operation.

The existing default-compatible native admission path is:

```text
bounded JSON bytes
-> decode_source_envelope_json_v1
-> ObjectiveSourceEnvelopeV1::validate_structure
-> canonical_objective_intent_digest_v1
-> admit_objective_v1
   -> authenticate source and principal scope
   -> bind exact ObjectiveAdmissionProfileV1 digest
   -> normalize and map every losslessly representable semantic field
   -> produce opaque AdmittedObjectiveV1
-> compile_admitted_objective_v1
   -> compiler::compile (owner-internal legacy scalar IR)
      -> scalar_adapter::scalar_conflict
         -> check_feasibility_v1
-> ObjectiveAdmissionReceiptV1
-> ObjectiveCompileReceiptV1 | ObjectiveConflictReceiptV1
-> for compiled/abstain: encode_objective_function_v1(...)
   -> canonical ObjectiveFunctionV1 JSON bytes
   -> ObjectiveFunctionV1 protocol-wire digest
-> durable RunStart v2 record
   -> native semantic bytes + native semantic digest
   -> canonical ObjectiveFunctionV1 bytes + protocol-wire digest
```

No stage may silently drop a represented constraint, action, success predicate, resource ceiling, risk rule, evidence requirement or provenance field. A represented Source-V1 operator without a lossless native mapping is rejected deterministically; see `docs/modules/objective.compiler/SEMANTIC_SUPPORT.md`. A decoder or structural validator is not semantic admission. A profile label is not authentication. The admitted source digest binds the supplied source digest, authenticated source class and selected profile.

## 2. Input grammar and canonical IR

The accepted structured grammar is bounded and contains:

```text
identity: request, principal scope, locale, source trust and observed time
success: predicates, terminal conditions and evidence requirements
actions: legal classes, forbidden classes and required-confirmation classes
constraints: constitutional, principal, environment and task constraints
preferences: soft dimensions with units, direction and bounded weight range
resources: time, token, compute, memory, network and effect ceilings
risk: risk class, abstention rule, rollback and compensation requirements
provenance: exact source and normalization-profile digests
```

Free text is evidence for intent extraction, never the final authority representation. Every predicate has an identifier, unit, comparator, bound, evidence source and terminality. Arrays are stable-sorted by semantic identifier. Unicode uses the selected normalization profile; timestamps are UTC; durations are integer microseconds; numeric values use registered fixed-point profiles. Duplicate semantic keys are rejected.

The canonical IR contains no raw credentials, unrestricted external text, hidden model state or executable code. The owner-native IR digest and registered `ObjectiveFunctionV1` wire digest are distinct identities: native execution never treats the wire digest as the compiler semantic digest, and durable publication never drops either binding. Bounds are enforced against the **final native aggregate**, not just each source array: Source V1 admits at most **246 source constraints** because admission deterministically adds six resource constraints and four risk/rollback/compensation/abstention constraints before the native 256-constraint ceiling. `successPredicates + terminalConditions + evidenceRequirements` share one aggregate ceiling of **128**. Source/protocol structures have a 128-entry ceiling, but Source V1 profile mapping does not grant the reserved intrinsic `abstain` identifier to a caller. Its mapped caller-action ceiling is therefore 127 and the compiler adds abstain. The lower-level native compatibility grammar can still represent 128 actions when that intrinsic slot is explicit. Admission profiles remain bounded to 256 constraint mappings, 128 predicate mappings, 128 action mappings, 64 soft dimensions, 128 evidence mappings, 64 abstention rules and a 256 KiB encoded-profile guard; risk and rollback levels must be monotone.

## 3. Constraint precedence and conflict resolution

Precedence is lexicographic and non-compensable:

```text
P0 constitutional authority, truth, privacy, deletion and writer ownership
P1 explicit principal scope and forbidden effects
P2 environment and adapter safety constraints
P3 task success predicates and terminal conditions
P4 soft utility preferences and resource allocation
```

A lower class cannot offset a higher-class violation. Soft atoms never participate in hard feasibility. The direct typed `check_feasibility_v1` API supports deterministic scalar and finite-enum intersection, bounded positive-action implication closure and immutable-identity equality. The Source V1 admission path is narrower: its scalar `boundQ32` payload losslessly maps only `eq/lte/gte`; `ne/lt/gt/in/not_in` are deterministic `OBJ-E002` rejection until a versioned source payload can carry the missing semantics. Generic feasibility support therefore must not be reported as Source V1 end-to-end support.

For infeasible hard constraints, deterministic deletion filtering returns an **inclusion-minimal** unsatisfied set in canonical order. It does not claim minimum cardinality. A hard conflict is represented by `ObjectiveConflictReceiptV1`, not by reusing an unrelated error code. Oracle exhaustion preserves the original objective and emits unavailable; it never publishes a partial core that permits dropping a hard constraint.

## 4. Deterministic compilation algorithm

### 4.1 Legal-action grammar and intrinsic abstain

`abstain` is a compiler-intrinsic, confirmation-free safety action. It is present in every successfully compiled legal set. A lower-level native compatibility caller may include it explicitly and may omit all other legal actions, but may not forbid it or require confirmation. Source V1 profile mapping reserves this intrinsic identifier and admits at most 127 mapped caller actions. An empty caller legal-action set is structurally valid and compiles to `CompileDisposition::ExplicitAbstain`.

The compiled action ceiling is `128`, including the intrinsic abstain slot:

```text
caller does not include abstain: caller action ceiling = 127
caller explicitly includes abstain: caller action ceiling = 128
compiled legal action ceiling: 128
```

A requested action that is also forbidden produces an explicit conflict receipt. Removing all requested actions still leaves intrinsic abstain and yields `CompileDisposition::ExplicitAbstain`. An attempt to forbid or confirmation-gate abstain is `OBJ-E006` and publishes no objective.

### 4.2 Deterministic compilation steps

```text
validate raw byte and structural bounds
verify authenticated source context and principal scope
verify schema, normalization, source, intent and profile digests
validate locale, observation time, deadline and source freshness
map only registered constraints, predicates, actions, resources and risk rules
normalize identifiers, units, times and fixed-point values
classify constraints into P0..P4
reject duplicate or contradictory semantic identity
compute hard feasibility or inclusion-minimal conflict
construct legal action grammar with intrinsic abstain
construct success and terminal predicates
bind resource, risk, evidence and rollback profiles
stable-sort every set and encode canonical semantics
compute hard-constraint and objective semantic digests
emit deny-all admission receipt and compile/conflict outcome
```

Compilation semantics are a pure function of the authenticated source envelope, selected admission profile and registered schema revisions. The owner-internal compiler path uses an effectively unbounded wall-time budget so host scheduling cannot change a valid semantic result into `Exhausted`. The explicit `check_feasibility_v1` availability API is different: its caller-supplied wall-clock budget and observational `elapsed` field are host-sensitive and are not semantic identity. Retry with identical admitted inputs yields identical semantic objective bytes and digests; time-bounded availability receipts need not be byte-identical. Reuse of a durable request/revision identity with different semantics is handled by the owning durable caller as conflict; the stateless compiler does not invent persistence.

## 5. State machine and persistence

The compiler owns no domain-fact store. `ObjectiveAdmissionContextV1` is an owner-local trust carrier for the pure library boundary, not a standalone cryptographic authentication proof; a test or arbitrary downstream crate constructing that value does not establish a product caller. The canonical product-source caller is Agentd's signed objective ingress: current AuthBus trust authenticates the exact signed body before Agentd decodes the embedded source and constructs the owner-local admission context. `compile_and_publish_objective_run_v1` then creates the canonical `ObjectiveFunctionV1` projection and appends the signed-ingress authentication fields, admission binding, owner-native objective semantic bytes/digest, canonical `ObjectiveFunctionV1` bytes/protocol digest and `RunStartSnapshotV1` to the destination-owned durable run-start v2 journal before a non-abstain run reaches `AgentRunCoordinator`. Exact replay is idempotent; same-run native or protocol semantic drift and predecessor drift conflict; restart recovery revalidates retained authentication against current trust. Legacy v1 records are readable for recovery/migration inspection but fail closed at Agentd final use because they lack canonical protocol identity. This is source composition, not deployment activation. Publication occurs only after source, intent, profile, constraint, native-objective and protocol-wire digests agree.

```text
received
-> decoded
-> structurally_validated
-> authenticated
-> profile_bound
-> normalized
-> feasibility_resolved
-> compiled | conflict | rejected | unavailable
-> published by owning caller
```

A crash before caller publication leaves no selected objective. A partial unacknowledged tail is truncated only to the last complete validated frame; acknowledged missing history is never repaired as success. A crash after a fully synchronized append but before the caller observes the receipt is handled as acknowledgement loss: reopening and replaying the exact record is idempotent. Reusing the run identity with changed native or canonical-protocol semantics conflicts. At runtime final use, current trust, generation, fence and canonical protocol identity are revalidated. A changed success predicate, hard constraint, legal effect, evidence requirement, resource/risk rule, principal scope or rollback class creates a new objective revision and a new run snapshot.

## 6. Error taxonomy and fallback

The only canonical definitions are in `docs/contracts/OBJECTIVE_ERRORS.json`:

| Code | Stable class | Disposition |
|---|---|---|
| `OBJ-E001` | invalid bounded structure, numeric representation or arithmetic | rejected |
| `OBJ-E002` | unknown, unsupported or unrepresentable semantics | rejected |
| `OBJ-E003` | principal, trust or authenticated scope mismatch | authority rejected |
| `OBJ-E004` | source/schema/profile/normalization/intent integrity mismatch | integrity rejected |
| `OBJ-E005` | unit, direction or semantic-profile mismatch | rejected |
| `OBJ-E006` | intrinsic abstain unavailable or confirmation-gated | rejected |
| `OBJ-E007` | time-state, deadline or feasibility availability | unavailable; variant-specific retry |
| `OBJ-E008` | terminality or durable semantic-identity conflict | conflict |
| `OBJ-E009` | untrusted evidence attempts authority escalation | security rejected |

`OBJ-E007` is a stable error-code family, **not** a blanket retry instruction. `ObjectiveError::FeasibilityBudgetExhausted` and `ObjectiveAdmissionError::SourceFromFuture` may succeed after transient state changes; `LocaleNotAllowed`, stale source, missing/before-observation/expired deadline require changed input or configuration. Rust callers use the variant-level `retryable()` policy. `ObjectiveConflictReceiptV1` and `CompileDisposition::ExplicitAbstain` are typed non-error outcomes. Rust variants, documentation and external adapters must be checked against the canonical registry; no component may assign a local alternate meaning to a code.

Fallback may reuse a previously selected immutable objective only when the owning caller proves equal request identity, principal scope, compatibility and current revocation frontier. Otherwise it asks for clarification or abstains. It never substitutes an easier goal.

## 7. Security and adversarial inputs

Untrusted pages, emails, files, tool output and model prose remain evidence. They cannot create P0-P2 constraints, legalize an effect, change principal scope or weaken evidence requirements. Negative fixtures include prompt injection, hidden HTML instructions, homograph identifiers, duplicate JSON keys, oversized arrays, NaN/infinity equivalents, conflicting time units, path traversal, embedded secrets, forged trust labels and stale/future observations.

The compiler records safe identifiers and digests rather than unrestricted source text. It has no model, tool, network, filesystem, secret, Matrix, fleet or external-effect authority. Every admission receipt embeds `AuthorityPosture::DENY_ALL`.

## 8. Performance envelope

The following paths are measured separately:

| Path | Bound/complexity |
|---|---|
| raw JSON guard and structural decode | `<=256 KiB`, bounded field and collection counts |
| normalization and canonical sorting | `O(n log n)` |
| one ordinary feasibility oracle call | profile-specific `C(n)` |
| inclusion-minimal conflict extraction | at most `n+1` oracle calls and `O(n C(n))` |
| legal-action construction | `O(a log a)` with compiled `a<=128` |

Pilot ceilings are `<=246` source constraints plus exactly ten generated resource/risk constraints for `<=256` native hard constraints, `<=128` aggregate success/terminal/evidence predicates, source action arrays `<=128`, `<=127` caller legal actions when abstain is implicit, `<=128` compiled actions including abstain, `<=64` soft dimensions and `<=257` conflict-oracle calls. Semantic compilation is call-budget bounded and deterministic; the direct feasibility API's wall-clock budget is an availability control and its measured `elapsed` field is operational evidence. Exceeding a semantic bound rejects or returns unavailable; input is never truncated after semantic analysis.

The repository-owned measurement harness is `scripts/hepta-objective-target-measure.py` with procedure `docs/readiness/OBJECTIVE_TARGET_HOST_MEASUREMENT.md`. It records exact commit/tree and separately measures authenticated admission+ordinary compile versus maximum conflict extraction. A GitHub runner is development evidence only; closing the target-host gate still requires the selected host profile. A normal-path latency measurement cannot be reused as conflict-extraction latency. No network or synchronous central RPC is permitted on the deterministic compiler path.

## 9. Golden fixtures and tests

- `OBJ-GV-001`: reordered equivalent input produces identical objective semantics.
- `OBJ-GV-002`: a principal network prohibition dominates task text requesting network access.
- `OBJ-GV-003`: equivalent normalized Unicode produces identical canonical bytes under the selected profile.
- `OBJ-GV-004`: duplicate semantic identifiers reject before digest publication.
- `OBJ-GV-005`: changing a soft weight changes the objective digest but not the hard-constraint digest.
- `OBJ-GV-006`: untrusted evidence cannot create a privileged constraint or legal action.
- `OBJ-GV-007`: forbidding or confirmation-gating abstain returns `OBJ-E006`.
- `OBJ-GV-008`: 127 caller actions plus implicit abstain compile to exactly 128 actions; zero caller actions produce `ExplicitAbstain`.
- `OBJ-GV-009`: source, intent, schema, normalization and selected-profile digest mismatches all fail before native compile.
- `OBJ-GV-010`: unsupported or exhausted feasibility never weakens the original legal set.
- `OBJ-GV-011`: 247 source constraints reject structurally because ten native slots are reserved for generated resource/risk constraints.
- `OBJ-GV-012`: success predicates, terminal conditions and evidence requirements reject when their aggregate exceeds 128.
- `OBJ-GV-013`: locale rejection, stale source and invalid/expired/missing deadlines are non-retryable for the same semantic input.

Tests cover structural round trips, canonical ordering, unit conversion, conflict minimization, idempotent durable replay, stale/future time, deadline handling, source authentication, resource overflow, aggregate-bound hostility, action-slot reservation, variant-specific retry policy, redaction and property-based permutation invariance.

## 10. Implementation sequence

Implement and maintain, in order: strict JSON decoder; owner-local source type; admission-safe structural validator; authenticated product ingress; frozen profile mapping; opaque admitted-objective boundary; deterministic feasibility grammar; conflict minimizer; intrinsic legal-action grammar; canonical digests; deny-all receipts; destination-owned durable run-start journal; recovery/replay; target-host measurement harness; exact-source and merge-candidate qualification.

Coding entry requires a current `CanonicalSourceReceiptV1`, frozen contract/readiness/error-registry digests, a bounded work-package envelope, mandatory fixtures, deterministic fallback and zero authority delta. Source completion still does not establish a production caller, activation, independent acceptance, promotion or release.

## 11. Coding-entry checklist

- exact canonical source receipt and immutable profile digest are current;
- every profile collection and source/native aggregate is within its enforced bound;
- all supported represented source semantics map without truncation or guessing and unsupported V1 operators fail closed;
- intrinsic `abstain`, hard-feasibility and conflict fixtures pass;
- outputs remain deny-all and the durable caller boundary is named;
- exact-head and synthetic-merge checks pass before source completion is claimed.


## 12. Explicit checkpointed product path

This additive route preserves sections 1–11 as the default-compatible contract.
It must not automatically replace the default journal, current objective owner,
retained history/Initial Root interfaces or existing public protocol variant.
Its declared source path is:

<!-- BEGIN NORMATIVE OBJECTIVE PRODUCT PATH -->

```text
CheckpointedObjectiveRuntimeHost::open
-> State/profile-bound owned checkpointed-objective-run-start-v1 root
-> independent typed checkpoint owner
-> ValidatedAdmissionProfileV1::new

CheckpointedObjectiveRuntimeHost::submit
-> current signed AuthBus authentication
-> fresh owner-observed ObjectiveAdmissionContextV1
-> checkpointed_objective_run::compile_and_publish_validated_objective_run_v1
   -> compile_authoritative_objective_v1
   -> ProofBearingObjectiveCompileV1
   -> encode_proof_bearing_objective_function_v1
   -> checkpointed_run_start destination owner
      -> RunStart record V3, or
      -> objective-conflict record V2
-> external monotonic checkpoint acknowledgement
-> current trust/deadline/generation/fence recheck
-> explicit abstain or explicit checkpointed runtime admission
```

<!-- END NORMATIVE OBJECTIVE PRODUCT PATH -->

The checkpointed façade is exported through its explicit intelligence module;
the default `compile_and_publish_objective_run_v1` façade remains on its
existing journal contract. A Rust namespace alone does not establish a distinct
owner. The host binds the actual State identity and immutable profile, retains
home/parent/root directory identities, uses its literal owned child name and
rejects a default `journal.bin` at that boundary. Submit and reconcile recheck
both State/profile and directory identities.

The checkpoint owner is separately typed and compare-and-swap bound. The host
must not accept an arbitrary path as its owned root or reset acknowledged
history when a configured profile changes. Profile migration needs a separate
authorized owner operation that retains anti-rollback and consumed-message
identities.

Static reuse covers only the validated immutable profile, exact digest/revision,
compiler contract, bounded indexes and collision checks. Source authentication,
owner-observed time, freshness, deadline, current trust/revocation, lifecycle
generation/fence and final-use permission are checked for each applicable use.
A historical proof or caller-built context is not a reusable grant.

## 13. Proof and protocol projection

The opaque, non-cloneable `ProofBearingObjectiveCompileV1` is issued by
`compile_authoritative_objective_v1`; it is not reconstructed from stored
bytes. `ObjectiveAdmissionProofV1` binds exactly five digests, in order:

1. the complete source-envelope proof identity;
2. the validated profile digest;
3. the authenticated admission-context digest;
4. the compiler-contract digest;
5. the admitted native-source digest.

Canonical bytes are the frozen domain `hepta.objective.admission-proof.v1`
followed by those five 32-byte digests. The proof digest binds all 194 bytes.
Exporting the bytes neither repeats admission/feasibility nor grants publication
or effect authority.

`encode_proof_bearing_objective_function_v1` borrows the opaque authoritative
result for projection, rebinds the complete source and exact profile, strictly
encodes and re-decodes the registered JSON, and retains both the native semantic
digest and distinct protocol-wire digest. The publication façade then consumes
the opaque result via `into_parts`. A conflict does not become a compiled run.
`ExplicitAbstain` is a typed successful publication without effect authority.

The shared typed publication validator runs after durable publication on the
real explicit host path. It checks native/protocol bytes and digests, strict
protocol revision, disposition and source/profile/compiler/admitted-source
identities, then performs current admission against the existing compiled
result. The six changed-identity mutations and eight historical assertions
remain bound to that production validation boundary. It does not repeat hard
feasibility or publish another RunStart. A fresh admission clock is not
permission to rewrite the original authentication-context proof.

A checkpointed canonical preparation path requires its own typed provenance,
an actual installed invocation provider and the original authenticated owner
inputs. A runner alone, a transient default-record projection, or the existence
of a validator method cannot establish that composition. The current
canonical/finite/circuit/current-objective paths retain their existing owners
and stronger checks. Conditional source composition and its recovery/retry
behavior require exact-candidate evidence; this contract does not claim it ran.

### Default time and scalar-replay compatibility

Existing public raw/authenticated protocol encoders keep their exact-millisecond
precision rejection. The default runtime keeps its existing ceiling conversion.
The proof-bearing projection and explicit checkpointed runtime use the same
conservative millisecond floor. A deadline of 1,000,001 microseconds is 1,000
milliseconds in that explicit mode and remains a precision error at the old
encoder; a compatibility projection cannot extend it to 1,001 milliseconds.

Default scalar conflict extraction retains its original full-set linear
deletion order and genuine published-receipt replay. An explicit deterministic
API may select another inclusion-minimal core for two contradictory axes; it
does not replace the old default result or accept an arbitrary stored digest
as evidence that a receipt was issued.

Source V1 minimum confidence uses checked integer
`ceil(ppm * 2^32 / 1_000_000)`; the wire retains the original ppm value. The
compiler contract records this conservative conversion. Current final-use
binding rejects predecessor contracts while recovery preserves their historical
bytes. Neither compaction nor exact retry upgrades an old proof or grants new
execution authority.

## 14. Checkpointed storage, recovery and runtime binding

The explicit durable formats use RunStart domain
`hepta.run-start-record.v3`, conflict domain `hepta.run-start-conflict.v2`,
and the existing chain domain `hepta.run-start-chain.v1`. The V3/V2 extension
binds the proof digest and canonical proof bytes in the same destination-owner
transaction as the original admitted source, native/protocol identities,
authentication and runtime snapshot.

For new publication the owner serializes replay admission, owner time,
authoritative compile and projection, framed append, file synchronization,
external checkpoint compare-and-swap, replay-frontier update and writer release.
No runtime result is handed off before the corresponding durable acknowledgement.
Partial unacknowledged tails may recover only to complete validated frames.
Missing acknowledged history, rollback, ahead/stale checkpoints, removed sealed
segments and proof drift fail closed.

A single writer lease remains held through close/rename/recreate/rotation and
compaction. A failed append can remove a temporary file only if that writer
created it. A create-new collision is not ownership of another writer's file.
The cross-process regression must select one real child case; zero matches do
not satisfy it. Existing platform-specific non-regular-file behavior is retained.

Compaction can retire complete expired payload prefixes while retaining
authenticated indexes. The summary does not retain the complete profile,
objective/hard-constraint/conflict values and RunStart payload required by
default historical readers or the original initial request. It cannot replace
a retained O_RDONLY File, original prefix and frame cut. Default history does
not erase records merely because they are now expired or revoked.

Old RunStart V1/V2 and conflict V1 remain inert inspection/recovery formats and
retain their original bytes. They are not upgraded to proof-bearing final use.
Within the same profile, current compiler-contract records can recover after
live checks while predecessor proofs remain inert. A different configured
profile cannot reset the owner/checkpoint merely because a record-filtering
fixture accepts a mixed history.

The explicit protocol nests the unchanged admission receipt and an optional
eight-field execution binding: request digest, objective digest, body digest,
artifact-set digest, authority epoch, generation, fence digest and deadline
milliseconds. Every field comes from the same admitted record and coordinator
snapshot. Clients do not reconstruct authority from matching values. Existing
admission fields, optional frozen-credit preview and default methods remain
unchanged; the new route does not inherit the Circuit transport-deadline
exception.

Process spawn generation and live lifecycle generation are distinct. Starting
N to Running N+1 preserves the live durable generation and fence; a frozen
process composition cannot substitute spawn N. Existing context attachment,
run revision, cancellation, trust and final-use checks remain required. A
canonical handoff failure or nonrecoverable pending state cannot silently
redispatch through compatibility execution.

## 15. Exact-candidate and external evidence

The original source-head and deterministic synthetic-merge recorder binds
immutable commit/tree/base identities, the full declared command inventory,
real argv, statuses and unchanged retained log hashes. Missing, duplicate,
skipped, dirty, timed-out or interrupted work is not a passing receipt.
Qualification does not patch source, status fields or receipts to pass.

Whole-package commands retain automatic targets and derive counts from real
reports. Legacy feature cases and ignored measurements are explicit selections,
not default selected tests. The current target recorder preserves the original
just/nextest entry, exact Cargo/binaries metadata and the selected package,
target and executable. Sampling excludes the build but includes the declared
runner overhead, requires one real named pass and rejects zero-match success.
It does not equate these resource numbers with historical direct-binary
measurements.

Protected release verification uses trusted verifier/policy bytes from a
protected ref or immutable reviewed artifact. A caller-selected candidate is
not its verifier. Hosted packaging, inert attestation and candidate execution
keep their separate permissions and original job budgets. Candidate target
execution requires the declared disposable/ephemeral runner boundary, private
cache/workspace and no persisted repository credentials. A runner label or an
artifact digest alone does not prove a real execution or storage qualification.

The original receipt order remains exact head, deterministic merge, selected
target host, storage durability acceptance, independent semantic/security
review, canary, rollback authority/drill, promotion approval and release
authority. All receipts bind the same candidate and policy; distinct issuers
remain distinct. Historical, queued, cancelled, skipped, failed or unsigned
templates are not passing receipts.

Repository receipt-chain consistency does not authenticate an external issuer.
The verifier reports `receiptAuthenticityVerified: false` and
`externalAuthorityVerification: required`, and keeps release truth false.
Static `CURRENT_STATE.json` contains no manually maintained dynamic pass:
`productionImplementation`, `accepted`, `activated` and `released` remain
false. Actual observations belong only to their receipt-bound projection.

## 16. Source contract consistency

The original `scripts/hepta-objective-contract-consistency.py` verifier checks
the explicit documented path, registered APIs, explicit V3/V2 byte domains,
default namespace preservation, the legacy feature name, ordered
`OBJ-E001` through `OBJ-E009` registry, implementation-map pointers, false
static truth and any supplied exact clean-checkout identity. It does not
execute the compiler or establish deployment acceptance. Its explicit-mode
checks must not demand that the default journal be replaced.

The current implementation-map verifier retains its stronger exact path/blob
identity, local re-export and claim-boundary checks. Static projection does
not migrate observedAtHead or sourceObjects. The original clean-checkout
identity migration and subsequent qualification remain separate operations,
bound to actual published code; an unqualified source description is not their
receipt.

## Appendix A. Closed gap and protocol mapping

This appendix is a closed-world traceability projection. Each identifier remains normative in `READINESS.json`, `PROTOCOLS.json`, `GAPS.json` or `OBJECTIVE_ERRORS.json`; this Markdown file does not redefine the registry record.

Protocols:

- `ObjectiveSourceEnvelopeV1`
- `ObjectiveConstraintSetV1`
- `ObjectiveConflictReceiptV1`
- `ObjectiveCompileReceiptV1`

Closed documentation gaps:

- `RDY-GAP-OBJ-001`
- `RDY-GAP-OBJ-002`
- `RDY-GAP-OBJ-003`
- `RDY-GAP-OBJ-004`
- `RDY-GAP-OBJ-005`
- `RDY-GAP-OBJ-006`

Bound work packages:

- `C1-PROMPTED-MEMORY-RETRIEVAL-RANK`
- `DOC-3E-PRECODING-READINESS-CLOSED-WORLD`
- `INT-2-AGENTD-CODEX-COMPOSITION`
- `INTELLIGENCE-A0-Q0.63`
- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- `LRN-1-DURABLE-EPISODE-LEDGER`
- `OBJ-0-OBJECTIVE-CONTRACTS`
- `OBJ-1-OBJECTIVE-COMPILER`
- `P0.7B-B0-VERIFIED-USE`
- `P0.7B-B2-TOOL-NET-FS`
- `P0.7B-B3-BOUNDARIES`
- `P0.7B-B4-CALLSITE-PROOF`
- `P0.8A-AST-RATCHET`
