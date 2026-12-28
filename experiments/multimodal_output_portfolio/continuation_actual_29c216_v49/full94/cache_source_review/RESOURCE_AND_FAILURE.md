# Fixed resources and failure semantics

Producer work/close/absolute/normal remain 14400/3600/18000/18300 seconds.
CPU soft/hard remain 7200/7800; AS remains 3 GiB and one CPU affinity.
Evidence/raw/archive/free-disk remain 24/23/25/64 GiB. The 200000-file cap,
main 3 GiB, generation lane 512 MiB and score lane 64 MiB are unchanged.
Reader limits also remain the original FULL94 limits. No deadline is added.

Each Store has charged raw/report/dense memo caps of 32/16/8 MiB and item
caps of 1024/16384/4096. Byte charges include keys, values and a fixed
container allowance; dense charges include every scalar's sys.getsizeof.
Raw data uses LRU; reports/dense decline new insertions when full.
Saturation changes performance only, never the validation result.

A GraphView holds at most 128 word proofs, at most 16 MiB of additional
C/F-layout backing and 1 MiB of charged token/key metadata. It only retains
the original at-most-two live fragments. With one main Store and one lane
Store and only one active view, the explicit memo charge envelope is
2*(32+16+8)+16+1 = 129 MiB. Whole materialized graphs are never cached.

This is an accounting envelope, not a universal RSS bound. Original live
graphs, report results, compression/decompression temporaries, sorted key
lists, interpreter overhead, two fragments and archive work still exist.
The original 3 GiB AS is the actual hard failure limit. No memory success
or wall-time improvement has been measured or predicted.

Full CAS auditing and final file-token scans add real I/O/CPU cost. A short
score lane with only one pass may have no cross-pass benefit. Diagnostics
record actual bytes/pass counts, computed/reused graph closures, view word
proofs and charged high-water. These are metadata, not new scientific
captures or an independent-reader approval.

A changed descriptor/graph/instance, part eviction or unsupported mutable
backing causes a full miss. A full-file/type/alias/EOF/deadline failure
invalidates all Store memos, latches failure and propagates. Close always
clears memos. The original absolute closing timer and os._exit(124), failed
lane/main preservation and non-refunded reservations remain unchanged.
Only prefixes durable before a hard cutoff are guaranteed retained.

The original live comparison still runs on every current capture. The
independent reader and complete archive SHA/CRC/EOF paths are unchanged.
There is no automatic retry, worker replay, host change or resource override.
