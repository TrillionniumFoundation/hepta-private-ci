# Resource and failure contract — local fixed30 V2

The fixed runtime is existing Linux CPython 3.12.16 with exact executable bytes/realpath/version in CONFIG. The executable may have ordinary hard links: its full link count and identity are recorded and stable across each read and across the run. Private sources/evidence must remain single-link regular files. No environment installation, chmod, shared-directory cleanup, provider, H, Rust, model or activation call is included.

## Limits actually implemented

Parent: RLIMIT_AS 1 GiB, CPU soft15/hard70 seconds; child: AS512 MiB, CPU soft60/hard70. The parent hard70 deliberately lets the child set its own lower-or-equal hard70 without an illegal hard-limit raise. Both are pinned to already allowed CPU0; no affinity expansion. These are per-process virtual-address limits, not cgroup MemoryMax or whole-machine RSS bounds. Parent waits while the single child computes.

Child alarm90 seconds, parent wait105 seconds, then TERM grace3 and KILL/reap5 on the original child PGID. Parent alarm120 starts before launch; the short bounded bootstrap precedes it. Alarms are Python signal exceptions and cleanup can be delayed by kernel I/O; this is not a hard realtime guarantee. CPU hard limits and the original process identity remain; an unresolved child cannot be admitted or called quiescent. Candidate sources create no child/network operation. No second scientific job is dispatched on timeout.

RLIMIT_FSIZE=1 MiB per parent/child file. cap_for is an explicit name allowlist:8 source files<=32KiB, CONFIG/START<=32KiB each,4 identity documents<=64KiB,2 final results<=1MiB,2 child streams<=1MiB,60 INPUT/OUTCOME files<=1MiB,8 method records<=64KiB. At most86 names; maximum sum of all name caps=68,222,976 bytes (65.0625MiB), below the72MiB total-content census cap. The census's separate96-file guard does not authorize extra names. Directories/FS metadata/page cache are outside this file-content sum. Before and after, actual output filesystem must have256MiB available; no alternate-filesystem substitution.

Exact retained wire has depth24 /100000 visited nodes, integers/Fraction components<=512 bits (so257bit rejected-input evidence survives), byte strings<=131072, text<=262144 UTF8 bytes, with1MiB INPUT/OUTCOME file cap. Integer decimal and Fraction signed hex are exact; binary64 uses big-endian8byte hex including NaN; bytes use full hex; tuples, lists, known enums/dataclasses remain explicitly typed. No candidate value is converted to float. These limits are not a generic hostile-object sandbox. Original Work256bit and8192 checked arithmetic limits are unchanged and distinct from serializer512bit refusal retention.

## Failure records

Complete-return objects and original exception journals are checkpointed before test-side assertions. Artifact writes are create-only with partial-write counters, fsync/close/parent-dir-sync and exact readback. A write failure is never retried into the same file. Original exception stays primary while close/save errors are separate. If a failure prevents bytes from reaching disk, no complete claim is made: available prefix/name/requested/written and the typed failure are retained where possible. Expected refusal is still checked by the exact original test; owner retention failure is not accepted merely because ValueError was expected.

If START/setup fails, math may have0 calls. Bootstrap failures can occur before an evidence root exists and appear only in the actual outer stream; they must not be called a complete archive. If the child exits early or raises, parent retains original stream prefixes, child status and error before later missing-result/census failures. There is no deletion or rollback of evidence. Only actual outer/child0 plus complete streams and the exact86-file whole-byte join can constitute this qualification's completion.

All new runtime sources remain UNRUN and not AST-parsed at packet seal because the executor went offline. The only recent physical observation is the readonly Python receipt. Root source review and fresh recovery/materialization are prerequisites to executing the exact request.
