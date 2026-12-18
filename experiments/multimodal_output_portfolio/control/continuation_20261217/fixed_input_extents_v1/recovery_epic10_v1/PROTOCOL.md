# Explicit EPIC phase10 recovery through twenty 2 MiB subranges

This candidate has not been executed, imported, compiled, syntax-checked or dispatched.
It preserves failed phase10 job 1a28ad9a753-774e-64e0, status 206dbfe97007a10abe9f249620fa8a09cc4f190f,
and exact failed receipt ba71174f5998b42da7199b86f83d64fc85a3249f (35910 bytes).
The only selected canonical extents are e136, e139, e140, e145 and e146.
Their original partials of 5, 4, 6, 4 and 7 MiB remain untouched and are never read or selected.
The five original failed record JSON files and complete receipt are explicitly hash-bound and preserved.

## Actual failure mechanism and bounded new plan

The unchanged c34e5632a15202da95986d1bd7819b5e8caa1271 transport opens a normal urllib request
with timeout=min(20 seconds, remaining shared window). Each response.read requests up to 1 MiB.
This is a socket-operation timeout, not a promised total transfer duration.
Original phase10 admitted the five exact 206 responses and then recorded TimeoutError while receiving their bodies.
The H 900-second outer deadline did not expire; actual phase wall time was 197.230496924 seconds.
The new phase reduces each request body to exactly 2 MiB, without changing that 20-second socket upper bound.
Each 8 MiB canonical extent has four fixed adjacent subranges. There are twenty requests, 41943040 body bytes total.
The maximum concurrent HTTP requests is two. No request retry, redirect, Range fallback, extra HEAD or next task occurs.
The original sixteen-object plan, 306 canonical extents, publisher URLs, strong ETags and Last-Modified values remain unchanged.
The new subrange plan is an explicit additional recovery intent, not an edit of the original phase10 plan.

## New paths, identities and resource contract

The flat script is under the existing HeptaRuntimeTasks parent; the unique output is TASK/recovery_epic10_01.
ROOT must verify a create-only source write, the complete stdin hash and normal failed-H evidence before starting once.
A source or output directory collision fails before any GET. Nothing is deleted or overwritten.
The exact 19194-byte producer is read from phase_01/source.original.py, checked, and only its definitions are loaded.
Its frozen_helper, ordinary public-origin checks, no-redirect opener, header/ETag checks, disk hash and metadata writer
remain original bytes. Its START/DEADLINE/OUT/R and metadata state are explicitly rebound to this new task.
The standalone subrange receiver and extent concatenation are new reviewed code, not falsely labeled unchanged transfer code.
The exact verified prefix source and original plan/resource checks remain in force.
Normal H stays 900 seconds / 1073741824 bytes / CPU100 / nice5; the shared checkpoint window is 840 seconds.
The old observed CPython3.12.3 absolute interpreter is used with -I -S -B -u.
No limit, profile, account, credential, proxy environment or routing configuration is changed.
Additional payload storage is at most 80 MiB: 40 MiB subranges plus 40 MiB reconstructed complete canonical extents.
Free-space admission explicitly adds that 80 MiB to the original conservative storage check; it is not a reservation.
Metadata, including final receipt, remains at most 1 MiB; each metadata file/final receipt at most 256 KiB.
Checkpoint/socket limits do not independently prove whole-job termination; actual normal H outer status remains required.

## Receiving, assembling and failure preservation

Each response must be 206 with the exact Content-Range, full-object total, Content-Length, strong ETag,
Last-Modified and identity encoding. A 200 fallback, redirect, changed validator or transfer encoding is rejected.
Each new partial is create-only. Successful bytes are counted after writes, fsynced, renamed, then independently disk-hashed.
The retained path is changed immediately after rename, before chmod; a later failure still points to the actual retained file.
Every successful 2 MiB part remains available even if another part fails. No failed partial is called a verified part.
Only four complete, ordered, independently rehashed parts may produce a fresh 8 MiB extent.
Concatenation rechecks each full source SHA/stat, copies all bytes, fsyncs, and independently hashes the full new extent.
No independent publisher hash for an 8 MiB extent is invented. Full video MD5 and SHA verification is still pending.
All original source/plan/failed metadata bytes are rechecked before success; old partial files are never opened.
The result schema is hepta.fixed-inputs.epic-subrange-recovery.v1.
Each complete extent record uses hepta.fixed-inputs.fragmented-extent.v1 and preserves its four subrequest identities.
Complete=true requires all five reconstructed extents. Any failed part preserves the other results and causes failure.
Hard outer interruption may prevent the final receipt; the already-published records and partial paths remain original evidence.

## Required downstream change

The existing assembly.v2 code permits only the e052 model exception and intentionally rejects failed EPIC phase10.
Do not fabricate a successful phase10 receipt or substitute a fragmented extent as a single original 8 MiB response.
A separately reviewed assembler adapter must bind this new recovery source, normal H terminal, receipt and all twenty part records,
retain original phase10 failed/2, select its eleven complete originals plus these five explicit replacements, and
perform complete sixteen-video publisher MD5 and SHA checks. The current P entry must then bind that new typed assembly source/schema.
No P, encoder, neural generation, training or policy acceptance follows from this transport recovery alone.
