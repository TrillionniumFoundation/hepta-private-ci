# Remaining ELF transforms

These two closed HIA kernels replace the GNU objcopy operations left after
ordinary component naming. They do not change the Hepta pin or claim whole host
exit.

| Kernel | Admitted GNU as input | Output |
| --- | --- | --- |
| fd_rename.hepta | 1,168-byte, nine-section x86-64 ET_REL adapter | 1,176-byte object with both symbols renamed |
| launcher_text.hepta | 960-byte, eight-section x86-64 ET_REL adapter | Its exact 244-byte .text |

Every header, section, symbol, string and padding byte outside variable
instruction text is checked. FD additionally checks its actual call instruction
and preserves the complete R_X86_64_PLT32 relocation: symbol 2, offset 0x8b,
addend -4. Instructions are copied from input, not substituted with embedded
output code. A changed assembler profile fails closed and needs requalification.

The ABI is three borrowed buffers and a zero-extended u32 result. Workspace
must be empty. Output capacity is at most 1 MiB. Success returns the output
size; invalid input returns 0xffffffff and short output returns 0xfffffffe.
Invalid input takes precedence. Rejection leaves output untouched; success
leaves its unused tail untouched. Input/workspace are never modified. The
caller retains allocation, lifetime and exclusivity duties.

## Build and qualify

All outputs must be outside the source checkout.

- build_kernels.py requires --hepta-root, --compiler and --output.
  An optional --producer-selection selects the actual native source CLI.
- test_oracles.py takes repeated --kernel-dir arguments, --oracle-dir and
  --output. GNU objcopy runs only as the independent test oracle.
- test_consumers.py takes --hepta-root, --kernel-dir (ordinary native),
  --artifacts (a current locked full build) and --output.

The exact compiler checkout is ef784f65c50bcc3c72ffffbb715caadcf0f96b44.
The qualified B3 hash is
8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a.
The experimental builder explicitly reuses B3; it does not claim a fresh
bootstrap or change product inventory.

Frozen qualification at base 5bc9e3ff0ab421103dd5aad3d9269537476d7d42
produced identical objects/shared libraries through ordinary native and the
native source CLI. There were 548 fresh independent GNU outputs, including
one mutation at every accepted text byte, and 11,420 actual native calls.
Tests cover all fixed metadata-byte mutations, complete truncation ranges,
every short-output capacity, invalid priority, over-limit buffers, nonempty
workspace and surrounding/tail canaries. Four empty-PATH workers preserve
CPU 10s, address space 256 MiB, stack 8 MiB, file size 16 MiB, FD 32, core 0
and nondumpability.

The consumption experiment reassembles the actual sources, invokes both
kernels through the unchanged pinned observer, passes the new FD object
through the existing HIA archive kernel and GNU ld, and runs the original
127-call FD gate, including static read/write/EINTR processes. Its adapter,
archive and linked library equal the qualified original byte for byte.

The new launcher text generates the original execution ELF exactly. The
sealed executable runs the full source package twice with empty PATH and
returns identical packages. That reference has 83 entries: its 80 pure
modules, FD policy and two existing build auxiliaries. Driver inventory
comes from the actual package, not a fixed module count.

After the launcher disables dumpability, strace shows rlimit pointers but
cannot expand them. Final qualification checks successful set/readback
syscalls and independently queries the real child with prlimit while it
awaits stdin, checking all six soft/hard limits. The prior erroneous
trace-format assertion remains in consumption-v1; consumption-v2 passes.

## Bootstrap and ownership

The production builder compiles both kernels with its actual qualified
ordinary-native B3 before starting the selected component producer. This is
an explicit auxiliary bootstrap phase, never fallback. Product compilation
stays on the selected ordinary/source-CLI path.

Production copies each inspected, pinned object's exact .text into a pinned
kernel.image.bin and invokes the unchanged official observer in
flat-x86-64 mode. Kernel records require ld_invoked=false; Python and Rust
admission bind image bytes back to the original object. This preserves the
six-argument ABI, the original limits and the pre-producer bootstrap order.
The standalone shared-library experiments above retain their historical scope.

The standalone experimental drivers preserve their original reference scope.
The production implementation is in native_elf_remainders_backend.py and
selected through the canonical native_elf_naming.selection.json. Its v5 build
and static-link records bind the real auxiliary compilation, invocation,
original resource limits and exact producer execution image into Python and
Cargo admission. Source producer and archive choices remain independent.
The common native-elf-remainders-budget stage reruns both transformations
under the official observer and witnesses the selected launcher's real limits.

Python still owns Core admission, framing, ELF entry wrapping, file I/O,
custody and receipts, including copying the auxiliary text unchanged. GNU as
assembles the syscall/budget adapters; GNU ld links product images. The budget adapter remains transitional Linux assembly, not HIA.
Removing objcopy does not mean the default CLI, installer, compiler observer
or Agentd runtime has left its host implementation.
