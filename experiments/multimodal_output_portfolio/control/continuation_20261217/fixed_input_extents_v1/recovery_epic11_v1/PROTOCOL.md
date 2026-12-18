# Explicit recovery of five failed phase11-successor extents

This is a new, unexecuted recovery candidate. It does not replay either prior phase11 request.
The original phase11 job 1a28ae04622-774e-650c remains historically unknown, future-fenced and without a proved whole-host quiescence.
The subsequent explicit successor job 1a28afc1ee8-774e-65b7 is a separate observed failed/2 terminal.
Its exact original status is deb105cf73091792d23f392e0b9868203d676d6c.
Its complete 38843-byte receipt is 6db949f3e41393301a8749d7cae2425b139c2f29,
SHA256 d6d91f68c06937a68d6de0a350323e787df26477b86a53a734a3a17ab3089593.
That receipt records eleven complete canonical extents and exactly five failed body transfers.
The failures are e150,e151,e155,e160,e164, with retained unverified prefixes of7,7,2,6,4MiB.
All five admitted206 headers before recording TimeoutError. Normal H did not time out.
Observed wall time was182.0084900148213seconds, CPU3.981955seconds; this is not an estimate of the earlier unknown job.

## Fixed new input and output identities

Only those five canonical8MiB extents are selected from the unchanged original306-extent plan.
Each has four fixed adjacent2MiB subranges: twenty new requests and41943040body bytes total.
The five old26MiB partials are never opened, reused, overwritten or counted as complete.
The old failed record files, full receipt and normal failed-H status are explicitly bound and copied as metadata.
The old successor source identity, producer identity and its unknown predecessor/fence semantics are verified.
The new output is TASK/recovery_epic11_01, created exclusively before any GET.
The flat source is ndu-fixed-input-epic11-subranges-20261218-v1.py under the existing HeptaRuntimeTasks parent.
A collision or changed source/input fails before network work. No directory is deleted.
The original phase11 successor is not relabeled complete; its eleven completed blocks remain separate sources.
The unchanged canonical plan,16video set,publisher URLs,strongETags and Last-Modified values are retained.

## Minimal implementation and resource contract

The source derives from the successfully executed five-block recovery source12935499b94fdf83827c6196e7e2815d94253340.
Nineteen exact text replacements change only task identities, the five selected IDs/counts, failed-input paths,
the failed-successor schema/source/history binding, and explicit preserved predecessor-history receipt fields.
need,failure,encode,frozen_producer,transfer_part and assemble_extent remain byte-for-byte unchanged.
No AST, import, compilation, candidate execution or H dispatch has been performed by the author.
The ordinary c34 producer and verified helper are loaded only after their complete size/SHA/stat checks.
Their state is explicitly rebound to this new task; no old deadline or output directory is reused.

Normal H remains900seconds /1073741824bytes /CPU100percent /nice5.
The shared checkpoint remains840seconds; socket operations use the unchanged upper bound20seconds.
At most two ordinary HTTP requests are in flight. There are no retries, redirects, extra HEADs or automatic next tasks.
New payload storage is at most80MiB:40MiB subranges plus40MiB reconstructed canonical extents.
Current free space must cover that additional bound plus the original conservative plan requirement.
The source changes no profile,credential,proxy,route,affinity or resource limit.
Metadata including final receipt remains at most1MiB, each metadata file/final receipt at most256KiB.
Actual outer H terminal/durability remains necessary; checkpoint limits alone are not a whole-job guarantee.

## Verification, failure preservation and downstream scope

Every response requires exact206,Content-Range,Content-Length,strongETag,Last-Modified and identity encoding.
Every successful part is fsynced, renamed with retained-path updated immediately, then independently full-disk hashed.
Only four complete ordered parts can produce a new canonical extent.
Every part is rehashed and stat-checked during concatenation, followed by fsync and a full independent canonical-file hash.
This is disk assembly of four actual subrequests, not an invented single8MiB response.
Already completed parts survive other failures. An incomplete or failed record does not become accepted.
Complete=true requires all five canonical extents and unchanged source/input metadata.
The result schema remains hepta.fixed-inputs.epic-subrange-recovery.v1 with recovery_id=epic11_01;
canonical records retain hepta.fixed-inputs.fragmented-extent.v1.
A separately reviewed typed assembler must bind this new source, actual H success and exact receipt,
retain the original unknown history and actual successor failed/2, select its eleven complete originals plus these five replacements,
then perform complete publisherMD5 and fullSHA256 checks for every original video.
No existing assembler or P guard is silently loosened. No encoder, model training or policy acceptance follows from this preparation.
