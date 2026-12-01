# Fixed GD32 ordinary owner — draft, not executed

This independent wrapper is for the one fixed saved GD147 endpoint replay. It
does not launch a model, create a world, optimize a head, or change the scientific
replay sources. The scientific runner separately authenticates and interprets
the two complete saved input ZIPs. No new controls or original replay have been
executed for this draft.

## Frozen layout and source binding

The concrete request uses schema `hepta-fixed-gd32-ordinary-request-v1` and
study identity `wsp-fixed-gd32-quality-4cbd-v1`. Under a fresh task root,
`package/PROTOCOL.json` binds exactly the four science entries
`source/run.py`, `source/replay.py`, `source/binary64_literal49.py`, and
`source/exact_dag_certificate.py` in `source_files`. Its separate
`owner_source_files` object binds the four Python files in sibling
`owner_source/`. `execution_profile` must equal the complete object in
`PROFILE_TEMPLATE.json`.

The request supplies absolute paths for `source_root`, the two original inputs,
and the fresh owner output. The external observer, owner, child entry, and
science runner preserve the same request and protocol hashes. Every output root
is create-only. A failed or unknown attempt has no automatic relaunch path.

## Resource contract

The science entry uses 90/95 CPU seconds, 2 GiB address space, and 64 MiB file
size limits. The science body accepts at most 90 CPU seconds and 120 wall seconds.
The supervisor allows 125 wall seconds plus 5 seconds for cleanup. The owner
accepts at most 100 inclusive CPU seconds and 150 wall seconds; the external
observer independently enforces the same measured acceptance after reading the
terminal owner record and hashing its two logs. Its termination deadline is
155 seconds plus at most 5 seconds to observe owner termination. The final
external receipt write and process exit remain an explicitly unmeasured tail.

The original P_ALL supervisor uses a 480/485 CPU bootstrap before the child
entry lowers its limits. Those inherited bootstrap limits and its generic
metadata are not the study's acceptance budget. The only supervisor source
change is `FILE_CAP = 32 << 20` to `FILE_CAP = 64 << 20`; it has a new source
identity and does not claim byte-identical qualification with the original.
The group cleanup and wait4 lifecycle are unchanged.

The owner itself sets a 96 MiB file limit before forking. The child then lowers
that limit to 64 MiB. This permits a complete archive of at most 80 MiB without
claiming an archive capacity above the owner's operating-system limit.
The entry capacity gate is 256 MiB free. The four science files total at most
66,152,838 bytes: a 48 MiB journal, a 2 MiB result, and the two exact input ZIPs.
Process logs each have a 2 MiB retention bound; process metadata each has a
64 KiB bound. The archive has at most eleven data members plus its manifest.

## Completion and failure evidence

Only certain P_ALL cleanup, reaped children, and termination of the owned group
permit traversal and packing of the fixed science/process file names. The
archive is fsynced and read back completely before it is accepted. The wrapper
retains returned science results and journals on a bounded failure; it does
not reinterpret a completed body as a qualified whole operation.

The external observer may hash a snapshot of its own stdout/stderr even when
writer cleanup is unknown. Such a snapshot is not a complete science archive
or a cleanup certificate. Unknown cleanup never authorizes science traversal,
relaunch, or a qualified result.

This is an ordinary cooperative no-spawn study wrapper. It does not qualify
the separately stopped interrupted-publication experiment or change the
original GD128 strict-cell rejection.
