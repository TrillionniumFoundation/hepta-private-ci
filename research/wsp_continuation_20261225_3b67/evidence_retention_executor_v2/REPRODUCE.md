# Version 2 admission gate; no repeat of the first qualification

Publish this entire executor together with the complete maintenance source before running it. Use the resolved CPython executable in PLAN_FIXED.json, the full publication commit, and an absent output directory outside both source trees. Supply the exact EXECUTOR_MANIFEST.json SHA256 to --executor-manifest-sha256.

The executor validates its complete file set, the plan, interpreter and complete source file set; it snapshots both trees before launching one child. It accounts admission and materialization against ENTERED + 30 seconds, and checks the current monotonic clock again immediately before invoking Popen, after CHILD_INTENT and output-file creation. This is admission and wait deadline accounting: parent I/O and scheduling are not asynchronously interrupted, and the clock check and OS process creation are not atomic. No universal 30-second wall-time claim is made. It starts a new process group and waits against the remaining deadline. Child Python is -I -S -B, with a separate 20-second alarm and the exact per-process resource limits in the plan. The helper's controlled children inherit this group. There are no retries.

After any failed child result, the executor attempts to kill the whole owned group, including surviving group members after the leader exits. It records only the observed leader termination; it does not claim to govern hostile descendants that detach. Cleanup wait and final archive construction are outside the 30-second work deadline.

Always retain EXECUTION.json, full stdout/stderr, all partial qualification files, both source snapshots, FILE_MANIFEST.json, the complete original ZIP and its separate TRANSPORT.json. If post-archive size exceeds 32 MiB, preserve the large archive and return failure. If storage fails before a receipt can be written, report the actual surviving prefix; do not reconstruct missing values.

This plan runs only synthetic byte callbacks and fixed stdlib children. It neither calls a real ACT head nor replays WSP records.

This revision does not authorize running the original ten virtual-head and four controlled-process cases again. The original successful first run remains bound to executor v1 and its original source. Only the three fake-clock cases and the separate narrow supervisor in LAUNCH_GATE_PLAN.json are proposed for one new qualification after complete publication.
