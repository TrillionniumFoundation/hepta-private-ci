# Colab runner contract review

Date: 2026-12-21, client timezone America/New_York. This is a read-only source
review and pre-execution host correction. It submitted no cloud job, allocated
no runtime and executed no scientific model, compiler or synthetic process test.

## Public source identity

The inspected hepta-runtime commit is
588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1. The recursive tree returned complete,
and the following fetched source bytes independently match their Git blob IDs.

| File under tools/cloud-compute/colab | Bytes | Git blob | SHA256 |
|---|---:|---|---|
| remote_runner.py | 10,781 | 4915c3752977871e0d400ec5b15cc653eb65f2ab | 74be4f734c2e10d03ed76a9f5b35985b680bcbcc4e33a5dc7b78c83d75bb6d1e |
| hepta_colab.py | 48,719 | cecd2673c5976f816f334afce68f6f603a80bd19 | df65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e |
| test_remote_runner.py | 2,865 | 8fbb0feb9dc6814d0d1cc3263a20428edaee4508 | da7dbf8c4064f232ce69251f7ee2089c53f087e6c62be83214781922ab47e775 |

Exact sources:

- [remote_runner.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/tools/cloud-compute/colab/remote_runner.py)
- [hepta_colab.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/tools/cloud-compute/colab/hepta_colab.py)
- [test_remote_runner.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1/tools/cloud-compute/colab/test_remote_runner.py)

The test file was read, not executed. Exact fetched copies and the source-review
receipt are retained in the task audit directory runner_review.

## Exec handoff is compatible with this runner

remote_runner.py lines112-119 write the submitted source to code.py. Lines131-136
launch an independent Python child with Popen and start_new_session=True; that
child runs code.py through runpy.run_path. The enclosing runner continues
monitoring the child in lines141-183, then constructs artifact and terminal
receipts in lines202-241. The wrapper is assembled and submitted by
hepta_colab.py lines434-450 after checking the saved runner hash.

Consequently, bootstrap's execv replaces the user child, retaining its PID and
process group. It does not replace the parent runner or bypass the parent's
artifact/status finalization. Retaining execv is appropriate for this specific
contract and keeps the bootstrap monotonic deadline across the handoff.

This conclusion would not automatically apply to a runner that directly execs
user source inside its own monitoring process. It also does not establish that
every installed release is byte-identical to this public source.

## Two compatibility corrections before execution

**Inherited hard limits.** remote_runner.py lines131-134 set the user process's
soft and hard RLIMIT_FSIZE to payload.max_artifact_bytes. hepta_colab.py line83
defaults that value to33,554,432 bytes and lines446-449 pass it into the runner.
The earlier bootstrap/owner unconditionally requested64MiB as both limits.
For a normal user process with the inherited32MiB hard limit, that is an
unauthorized hard-limit increase and fails before scientific execution.

Both scripts now cap AS, CPU, FSIZE and NOFILE at the minimum of their requested
maximum and the existing finite hard limit. They record the requested cap,
before limits, applied cap and after limits, or a failed adjustment. No inherited
hard limit is raised. The requested resource plan is an upper bound, not a
guarantee of obtaining the full resource quantity. Lower actual caps may cause
an explicitly incomplete run.

**Outer process-group cleanup.** remote_runner.py lines56-97 inspect and stop
the user child's process group; lines161-195 use that group for timeout,
cancellation and exception cleanup. The earlier owner created a new session
for each native child, detaching it from the group known to the outer runner.
Even though the owner attempts its own child cleanup, a forcibly killed owner
could have left a detached native computation beyond the outer observation.

Native Popen now inherits the owner/runner user process group. The owner still
signals and waits only for its own child. The native program creates no child
process. Thus the runner's existing group cleanup can encompass both owner and
native worker without changing any runtime registry or ownership control.

These changes affect resource and lifecycle behavior only. No scientific
parameter, native source, candidate selection, training schedule or result
acceptance threshold was changed in this correction.

## Installed observation and remaining identity boundary

The configured ROG host's official hepta-colab-account launcher was read. It
points to private-inputs-process-dispatch-v1/release_dispatcher.py and pins
that dispatcher to SHA256
e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba.
The complete25,699-byte installed dispatcher was then read through the
configured-host filesystem tool, which returned that same SHA256.

That dispatcher selects a scientific release using the current allowed
registry for a verified absent key, or the original runner identity for an
existing job. The dispatcher itself is not the scientific runner. Its source
does not contain a fixed current scientific release directory. The separately
observed compute-router v17 label likewise does not identify a Colab runner.

A bounded attempt to list runner source filenames below the observed release
root failed with SSH Session open refused by peer. No credentials, accounts,
profile secrets or release-map configuration were opened, and no broad host
search or scientific retry was performed. Therefore this review does not claim
bytewise verification of the installed scientific runner or a full installed
release. The eventual task's runner identity and actual limits must be retained
and checked against the reviewed contract when root performs normal execution.
