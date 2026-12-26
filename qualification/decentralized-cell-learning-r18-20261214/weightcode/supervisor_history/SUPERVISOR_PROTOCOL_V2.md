# Supervisor v2 namespace correction

V1 and supervisor_checks_v1 are retained. V1 normal/nonzero controls passed, but its
new-session control recorded cleanup_unconfirmed: the local PID namespace used inner
PIDs while /proc exposed outer PIDs, making /proc/self/task/<getpid>/children absent.
The test harness also hit its 9-second pipe timeout. No model task was dispatched.

V2 freezes source SHA256 55d2d599d0a5ecb20cd3ff23ec8cda6dec7adbb971a93d720b28ebb894675779.
It uses /proc/thread-self, requires one thread and no pre-existing child, validates its
own NSpid mapping, verifies PPid for every proc-visible direct child, and maps each
child's NSpid at the current namespace index before signaling. Child IDs are unreaped
and there is no concurrent waiter or ignored SIGCHLD. ECHILD remains the terminal
no-children evidence. Failure to establish the proc view prevents command launch.

Run the same four preregistered controls from SUPERVISOR_PROTOCOL.md once for V2.
The two session controls now record proc-visible PIDs and namespace PIDs separately.
The reported process-group mismatch, adopted/reaped IDs, ECHILD and disappearance of
the original proc-visible PIDs must all agree. Namespace PIDs are not used as paths
in a differently mounted /proc. These are bounded task controls, not model experiments
or arbitrary hostile-process containment claims.
