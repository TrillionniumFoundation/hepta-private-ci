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
That is an artifact extent bound, not a larger native call buffer. Relocations,
a second public function, imported symbols and arbitrary sections remain
refusals. Real GNU ld supplies independent expected output bytes.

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

Production routing, strict Cargo admission and actual process-trace qualification
remain pending.

## Explicit GNU hash profile

The pure legacy shared links and independent GNU oracles select
--hash-style=gnu. The HIA emitter implements that closed GNU-only layout.
This preserves the frozen GNU 2.46 profile when a distribution configures its
linker to emit both SysV and GNU hash tables by default. Whole-file equality
remains required; no section is stripped or ignored during comparison.

The compiler's B0 seed, auxiliary bootstrap and platform FD paths remain
separate boundaries. This change does not modify the locked compiler checkout
or claim that every GNU version has been qualified.
