# Bounded windows for complete shared ELF output

This independent successor preserves the frozen single-buffer prototype and
addresses a production difference: a canonical object of at most 1 MiB can
link to a shared library larger than 1 MiB. HIA returns windows of the complete
output. Each borrowed buffer retains its original 1 MiB ceiling. One restricted
process must perform all windows of one operation; CPU and wall limits must
not restart between windows.

The request supplies the full object extent, output offset and expected total.
HIA checks them, admits the whole object, computes the layout, and writes only
the requested window. The response gives the full artifact length and written
prefix. The caller transports windows in increasing offset order and never
publishes an incomplete artifact.

The first input buffer contains at most 1 MiB. At most 1,024 tail bytes use the
immutable workspace suffix. This covers GNU naming's growth after a bounded
compiler object without enlarging any borrowed buffer. The complete object is
admitted once per native entry; raw objects still cannot exceed 1 MiB. Names
match codex_hia_[a-z0-9_]+, including initial digits and underscores, up to
255 symbol bytes. On the qualified Linux filesystem the 255-byte component
limit already restricts the original builder's libcodex_hia_MODULE.so name
more tightly. Names beyond the earlier native naming backend's 127-byte limit
remain supported when its independent selector is absent.

The admitted one-export layout derives a complete output smaller than 2 MiB.
That is an artifact extent bound, not a larger native call buffer. The pure profile rejects relocations, a second public function, imported
symbols and arbitrary sections. The separate FD packet profile below admits
only the two existing adapters and their one internal policy call. Real GNU ld supplies independent expected output bytes.

HIA owns admission, hash computation, layout and every emitted byte. Python
authoring produces the checked-in source. The runtime observer remains
an explicit transitional Python boundary for byte transport, resource setup,
fixed native calls and receipts. It cannot invoke an emitter or fallback linker.
The host caller checks regular-file sizes before bounded reads, and its cumulative
20-second deadline starts before input custody and is checked after output custody.
The child gets only the remaining time. All windows use one process with the
original 10-second CPU limit; no window can reset either budget.

`validate_kernel.py` compares whole output and arbitrary windows with frozen and
fresh GNU ld oracles, including maximum raw objects and legacy long names.
`validate_failure.py` compiles a separate HIA test fixture with the real B3 image:
it returns the first full window and refuses the second. The caller must retain
only an explicitly partial file, refuse the whole operation, and return no bytes.
This fixture is never a production linker or expected-output implementation.

`hia/build.py --native-elf-shared` selects this kernel for pure modules and
the two closed FD components. Both Python and Cargo admission bind complete
per-call receipts, actual input bytes and the original one-process limits.
A partial kernel experiment does not qualify a complete native library or cold
installation; those gates still require their own original full executions.

## Explicit GNU hash profile

The pure legacy shared links and independent GNU oracles select
--hash-style=gnu. The HIA emitter implements that closed GNU-only layout.
This preserves the frozen GNU 2.46 profile when a distribution configures its
linker to emit both SysV and GNU hash tables by default. Whole-file equality
remains required; no section is stripped or ignored during comparison.

The compiler's B0 seed and auxiliary bootstrap remain separate boundaries.
Native ELF naming emits the `fd_sync` adapter when selected; unselected
adapter routes retain GNU `as`. FD shared linking remains an independent
selection. This change does not modify the locked compiler checkout
or claim that every GNU version has been qualified.

## Closed FD two-object profile

A 32-byte `HIAFDL01` envelope carries a little-endian profile (1 for
`fd_transfer`, 2 for `fd_sync`), adapter byte count and policy byte count,
followed by the exact objects. A zero adapter length selects the raw policy.
The total input retains the original 1 MiB + 1,024-byte ceiling. The driver
only frames original byte strings; the 20-second deadline starts before its
input reads and framing. The native child and its 10-second CPU limit are
unchanged.

HIA checks the entire canonical nine-section adapter layout, every symbol
entry, the exact public/hidden policy names, padding, and one
`R_X86_64_PLT32` relocation with addend -4 at the profile's fixed call site.
It independently admits the canonical policy object, resolves that call to
the policy's actual entry, aligns and concatenates text, and emits the
complete shared ELF. Unsupported sections, unresolved imports, extra or
duplicate exports, unexpected relocation kinds, out-of-range extents and
unknown profiles are refusals before output writes.

FD output preserves the explicit GNU `--hash-style=both` profile, the local
hidden policy function, the single public adapter symbol, `-Bsymbolic`,
RELRO, NOW and a non-executable stack. Raw FD policy output uses the same
both-hash profile without `-Bsymbolic`. Pure modules retain their GNU-only
hash profile. General multi-object linking remains outside this interface.

`test_native_elf_shared_budget.py` runs the existing pure cases and the FD
cases from `native_elf_shared_fd_cases.py`: independent complete GNU output,
production-output replay, unsupported input refusals with no usable partial
ELF, and maximum raw/named packets that require two windows in one process.
The normal `test_fd_transfer_abi.py` and `test_fd_sync_abi.py` gates continue
to require current complete artifact admission before actual descriptors and
syscall injection. The original pure-profile lineage is commit `0509ea45`;
current selection anchors are separately bound to the commit that contains
the current checked-in HIA source.
