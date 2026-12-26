# Supervisor V3: owned-descendant cleanup, before any model execution

V1/V2 sources and failed controls remain unchanged. The earlier V2 text inferred
a PID namespace mismatch from a missing children file. That cause was not
established. The retained CaaS self-only observation shows getpid=Pid=Tgid=5,
NSpid=[5], PPid=getppid=2, Threads=1; both children paths were absent.
It supports missing proc children interfaces in that observed environment,
not a demonstrated inner/outer PID mismatch and not a target Kaggle defect.

V3 uses numeric /proc status directories, without depending on a children file.
It first verifies Linux, default SIGCHLD, PR_SET/GET_CHILD_SUBREAPER, a single
main thread, matching self/numeric proc identities, the NSpid namespace index,
a readable ownership scan, and no pre-existing child. It launches no command
if this preflight fails.

Only status records with PPid exactly equal to this dedicated supervisor's
proc-visible Pid are retained. Their Pid/Tgid, NSpid[0] and NSpid[index] must
agree before a signal is sent. No foreign process data is reported. An
unreadable or inconsistent view is a refusal, not permission to signal a
proc-visible PID without translation. Disappearing unrelated status entries
may be skipped; final waitpid ECHILD remains authoritative.

The cleanup loop has a 5-second monotonic deadline, checked while reaping and
enumerating. It signals only still-unreaped direct/adopted children, then
reaps and repeats as descendants are adopted. No asynchronous reaper exists.
WNOHANG returning zero is not success. Timeout/interruption and cleanup errors
remain separate. Normal exit with remaining/adopted descendants is a failure
even when cleanup succeeds. Supervisor exits are 0 for complete success,
124 for a command timeout, and 125 for other failure; original exit 7 remains
in its record. The caller reserves at least six seconds within its 875-second
budget. Arbitrary kernel stalls, provider SIGKILL, hostile service-spawned
work outside the process ancestry, and complete OS fault tolerance are outside
this limited claim.

Freeze these sources and exact environment observation before running exactly
four controls once: exit 0, exit 7, a timeout with a descendant in a new
session, and normal exit leaving such a descendant. Commands have a two-second
limit. Fixture descendants self-exit after eight seconds as a failure backstop.
The controller uses files rather than capture pipes so leaked descriptors
cannot hide supervisor termination. It checks different process groups,
verified adoption, actual SIGKILL/reaping, final ECHILD, and disappearance of
the original proc identity (including start ticks to avoid PID-reuse confusion).
Both leak and timeout remain task failures even with confirmed cleanup.

Run the four controls on ROG in a task-owned new directory. No model,
checkpoint, NumPy import, cloud provider request, numerical tolerance change,
source-owner creation, namespace/permission override, or old request retry is
part of this qualification. Freeze failures as results without selecting a
successful repetition. Record CPU/wall as nested process accounting.

The supplied timeout covers preflight plus command waiting; preflight cannot
silently extend the caller's command budget. Cleanup has its separate reserved
five seconds. Descendant markers are atomically linked from fsynced create-only
files, preventing a partially written marker from causing a selected retry.
