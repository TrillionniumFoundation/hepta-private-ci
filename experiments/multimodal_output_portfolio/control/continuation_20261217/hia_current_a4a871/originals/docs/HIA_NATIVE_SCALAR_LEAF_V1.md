# HIA-owned scalar leaf producer v1

This explicit Python library API invokes one HIA executable to produce a
bounded x86-64 ELF object. It is separate from the hosted scalar leaf producer,
the canonical selfhost backend, and the Agent's existing shared delivery and
execution profiles. It adds no MCP tool or selector.

## Accepted program and plan

The input is one primitive Core function with one unsigned u8 parameter, one
u8 result, no effects, and one straight-line block ending in a return. The
block contains at most 64 operations from this exact set:

- const
- int.add.wrap, int.sub.wrap, int.mul.wrap
- bit.and, bit.or, bit.xor, bit.not

The caller supplies the existing hepta.hia.scalar-leaf-plan.v1 envelope,
profile hepta.hia.pure-u8-sysv-leaf.x86_64.v1, exact Core SHA256, and an explicit
r8, r9, or rdx assignment for every SSA definition. Interference uses inclusive
live intervals: an operand used at an operation cannot share that operation's
destination register, even if this is the operand's last use. Dead values can
share a later definition's register.

The public Core API retains its existing 128-byte ASCII identifier limit.
The native binary frame has its own 192-byte export-name bound, tested directly
without broadening Core admission.

The HIA producer independently validates the serialized frame, references,
register tags, live intervals, operation inventory, constant bounds, reserved
fields, and export name before writing output. The host verifies Core and the
plan's representation and identity; it does not allocate registers, check
live intervals in place of HIA, or select a profitable rewrite.

Version 2 and its immediate forms are explicitly unsupported in this first
profile. There are no branches, calls, memory operations, spills, imports,
signed operations, or automatic plan search. Legacy codegen helper controllers
cannot be composed with this independent producer. The unrelated budget,
slot, and journal owner selectors are not codegen controllers.

The instruction sequence matches the hosted v1 strategy. Values remain in
64-bit registers and represent their low eight bits. The listed wrapping and
bitwise operations preserve that projection. The return masks the entire RAX
to u8. This fact does not extend the accepted operation set.

## Build and invoke

Use a fresh cold report for the complete current source closure. The builder
rejects a predecessor report, a different compiler image, an incomplete
qualification, or changed source. It preserves the existing cold gate and
compiler capacity limits.

    python -B tools/replay_hia_selfhost_cold.py --output /new/cold.json
    python -B tools/build_hia_scalar_leaf_native.py \
      --compiler /new/cold.cold/qualification.evidence/B3.image.bin \
      --cold-report /new/cold.json --output /new/leaf-producer

The second command writes producer-manifest.json, the flat HIA producer image,
the syscall-only ELF executable, and actual compilation receipts. The native
compiler receives the committed HIA source and its explicit selfhost_exec
delivery-header view. Python does not encode the resulting instruction or ELF
bytes. No assembler or linker is used to build this producer.

The public API is:

    from hepta.hia_scalar_leaf_native import emit_native_scalar_leaf

    image = emit_native_scalar_leaf(
        core,
        machine_plan=explicit_v1_plan,
        manifest="/new/leaf-producer/producer-manifest.json",
        manifest_sha256=operator_selected_manifest_sha256,
        timeout_seconds=10.0,
    )

The result exposes object_bytes, text_bytes, core_sha256, input_sha256,
plan_bytes, implementation_sha256, export, profile, target, and producer_receipt.
It is an emission receipt, not a correctness or execution approval.
NativeScalarLeafRejected carries a code and, when available, the actual
process capture. A single finite deadline includes Core admission, source and
executable capture, native work, output inspection, and readback.

The operator pin is explicit on every call. The executable is captured into a
sealed memfd and launched with bounded stdin/stdout/stderr and retained child
ownership. There is no environment-selected producer and no hosted fallback.

## Exact wire contract

All words are unsigned 64-bit little endian. The header is 64 bytes:

| Word | Meaning |
| --- | --- |
| 0 | ASCII HIALFV01 interpreted little endian |
| 1 | Version 1 |
| 2 | Operation count N, 0 through 64 |
| 3 | Returned SSA value ID, 0 through N |
| 4 | Export-name length, 1 through 192 |
| 5 | Parameter register tag |
| 6, 7 | Zero |

Value zero is the parameter. Each 64-byte operation record defines the next
value ID, beginning at one:

| Word | Meaning |
| --- | --- |
| 0 | Opcode: const=1, add=2, sub=3, mul=4, and=5, or=6, xor=7, not=8 |
| 1 | Destination register tag |
| 2 | First argument ID, or zero for const |
| 3 | Second argument ID, or zero for const/not |
| 4 | u8 literal for const, otherwise zero |
| 5, 6, 7 | Zero; future forms are refused |

Register tags are rdx=2, r8=8, and r9=9. Every argument refers to an earlier
value. The export bytes immediately follow the records; the total input
length must match exactly. Names match [A-Za-z_][A-Za-z_0-9]{0,191}, excluding
the existing loader-reserved exports. No trailing bytes are accepted.

The three-buffer HIA ABI requires output and workspace lengths of at least
4096 bytes; larger buffers are accepted while preserving the unused tail.
A successful call returns the actual object length. Invalid frames return
0xffffffff without modifying output; insufficient scratch/output returns
0xfffffffd before frame processing. The host syscall wrapper translates these
into a failed process result rather than emitting an object.

## Output and independent consumption

HIA writes one ELF64 ET_REL for EM_X86_64, one global function, zero undefined
symbols, zero relocations, and a nonexecuting-stack note. The leaf body has no
wrapper call or stack frame.

Consumers must independently link and validate the supplied object and actual
final bytes using LEAF_LAYOUT and validate_safe_core_artifact. The existing
five SMT obligations and whole-image binding remain required. Execution
qualification must separately check the entire live executable mapping before
and after calls and observe the full 64-bit RAX, including dirty upper argument
bits. SELFHOST_SCALAR_LAYOUT and the canonical B04 execution subject are not
interchangeable with this leaf layout.

The tests use the existing GNU ld flags, independent final-byte checker, all
256 u8 inputs, four upper-bit argument patterns, and the owned sealed loader.
They forbid hosted re-emission during native production and independent proof.
Raw frame tests exercise actual HIA admission and private-buffer sentinels.
Run these through the normal strict native gate with the current cold report.

## Source and trust boundaries

The manifest schema is hepta.hia.native-scalar-leaf-producer.v1 and its producer
profile is hepta.hia.native-pure-u8-leaf-producer.x86_64.v1. It binds executable
SHA256/size, flat-image and compiler SHA256, the completed cold-report digest,
and the finite SOURCE_FILES inventory in the adapter. These eleven pinned
sources include the committed HIA producer, compiler, support contract, and
direct host adapter/custody/inspection dependencies. Installed use reads
package-owned resources without a checkout fallback.

This finite manifest inventory is not a proof of the complete transitive
Python implementation. A containing Agent installation must retain its full
installation identity, including the separate controller guards and verifier
dependencies. A contract-file hash alone does not establish that every
transitive file was checked at execution time.

The qualified native compiler and producer are trusted software subjects with
finite qualification evidence. Operator provenance pins are not proofs of
compiler correctness. Final-byte validation concerns the explicitly accepted
payload profile and stated machine/loader assumptions. This API does not
claim whole-language soundness, a security sandbox, an optimizing compiler,
economic net benefit, universal performance superiority, or Agent activation.
