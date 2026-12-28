# HCL1 Core loan and scalar module linker

This is an additive Linux x86-64 static linking profile. Its checked-in HIA program parses ELF objects, checks complete typed interfaces, resolves imports, validates relocations, lays out the image and emits executable bytes. Python transports retained bytes and verifies selected executable identities. It does not perform object admission, linking, relocation resolution or entry code generation at runtime.

The original selfhost compiler and existing linker profiles remain unchanged. The new linker is an application compiled by the original native compiler. Its source has 32 functions, 588 blocks and 2,704 operations, with at most 16 block parameters. Compilation retains the original 128-function, 1,536-block, 8,192-operation, 1 MiB source/output/workspace and 8 MiB stack limits. The link application's separate limits remain the original ELF linker application's 8 MiB input, 8 MiB output and 16 MiB workspace.

## Complete typed interface

HCL1 objects are produced by the separate Core loan module object producer. ELF e_flags contain the little-endian bytes HCL1. Boundary parameters are integer scalars, bool, readbuf or mutbuf; results are one scalar or void. Module-private owned buffers retain the original mmap/munmap lowering. Owned buffers, chains and returned loans do not cross an object boundary.

Every global function name encodes its complete interface:

    .hia_core_loan_v1.m{module_length:04x}{module}f{function_length:04x}{function}p{argc:02x}{each_parameter:02x}r{result:02x}e{effects:02x}

The complete name is at most 128 bytes. Lengths and type/effect numbers use canonical lowercase hexadecimal. Module and function identifiers use ASCII letters/underscore initially and may also contain digits thereafter.

Type codes are u64=1, usize=2, u32=3, u8=4, bool=5, readbuf=6, mutbuf=7, u16=10, i64=11, isize=12, i32=13, i8=14 and i16=15. A result code of zero means void. Codes 8 (buffer), 9 (chain) and 16 (unit) are excluded from the boundary. Effects are alloc=1, read=2, write=4 and trap=8; the exact mask is 0..15. The same module/function identity cannot appear with different parameter, result or effect declarations.

All public definitions point to an exact 13-byte wrapper:

    55 48 89 e5 e8 <signed rel32> c9 31 c0 c3

Its target is an earlier body in the same object's text. Every export wrapper follows every wrapper target in its object. The wrapper uses the original internal Core ABI: RDI points to 16-byte logical argument slots and RSI points to the result area. Scalars occupy the first eight bytes of their slot. Loans occupy a pointer word and a length word. A scalar result occupies the first result word; void leaves the result area untouched. RAX is zero on wrapper return and does not carry the Core scalar result.

This profile requires at least one public definition per object, one module namespace per object, distinct module namespaces, strong function definitions and an acyclic module import graph. Every declared import must resolve, including an unused declaration. Weak symbols, ABS/COMMON storage and mutable allocated sections are refused. Original ELF section/range/property checks remain in force. All cross-module relocations must be R_X86_64_PLT32 with addend -4, an E8 call opcode immediately before the imm32, and a strong typed function target. Relocation fields must fit their source section, not overlap, and have representable displacement.

These mechanical checks do not turn arbitrary ELF bytes or a typed-name marker into proof of valid Core ownership. Execution must bind the original verified complete Core, interface-preserving module mapping, exact qualified producer and linker, retained sources and exact object bytes. The module graph prevents cross-module recursion; the full source build must also retain the complete graph's resource and stack analysis.

## Link input

The input begins with four little-endian u64 words:

| Offset | Field |
| --- | --- |
| 0 | Eight-byte mode magic |
| 8 | Object count, 1..64 |
| 16 | Complete typed entry name length, 1..128 |
| 24 | Version, exactly 1 |

The exact entry name follows at byte 32. Then each object is a u64 byte length followed by that complete ELF object. There are no trailing bytes.

- Callable mode magic is HIACLLN1.
- Stdio mode magic is HIACLSN1.

The native linker itself uses the existing source/output/workspace three-buffer entry. Invalid input returns 0xffffffff; inadequate output or workspace returns 0xfffffffe. It never changes its source. Rejection leaves the entire caller output unchanged. Success changes only the returned prefix and preserves the output tail. Workspace is private scratch and is not a rollback result.

## Callable output

The image is a static ET_EXEC with fixed virtual base 0x400000, RX code, an empty RW data segment and a non-executable stack declaration. It has no interpreter or libc dependency. Object text starts at file offset 256. The OS entry at offset 232 contains UD2: process startup cannot invent caller loan authority.

A host that already owns and bounds its buffers may load the image and invoke the descriptor's exact wrapper offset using RDI/RSI and 16-byte slots. The image is not a six-register byte wrapper. The 256-byte descriptor is outside the ELF image and outside its mapped segments.

## Stdio output

Stdio mode accepts only a typed (readbuf, mutbuf, mutbuf) -> u32 entry. Object text starts at offset 1024, after the syscall entry template. It runs directly under the Linux kernel without a host launcher, Python, a dynamic loader or libc.

