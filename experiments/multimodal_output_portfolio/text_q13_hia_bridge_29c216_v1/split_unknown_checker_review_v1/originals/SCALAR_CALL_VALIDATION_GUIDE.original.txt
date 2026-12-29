# Explicit supplied-ELF scalar-call proof profile

The supplied-artifact verifier now has an explicit bounded cross-function
profile:
`hia.safe-core.unsigned-straight-line-acyclic-calls.supplied-elf.x86_64.v1`.
Select the artifact layout `hia.scalar-calls.elf.v1` together with unsigned
`profile_version=2`. The existing single-function v1, v2 and v3 defaults retain
their original admission boundaries.

## Admitted source and final artifact

| Boundary | Admitted scope |
| --- | --- |
| Source | Primitive Core v8 or v9 with exactly one explicit exported entry |
| Function graph | Two to four reachable functions, no recursive cycle |
| Function bodies | Exactly one block per function; return or trap terminator |
| Values | `u8`, `u16`, `u32`, `u64`, `usize`, `bool`; one scalar result |
| Effects | Pure computation and explicit trap only |
| Arguments | Up to six scalar arguments per function |
| Source budget | At most 64 operations, including at most 32 call sites |
| Expanded reference | At most 256 scalar operations and 128 call expansions |
| Machine image | Closed x86-64 ELF shared library, exact function and relocation inventory, one exported wrapper and the reviewed nonreturning abort import |

The verifier constructs an independent call-by-value source meaning. Each
invocation receives a fresh lexical environment. All arguments are resolved
before parameter binding; every result receives a new private name. Repeated
calls to the same helper and names that resemble verifier-generated identifiers
remain independent. A callee trap terminates its complete caller invocation.
This source expansion is part of the trusted checker implementation. It is not
invoked by the assembler, and the checker does not call the producer to decide
whether supplied bytes are correct.

The ELF binder extends the existing closed loader profile only for this explicit
layout. Every internal function and the entry wrapper must partition the whole
text exactly, object relocations must be resolved to the same final bytes, and
all calls must target reviewed internal symbols or the same immediate-bound
abort slot. Existing loader, dynamic lookup, memory permission and RELRO checks
still apply.

The independent machine model tracks the stack of actual call sites. A repeated
helper call is distinguished by its active call context. A return must restore
the exact active return address; recursion, an invalid return, or a cycle within
the same context is rejected. All stack accesses and final SysV preservation
remain subject to the original obligations. If every machine path faults, the
checker retains empty terminal coverage and reports the failing obligation with
a counterexample instead of manufacturing a terminal result.

## Proof meaning

The original five obligations remain: a satisfiable caller contract, no machine
memory-bound violation, SysV stack alignment and saved-register preservation,
terminal-model coverage for all inputs, and Core-to-final-image return/abort and
caller-byte equivalence. Scalar ABI input words are symbolic 64-bit values,
including arbitrary high bits for narrower source types. Passing reports bind
the original Core, supplied object, final image, checker source and solver
identities.

The checked property is for the complete exported invocation. It does not create
independent reusable proofs for arbitrary external callers of an internal
function. It excludes source branches, loops, recursive calls, multiple results,
borrowed and owned memory, signed integers, floating point, SIMD and concurrency.
The Python source-call expansion, machine and ELF models, Core verifier and
pinned Z3 implementation remain trusted. Hardware, loader and live-stack
assumptions remain. The profile does not prove those implementations correct and
does not authorize loading, execution or adoption.

## Explicit use

Supply a Core source and its already-produced object and final ELF bytes:

```sh
python3 -B tools/check_hia_safe_core.py \
  --source source.hepta --object candidate.o --image candidate.so \
  --profile-version 2 --artifact-layout hia.scalar-calls.elf.v1 \
  --output /tmp/hia-scalar-calls-proof-new
```

The output must be a new directory. The command captures immutable inputs,
retains SMT queries and the final report, and returns
`smt_validated_not_executed` only after all obligations pass. No compiler,
linker or generated machine code is invoked by this check command.

The library entry point takes the same exact supplied bytes:

```python
from hepta.hia_safe_core import SCALAR_CALL_LAYOUT, validate_safe_core_artifact

proof = validate_safe_core_artifact(
    core, object_bytes, final_bytes,
    profile_version=2, artifact_layout=SCALAR_CALL_LAYOUT,
)
```

## Agent discovery and the remaining tool boundary

`hia_describe` publishes this guide and a separate machine-readable
`scalar_call_validation` resource in the manifest and backend section. Read the
server-issued artifact references with `hia_read`. The metadata binds the actual
checker source, profile, limits, solver requirement, explicit Python arguments
and source-checkout CLI command. Discovery does not run the solver or candidate.

