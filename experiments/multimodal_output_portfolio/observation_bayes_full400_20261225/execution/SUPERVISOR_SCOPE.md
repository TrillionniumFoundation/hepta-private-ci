# Actual supervisor scope

execute_once.py is the executable supervision mechanism, not a document-only
timeout. PLAN_FIXED.json binds the scientific source manifest and exact Python
binary. The supervisor validates both source directories, snapshots all
scientific/executor files, and launches one new process group.

The 120-second clock starts at the first monotonic call near module entry.
After source admission, copying, durable child intent and output-stream
creation, a fresh positive-time check immediately precedes Popen. The child
wait deadline is min(outer deadline, child start + 90 seconds). Timeout sends
SIGTERM then, after two seconds without exit, SIGKILL followed by a two-second
termination wait. The wrapper records a still-unconfirmed termination as such.

These are admission and wait accounting limits. Synchronous filesystem I/O,
kernel scheduling and the clock-to-Popen interval are not hard-real-time
interruptible or atomic. Archive work and bounded termination grace can extend
past the accounting deadline. The child separately applies native CPU/AS/
FSIZE/NOFILE limits before NumPy/model imports.

There is no second attempt, fallback execution, matrix reduction or automatic
resubmission. All returned files, source bytes, raw logs and failure prefixes
are inventoried and archived. Transport above 32 MiB is retained intact and
reported as a failure. Hard loss of the parent or volume may prevent a final
manifest; that prefix is not represented as complete.

This supervisor has not executed the planned qualification at source freeze.
It does not rerun the earlier deadline/fake-clock or native model matrices.
