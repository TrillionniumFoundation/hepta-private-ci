# Explicit recovery of four failed phase12 canonical extents

This new candidate does not replay phase12 and has not been executed.
Original job1a28b04f30a-774e-65e9 is authoritatively failed/2, complete and durable.
Original terminal status:3f68f3952b6eada5f2f325e9e7d9223c0dd1706f.
The complete disk receipt was read through the ordinary readonly H interface:
cc18dd65d7fe9519fbedcd8ab7f65ee51b9bfca5,36105bytes,
SHA25634564d418e38efd8286e54dd56e63f6b4978c1754a7e7ad2744d63d8f9b65930.
Raw H file response:2d5f50a86b30775c19ab44d324d48c1e4ca1eb43.
Twelve extents were complete; e168,e171,e176,e178 failed.
Their unverified prefixes have5242880,6291456,6127326,4194304bytes,total21855966bytes.
e176 ended short with BODY_INCOMPLETE; the other three recorded TimeoutError.
All four admitted206headers; the H outer timeout did not expire.
Actual wall151.80988491419703seconds andCPU4.178513seconds belong to that failed original.

## Exact new intent

Select only those four canonical8MiB extents from the unchanged306-extent plan.
Use four fixed adjacent2MiB subranges per extent:16requests and33554432new body bytes.
Never open,reuse,overwrite,rename or count the old21855966partial bytes as accepted.
Bind the failed status,full receipt,and four failed record JSON files by complete bytes/SHA/Git.
The new source reads all four old records before any GET; failure to read a required record fails closed.
A prior readonly multi-file call did not complete; that error does not establish deletion or a changed file.
The original twelve complete blocks remain separate sources; no successful phase12 receipt is fabricated.
New flat source:ndu-fixed-input-epic12-subranges-20261218-v1.py.
New exclusive output:TASK/recovery_epic12_01; no old source or output is modified.
PublisherURL,strongETag,Last-Modified,full sizes and canonical offsets remain original.

## Minimal change and resources

Predecessor:the successfully executed source12935499b94fdf83827c6196e7e2815d94253340.
The27unique replacements change only identity,IDs/counts,failed paths and smaller16-request/4-extent totals.
need,failure,encode,frozen_producer,transfer_part and assemble_extent remain byte-for-byte unchanged.
No candidate AST,import,compile,model,scientific computation or H dispatch has occurred.
Normal H stays900seconds/1GiB/CPU100percent/nice5.
The shared checkpoint stays840seconds; the socket-operation upper bound stays20seconds.
At most two ordinary HTTP requests are in flight; no retry,extraHEAD,redirect or automatic next task.
New storage is at most64MiB:32MiB parts plus32MiB complete canonical extents.
The original conservative free-space requirement adds this64MiB and1GiB; it is an observation,not a reservation.
Metadata including receipt stays at most1MiB; each metadata file and final receipt stays at most256KiB.
No route,proxy,credential,profile,affinity or limit changes.
Actual outer H terminal and output durability remain required.

## Receiving and downstream scope

Require exact206,Content-Range,Content-Length,identity encoding and both original validators.
Fsync each successful part,rename with immediate retained-path update,and independently full-disk hash it.
Only four complete ordered parts reconstruct a canonical extent.
Recheck full part SHA/stat during concatenation;fsync and independently reread/hash the complete extent.
Keep successful parts when another fails;never accept failed partials or failed record publication.
Recheck all source and original metadata before complete=true,which requires all four canonical extents.
Hard outer interruption may leave only already-published original prefixes.
Receipt schema:hepta.fixed-inputs.epic-subrange-recovery.v1,recovery_id=epic12_01.
Canonical schema:hepta.fixed-inputs.fragmented-extent.v1.
A separately reviewed typed assembler must bind actual H success and the exact new receipt,
preserve original failed/2,and select its twelve complete originals plus these four explicit replacements.
Full publisherMD5 and fullSHA256 checks for all16videos remain mandatory.
Preparation alone does not claim P,encoder,neural training or policy acceptance.
