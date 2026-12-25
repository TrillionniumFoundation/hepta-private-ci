# Fixed first invocation

Publish this entire executor together with the complete maintenance source before running it. Use the resolved CPython executable in PLAN_FIXED.json, the full publication commit, and an absent output directory outside both source trees. Supply the exact EXECUTOR_MANIFEST.json SHA256 to --executor-manifest-sha256.

The executor validates its complete file set, the plan, interpreter and complete source file set; it snapshots both trees before launching one child. It starts a new process group and waits against ENTERED + 30 seconds, so admission and materialization consume the same deadline. Child Python is -I -S -B, with a separate 20-second alarm and the exact per-process resource limits in the plan. The helper's controlled children inherit this group. There are no retries.

After any failed child result, the executor attempts to kill the whole owned group, including surviving group members after the leader exits. It records only the observed leader termination; it does not claim to govern hostile descendants that detach. Cleanup wait and final archive construction are outside the 30-second work deadline.

Always retain EXECUTION.json, full stdout/stderr, all partial qualification files, both source snapshots, FILE_MANIFEST.json, the complete original ZIP and its separate TRANSPORT.json. If post-archive size exceeds 32 MiB, preserve the large archive and return failure. If storage fails before a receipt can be written, report the actual surviving prefix; do not reconstruct missing values.

This plan runs only synthetic byte callbacks and fixed stdlib children. It neither calls a real ACT head nor replays WSP records.
