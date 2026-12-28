# Outer process boundary for the fixed model controls

run_model_controls.py launches exactly one qualification Python process. The
registered numerical work remains inside the unchanged sixteen-case protocol:
at most 66 Rust children, 297 public method requests, 50 predictions, and 42 host
integer pairs. The outer process makes no model call.

Before launch and after exit it compares the full project-source manifest and
all 228 source files of the already compiled Rust leaf, its workspace and lock,
the original BUILD and source-manifest bytes, and the 2,271,312-byte binary.
No build, test, query sample, or reference trajectory is repeated here.

Only wait4 of the exact qualification PID collects status and usage. poll/wait
and aggregate RUSAGE_CHILDREN deltas are not used. Qualification usage is an OS
scope that may include descendant work; it must not be added to Rust child
usage as independent compute. Logs and each cleanup exception are retained.

The qualification has a 900-second outer limit. This is a failure ceiling, not
a prescribed runtime or added workload. An observed deadline/log-budget breach
requests SIGTERM; the child has a controlled-stop handler. The wrapper then
allows at most 45 seconds for cleanup and exact-PID reaping before attempting
SIGKILL and one final bounded two-second reaping window. A signal never proves
nested quiescence. Missing exit status, a lost wait status, incomplete results,
cleanup errors or changed source bindings all preserve a failed receipt and
unknown nested completion. No retry or later suite is started.

The log-size check is a polling guard, not a promise that the OS cannot write
past a byte boundary between checks. The frozen qualification emits only its
terminal status or an exception; detailed data go to bounded per-case files.
Filesystem I/O and Python scheduling are not hard real-time guarantees.

START_COMMAND.json will bind the exact frozen manifest digest and create-only
output path after independent source review. Merely freezing this wrapper does
not authorize running an additional model suite.
