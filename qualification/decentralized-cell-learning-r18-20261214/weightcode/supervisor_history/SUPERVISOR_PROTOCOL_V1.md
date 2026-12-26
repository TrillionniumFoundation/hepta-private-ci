# V4 task-owned descendant cleanup qualification

Frozen supervisor SHA256: 7a557dd40ed7fb70fc339b19d51f69556ddea4a65f1f84f3ab617856234c8633.
The upstream program intentionally starts a new session, so terminating only its parent's
process group cannot establish whole-tree cleanup. This is a task execution control,
not a numerical model experiment or a permission/profile change.

Before any model dispatch, run exactly four local Linux controls: normal command exit 0;
command exit 7; timeout while an owned descendant has made a new session; and a normal
command exit that leaves such a descendant. The latter two descendants report PID,
parent PID and both process-group identities before termination. Verify that the groups
differ, the dedicated supervisor adopts/reaps the owned descendant, its final waitpid
reports no children, and the original PIDs are absent. The leaking normal exit must
remain a task failure, even if cleanup succeeds.

No foreign processes are addressed. The supervisor has no other children or concurrent
waiter, leaves SIGCHLD at its default, and only targets its unreaped direct/adopted children.
The cleanup deadline is 5 seconds; failure to confirm is recorded. An external SIGKILL or
provider failure can still prevent confirmation. Missing or incomplete cleanup evidence
must not be treated as successful resource accounting.

The model wrapper retains 6 seconds for this cleanup within its existing 875-second
task envelope. Provider cleanup/release and upload/setup costs remain separate evidence.
This control does not claim OS fault tolerance, arbitrary hostile code containment,
or a new sandbox boundary.