The direct Linux x86-64 Agent backend additionally issues the distinct
`validation_scalar_calls` profile. Its metadata reports
`available_via_hia_verify=true` and includes the actual server-issued
`agent_validation_profile` reference and `agent_validation_profile_artifact`.
Read that artifact before selecting it. The unchanged `validation` reference
continues to reject multiple-function machine proofs. Other backend selections
do not receive the new Agent profile; their discovery still describes the
standalone Python/CLI interface without claiming that `hia_verify` can use it.

Use `hia_verify` with the issued `agent_validation_profile`, exactly
`claims=["lowering_refinement"]`, `base_program=null`, and the existing
`native_artifact` subject containing the candidate's retained shared-image and
build-receipt references. Do not add `artifact_layout` to the wire subject: that
field is still rejected. The profile binds the fixed scalar-call layout itself.
The method is `independent_scalar_call_supplied_elf_validation` and the service
profile is `hia.agent.safe-core.scalar-calls-supplied-elf.x86_64.v1`.

The service independently consumes the exact raw checker result, five ordered
obligations, solver/model identities, original Core, all retained object/final
bytes, actual explicit export and call metadata, and retained query bytes.
Replaying a verification after a service restart checks those bindings again.
The export comes from the original explicit `exports` list, including when it
is the last function in source order; an internal helper cannot replace it.
Standalone JSON reports are not Agent-issued verification receipts.

To require this native refinement during evaluation and adoption, freeze an
objective whose `required_claims` includes `lowering_refinement`, retain the
separate Core admission receipt, and supply the exact new native proof receipt.
Evaluation and adoption consume the scoped receipt again under the existing
artifact, context, workload, budget and conditional slot gates. A missing,
unsupported, refuted, late, or rebound proof cannot satisfy that required claim.
The default objective still requires only Core admission. Neither discovery nor
the proof receipt alone grants loading, execution or adoption authority.

This addition does not prove that a changed v8/v9 call program is equivalent to
a baseline: candidate-Core-to-machine refinement and baseline equivalence are
separate claims. Resources, loops, recursion, and whole-compiler correctness
remain outside this finite profile. A release also needs the matching runtime
catalog and installed source pins; changing source does not deploy a worker.

## Adversarial controls and CI

The explicit Agent integration gate is
`python -B tools/run_hia_unittest_gate.py tests.test_hia_agent_scalar_call_proof`.
It covers verification, a fresh service's exact replay, evaluation, adoption and
an authorized consumer invocation, with the exported function last in source
order. Negative controls reject reordered or transplanted scope, changed query
and final bytes, incomplete or late proof results, resources, loops, recursive
calls, multiple exports and the old profile's attempted use with calls. A
self-consistent emitter defect passes same-implementation encoding equality
but is independently refuted and cannot satisfy the evaluation gate. Missing or
rebound proof at adoption leaves the slot unchanged.

Set `HIA_AGENT_SCALAR_CALL_EVIDENCE` to an empty output directory to retain each
test's issued artifacts, closed state snapshot, exact tool records and source
identity. These are audit observations; copying a state directory does not
preserve its original physical custody or grant replay or execution authority.
The formal workflow runs this strict, no-skip gate and uploads the raw evidence.

`tests.test_hia_safe_core_calls` covers repeated helpers at every admitted scalar
width, four nested functions with an entry last in source order, six permuted
arguments, checked narrowing and unconditional callee traps. It compares 256
source inputs against the independent ordinary Core VM and exercises identifier
capture and empty-callee expansion limits.
The pre-existing direct-call symbolic encoder is also exercised in a unit-level
all-input source-expansion comparison for seven examples; a mutated expansion
must yield a replayed counterexample. That encoder interprets original calls
directly and does not use this expansion as its source meaning. Its older public
v1-v7 proof contract remains unchanged and still refuses the original v8/v9
sources; this internal formula crosscheck does not grant that public profile a
new source-version qualification.

Joint mutations of both object and final image change a shared callee's add into
subtraction and redirect a stack store beyond the available caller stack. They
must fail semantic or memory obligations with a counterexample, after exact ELF
binding. A separately relocated recursive machine call passes object/image
identity and is then rejected by the machine call-context model. Default-profile,
source-recursion, extra-function and branching-source controls remain negative.
The formal workflow retains successful supplied artifacts, refuted artifacts,
queries, counterexamples and structural rejections.

```sh
python3 -B tools/run_hia_unittest_gate.py tests.test_hia_safe_core_calls
```
