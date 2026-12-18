# Supervisor V3: independent completion review

## Result and exact scope

The four controls prescribed before execution each ran once on ROG. The durable
control job `1a2741787c9-10ced-182c2` succeeded with exit code 0, complete durable
logs, and no stderr. All four expected outcomes were obtained. This qualifies
the pinned command supervisor for the tested Linux process relationships. It
does not execute WeightCode, establish its numerical result, or prove cleanup
against arbitrary hostile code, kernel stalls, or a provider killing the
supervisor before its terminal receipt.

The implementation is `supervise_command_v3.py`, 10,504 bytes, SHA256
`3ed07a0d5e998e2f550f055b79ada7f86917a762a4ad5b67352bd9e8ae9df4b1`.
The pre-execution source manifest is
`d90ff4aa4317bdd118b8ea6a51d8a3a6b6b16a742c012f3a30c5a08801932df6`.
The unchanged protocol is
`9bb3116b52b3322c635e5c1a835848c542e95ec81c141e0a144bd0364dab4d05`.

## What the controls establish

| Control | Supervisor exit | Original command | Task complete | Cleanup evidence |
| --- | ---: | --- | --- | --- |
| normal | 0 | exit 0 | true | final waitpid ECHILD |
| nonzero | 125 | exit 7 | false | final waitpid ECHILD |
| new session timeout | 124 | exceeded limit; reaped with -9 | false | both command and new-session descendant mapped, signaled and reaped; final ECHILD |
| normal leak | 125 | exit 0, left new-session descendant | false | descendant mapped, signaled and reaped; leak retained; final ECHILD |

The two descendant controls separately check that the descendant has a
different session/process group, that its original proc identity disappears,
and that the exact recorded PID was actually reaped with exit -9. They do not
infer cleanup merely from the command's exit or from a missing inner-namespace
PID in a differently mounted proc view. Cleanup elapsed 0.043235341 seconds
for the timeout and 0.021283038 seconds for the normal leak. These are finite
process-control timings, not model or training-performance measurements.

`controls/results.json` SHA256:
`d6a1e63fd8c95b84a9267b2a9ce450aefff1b643dece7a1ea9f67eadda7ff611`.
Each control's complete report, stdout, stderr, and descendant marker, where
applicable, remain in the control directory. Failures would have been retained;
there was no selected rerun.

## Source argument and assumptions

The fresh dedicated supervisor starts with default SIGCHLD, one thread and no
pre-existing child. It enables the Linux child-subreaper flag and verifies
readback. Self identity is checked against both thread-self and its numeric
proc directory. The current namespace index is derived from NSpid and checked
against getpid.

Each signal target must be a direct or adopted child: the proc-visible PPid
must equal this supervisor's proc-visible PID. Its Pid/Tgid and NSpid mapping
must be consistent. Only the mapped PID in the supervisor's namespace is used
for kill. The supervisor has no concurrent or asynchronous child reaper;
an owned, unreaped child retains its PID until this supervisor reaps it.
This excludes a PID-reuse gap between selecting an owned child and signaling
it under the stated contract. No foreign process identity is reported.

The loop drains exited children, signals remaining direct/adopted children,
then repeats so descendants orphaned by a killed ancestor can be adopted and
reaped. A zero return from WNOHANG is not success. Only terminal ECHILD establishes
that this supervisor has no remaining children. With the subreaper relationship
and no external ancestry escape, this is the relevant descendant-termination
condition. The supervisor rejects a normal exit that left any adopted or
reaped leftover descendants; it does not relabel successful cleanup as task
success.

Preflight plus command wait share the supplied deadline. Cleanup has a separate
five-second monotonic deadline, checked during enumeration and reaping. The
caller must reserve at least six seconds. An unreadable, inconsistent, or
incomplete proc view refuses operation rather than guessing a host PID.
The implementation does not promise to interrupt an arbitrary blocked kernel
read exactly at its Python deadline. External service launches, external
SIGKILL, and unbounded OS failures remain outside the contract.

## Correction to the earlier environment explanation

The retained CaaS observation actually showed getpid=Pid=Tgid=5, NSpid=[5],
and getppid=PPid=2. Both children interfaces were missing. These observations
support absence of those proc interfaces in that environment; they do not
establish a PID namespace mismatch. V1/V2 source and failed receipts are
preserved by the parent task. No claim is made that the target Kaggle image
has the same interface failure. ROG's self-only observation also remains pinned.

## Pending offline wrapper review

The reviewed pending template was 11,622 bytes, SHA256
`399ceb88121f65eb662523809ac75d7e926416ddb027fc45275375452faf8b56`.
Its supervisor and protocol placeholders were not yet filled at this review.
The ordinary success path requires the supervisor's zero exit, complete
receipt, and cleanup confirmation. The outer group kill is only an emergency
stop of the supervisor group; it is explicitly insufficient to certify
descendant cleanup.

One recording fix was reported to the parent before final embedding:
set `descendant_cleanup_unconfirmed=true` immediately in the outer timeout
handler, before kill/wait. Otherwise a second timeout in its one-second wait
can bypass the later assignment. The existing code still leaves overall
complete=false; this is a missing explicit failure flag, not a false-success
numeric result. The parent owns this wrapper edit. This review does not certify
a different final template hash until that template is separately checked.

The pending archive logic now includes both result/artifacts and
result/upstream/runs, retaining original upstream failures that occur before
the replay driver's normal artifact-copy step. Omitted paths and the output
cap are recorded and force complete=false. The input, model cache and venv
remain excluded as declared. The 875-second command allocation and final
25-second provider margin are not a guarantee against arbitrary blocking I/O
during extraction or final archive creation.

CPU/wall counters are nested. Reaped-child CPU is not added again to the
enclosing RUSAGE_CHILDREN total. Data preparation, failed attempts, transport,
installation, replay, verification and output collection all remain costs;
the supervisor control result creates no training-time advantage claim.