The entry accepts no command-line arguments. It maps three private 1 MiB regions for stdin, output and scratch, reads stdin to EOF with one byte of overflow detection, constructs three complete 16-byte pointer/length slots and an independent result area, then calls the typed wrapper with RDI and RSI. It interprets the returned u32 as an output length, 0xffffffff as invalid input or 0xfffffffe as capacity refusal. Successful stdout contains exactly the selected output prefix. Read/write loops retry EINTR; partial writes are completed. The process inherits the parent's SIGPIPE disposition.

| Exit | Meaning |
| ---: | --- |
| 0 | Entry succeeded and output was fully written |
| 2 | Entry returned invalid input |
| 3 | Stdin exceeded 1 MiB, entry refused capacity, or result exceeded output capacity |
| 4 | mmap, read or write failed |
| 64 | Extra command-line argument |

The new entry template is authored by the generator and emitted by HIA. No host assembler or Python ELF construction runs in the link path. A stdio process is one bounded invocation; storage/service persistence belongs to the caller's explicit serialized state protocol. It is not a network server or automatic secret-lifetime abstraction.

## Result descriptor

The native return is the complete ELF image followed by 256 bytes containing 32 little-endian u64 values. Callers must remove the descriptor before saving the process executable.

| Word | Value |
| ---: | --- |
| 0 | HIACLAB1 callable or HIACLSB1 stdio |
| 1 | Version 1 |
| 2 | ELF byte length, excluding descriptor |
| 3 | OS entry file offset 232 |
| 4 | Typed wrapper file offset |
| 5 | Wrapper length 13 |
| 6 | First object text offset, 256 or 1024 |
| 7 | End of RX text |
| 8 | Parameter count |
| 9 | Slot stride 16 |
| 10 | Result type code |
| 11 | Exact effect mask |
| 12..27 | Sixteen parameter codes, unused entries zero |
| 28 | HCL1 ELF flags |
| 29 | Entry object index |
| 30 | Descriptor length 256 |
| 31 | Entry symbol index |

The transport helper linked_descriptor validates descriptor extent and ABI fields, and reports storage_authority_established=false. It is not an independent object or machine-code verifier.

## Build and custody

The feature candidate must include this generator, source, builder, tests and native adapter in its complete source contract, alongside the object producer. Run the original complete cold qualification before using the ordinary builder:

    python -B -m tools.build_hia_core_loan_module_linker \
      --compiler /absolute/feature/B3.image.bin \
      --cold-report /absolute/feature/cold.json \
      --output /absolute/fresh/linker-build

The builder uses the original admit_cold_build and compile_stage. The exact new HIA source must occur in the matching complete source contract. It rechecks the retained source/compiler/cold report/output and the entire source map before publishing its five-field manifest. An older source contract cannot qualify the new builtin. The ordinary builder was also run against the retained original 29ce cold report: it rejected the changed complete source closure before creating its requested output directory.

LinkerImageSelection(manifest_path, expected_manifest_sha256) retains exact manifest/source/image snapshots. It rejects wrong schemas or fields, duplicate keys, bad identities and changed files, including drift hidden by warm image caches. diagnostic() and link() recheck snapshots before and after native execution. An explicit selected executable is trusted code; this selection is not a sandbox or an all-input equivalence proof.

Helpers link_packet(...) and linked_descriptor(...) only serialize and inspect transport. NativeCoreLoanModuleLinker(image, expected_sha256) remains available for explicitly labelled development observations.

## Validation

The initial external-application development validation used the unchanged, fully admitted 29ce compiler with SHA256 31d464eb02a3ae42ddbefdacad0a9aa78a09a291aee3d43021665340b2e474f9. It compiled the new HIA linker under the original limits. This is not a claim that the new feature candidate has completed a matching full-source cold run.

The exact development suite passed 16 methods, 209 native admission/emission calls, 292 calls into linked images and 14 direct ELF process executions, with no errors, failures or skips. It exercises 64 objects, all sixteen argument slots, every scalar/bool type and void, cross-module module-private allocation/zeroing/drop, maximum binary stdin, status and I/O paths, canonical typed names, mismatched interfaces, cycles, weak/ABS/COMMON/RW refusal, malformed wrapper/relocation/extents, exact output publication and manifest/source/image custody.

The callable ELF remains byte-identical to the callable-only prototype for the retained two-object fixture. Complete Core is verified before accepted fixture execution. Rejected mutated objects are never executed.

For normal matching-cold validation:

    export HEPTA_HIA_CORE_LOAN_LINKER_COLD_REPORT=/absolute/feature/cold.json
    export HEPTA_HIA_CORE_LOAN_LINKER_FIXTURE_EVIDENCE=/absolute/fresh/linker-fixture
    PYTHONDONTWRITEBYTECODE=1 python -B -m unittest \
      tests.test_hia_core_loan_module_linker_native

This mode builds both native profiles from the same full-source cold report and invokes strict retained selections. Fixture directories must be fresh. The separate HEPTA_CORE_LOAN_LINKER_DEVELOPMENT mode requires an explicit prototype evidence file, cannot be mixed with cold mode, and never causes a fallback or skip.
