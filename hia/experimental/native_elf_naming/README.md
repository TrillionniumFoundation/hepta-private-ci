# Bounded HIA ELF naming

The production entry is `hia/build.py --native-elf-naming hia/native_elf_naming.selection.json`.
The source producer and archive choices remain independent. The native kernel
is an auxiliary compiler input, outside the product module manifest.

## Owned transform

`normalize.hepta` owns canonical ELF admission and output bytes for the pinned
compiler's pure modules and FD policy. Input is ELF64 little-endian x86-64
ET_REL with one executable text section, exactly the null/local-text/global-f0
symbol inventory, closed string tables and a non-executable stack note.
The scalar profile also has one empty relocation section. Unexpected imports,
symbols, flags, layouts, offsets, nonzero padding or relocation payloads fail.
The new symbol must begin with `codex_hia_`, contain only lowercase ASCII
letters, digits and underscores after that prefix, and be 11 through 127 bytes.

The kernel renames the global symbol, reorders the canonical metadata sections
like GNU objcopy, and removes only the scalar profile's proved-empty relocation
section. It copies machine text and symbol values/sizes unchanged. The result
is a six-section ordinary relocatable object, accepted by the existing linker,
archive and Cargo static-consumer gates.

## Borrowed-buffer protocol

The source begins with four little-endian u64 words: version 1, profile (1 for
borrowed-buffer modules, 2 for scalar modules), raw object length, name length.
The name bytes and complete original object follow, with no terminator or
trailing bytes. Input and output are each bounded by 1 MiB. Workspace must be
empty. The caller supplies valid, disjoint borrowed buffers.

The native six-argument entry returns a zero-extended u32 in the host u64.
Success is the number of emitted bytes. INVALID (`0xffffffff`) covers malformed
inputs, nonempty workspace and expanded bounds. SHORT (`0xfffffffe`) means a
valid object has insufficient output capacity. Full input admission precedes
the capacity decision; every refusal leaves output unchanged. Success leaves
the output suffix unchanged, and every call preserves input/workspace.

## Evidence and test roles

`fixtures.py` constructs valid and invalid inputs. It never constructs a
normalized expected output. `validate_kernel.py` executes the real native
shared library and compares bytes with frozen and newly executed GNU objcopy
oracles, including all original objects, both scalar profiles, every short text
alignment, boundary symbol lengths, maximum packets and structural refusals.
It records input, output, surrounding guards and source custody. Its explicit
frozen original inventory describes that experiment only; the production
builder and admissions derive their inventory from the actual toolchain lock.

`build_kernel.py` can build this isolated experiment with an already qualified
locked B3 and records that reuse explicitly. It is not a fresh bootstrap claim.
`validate_observer.py` separately exercises the unchanged official observer and
captures live Linux limits. The production builder instead freshly rebuilds
real B1/B2/B3 and the kernel, and its production budget gate is
`hia/tests/test_native_elf_naming_budget.py`.

The production selection pins the HIA source and contract, emitted object,
its unchanged .text flat image, compiler, observer and observer-driver bytes.
It executes kernel.image.bin through the same official observer's
flat-x86-64 entry. The inspected object has f0 at the start of .text and
no external relocations. Both admissions compare image bytes back to that
object and require ld_invoked=false; the standalone shared-library experiments
above remain independent reference evidence. Python and Cargo
admission bind the actual compilation, complete manifest inventory, request,
returned object, untouched output suffix and exact original resource budgets.
They reject rehashed false assertions as well as byte changes.

## Remaining ownership

Python owns Core verification, framing, selection, files, process supervision
and JSON receipts. The pinned Python observer owns loading and the FFI/syscall
boundary, including copying auxiliary .text unchanged. GNU ld links product
images. The production naming selection also uses the two separately admitted
remainder kernels for source-producer budget-adapter text extraction and the
FD adapter's two-symbol transform with its real PC-relative relocation. No Python-free cold
installation or HIA-owned Agentd main loop is established.

That FD adapter transform has a separate exact nine-section profile, preserves
the relocation and all machine instructions, and retains the existing archive,
static-link, transfer and actual EINTR gates against the original GNU oracle.
