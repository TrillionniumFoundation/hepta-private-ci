# Closed native shared linkage

This experiment replaces the byte transformation performed by the two pure-module
GNU ld calls in `hia/build.py`. The HIA kernel admits a complete ELF object,
computes its GNU hash and loader metadata, and emits every ET_DYN byte. Python
owns source admission, bootstrap orchestration, filesystem transport and evidence.
The experiment has no host linker fallback.

## Exact boundary

Input is the pinned Linux x86-64 compiler's six-section ET_REL object, its
seven-section scalar form with an empty `.rela.text`, or the corresponding
six-section normalized and namespaced object. It contains exactly one public
function, the local text section symbol, one executable text section and the
observed non-executable-stack marker. Raw exports are `f0`; named exports match
`codex_hia_[a-z0-9_]+` and have at most 127 bytes, matching the existing
native ELF naming backend, including digit and underscore initial suffixes.

Admission checks the complete ELF header, exact section records and order, source
string tables, symbol records, function extent and zero alignment padding before
writing output. Undefined or multiple exports, relocation payloads, other
allocated sections, noncanonical padding, unsupported names and trailing bytes
refuse. Machine instructions are preserved; this is not a machine-code verifier.

The preserved GNU invocation is:

```text
ld -m elf_x86_64 -shared -z defs -z noexecstack -z relro -z now --build-id=none --hash-style=gnu INPUT -o OUTPUT
```

Output contains the observed GNU hash, dynamic symbols/strings, identical text,
empty EH-frame section, NOW flags, RELRO segment and non-executable RW stack.
No dynamic dependency, constructor, import, interpreter or writable executable
segment is introduced. The initial compatibility oracle is the actual GNU ld
2.46 used by the frozen repository build; other toolchain layouts require their
own full-byte observation.

## Native implementation and limits

`link_shared.hepta` is the executable implementation. `generate.py` authors
that checked-in HIA source deterministically and is not part of object linkage.
It constructs ordinary format constants, not a cached output file or a GNU
template extracted at runtime.

The borrowed-buffer entry is `f0(readbuf, mutbuf, mutbuf) -> u32`. Input, output
and workspace each retain the original 1 MiB ceiling. The kernel uses 144 private
workspace bytes; a shorter workspace or insufficient output returns
`0xfffffffe`. Invalid input returns `0xffffffff`. Refusal leaves input and
output unchanged; success writes exactly the returned prefix and preserves the
output tail. The input remains unchanged in all cases.

Development execution retains CPU 10 seconds, address space 256 MiB, stack 8 MiB,
output-file size 16 MiB, 32 descriptors, zero core size and nondumpability. The
native validation driver has an actual 20-second wall boundary. No compiler
limit is raised. The original 16-argument CFG-edge limit required splitting
admission into layout, section and symbol functions; the failed earlier source
and its native compiler receipt remain separate evidence.

## Build and qualification

`build_kernel.py` requires the exact clean Hepta pin and builds a real new
B1/B2/B3 chain. All three images must equal the locked compiler SHA256. B3 compiles
both a flat linker image and an ELF object, whose text must be identical. The
flat kernel itself needs no GNU ld. This is a fresh generation build, not a
claim that the complete original cold replay was rerun.

```sh
python3 -B hia/experimental/native_elf_shared/generate.py --hepta-root "$hepta_dir" --check
python3 -B hia/experimental/native_elf_shared/build_kernel.py --hepta-root "$hepta_dir" --output "$fresh_kernel_dir"
```

`validate_kernel.py` consumes an independently frozen, hash-bound inventory of
all raw and namespaced pure-module objects and original GNU outputs. Its expected
shared libraries come from real GNU ld. The existing input fixture constructor
is reused only to create boundary objects; it supplies no expected linked bytes.

Qualification checks every complete original output, input/output/workspace
guards, structural refusals, zero/exact/short capacities, alignment/page/name
boundaries and the original one-MiB ceiling. It performs actual dynamic loading
and symbol resolution, executes independent scalar-zero fixtures, and links the
kernel's own object through HIA before calling that resulting shared library.
Original repository ABI gates and actual Cargo consumers remain separate
required integration evidence.

## Current upstream observation

The locked official revision is
[`ef784f65c50bcc3c72ffffbb715caadcf0f96b44`](https://github.com/TrillionniumFoundation/Hepta/tree/ef784f65c50bcc3c72ffffbb715caadcf0f96b44).
The independently observed current main is
[`a4a87186313f4fbc180702b8977ea5827d979536`](https://github.com/TrillionniumFoundation/Hepta/tree/a4a87186313f4fbc180702b8977ea5827d979536),
tree `c8432e0d2ec2a905ebed4037813cea81f5aab1d4`.

Both revisions' `pyproject.toml` still selects `hepta.cli:hia_main`, and
`tools/build_hia_source_build.py` is byte-identical between them. The current
`hepta/hia_elf_shared_linker_native.py` refers to
`examples/hia_bootstrap/elf_shared_linker.hepta`; that file is absent from the
actual 4,049-file checkout. An actual import resolves the same absent source
path. The existing `elf_static_linker.hepta` emits ET_EXEC and therefore cannot
preserve this shared-library interface. These are source-bound observations,
not a claim that all current upstream native routes have been qualified here.
No upstream source, toolchain pin or cold budget is changed.

## Production integration still required

The next increment will add an independent explicit shared-linker selection to
the repository builder. It must retain the existing source producer, archive
and naming selections; bind the new source, image, recipes, actual input/output
and receipts; reject failed or incomplete selected output; and add strict Cargo
admission rather than relabelling a legacy receipt. Actual process traces must
show that the pure-module ld invocations disappeared.

FD/multiobject linkage, the original B0 bootstrap and other auxiliary shared
linkage remain separate named boundaries. Python bootstrap, source custody,
receipts and file I/O remain present. This experiment does not claim complete
CLI, installer, toolchain or product host exit.
