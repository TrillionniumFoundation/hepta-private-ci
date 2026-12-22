# B67-04/06: original Bubblewrap admission failure, evidence and correction contract

## Status

This is a source-and-evidence review, not a new native run or a qualified product patch. The original old-counterexample gate remains failed for the third case. The first two old sentinels were valid. The third required sandbox_process_start_failed, but the prerequisite admission returned network_isolation_unavailable before the intended resource-limiter injection. No after37 tests or formatter ran in that job. Do not reclassify an infrastructure failure as the required semantic witness.

The separate exact-probe diagnostic completed once, under the original limits. It establishes a real adapter admission failure; it does not establish a successful strong sandbox. No limit, namespace setting, permission, or system configuration was widened.

## Frozen evidence

Repository: TrillionniumFoundation/hepta-private-ci.

| Evidence | Normal Git blob |
|---|---|
| Original old tests result, 5,884 B | fdf4a0f9300ef106178c79e96e200db15c36575c |
| Original job result, 135,976 B | 5bcbfdc334c3a1b0fb368f6d4e2798aa6722f366 |
| Original manifest | e7ff6f83aa4e9d21feab912f14a741f6dd63dd85 |
| Exact-probe diagnostic delivery | 1d308f8d6706d51c0d0ad9a11f258f3584d3e0b6 |
| Exact-probe source, 21,858 B | 22efe0ef4357714ccff72d14087038f2d571dd78 |
| Diagnostic result, 13,505 B | 179ec123dc64d05a19243d9fb0ceaf30728eca18 |
| Diagnostic manifest | e569549f25366f6076eb843287d513a142630c0e |
| Exact diagnostic stderr, 71 B | 9590b4d7883080297f4b04bbafa0a98cf4c8ef89 |
| Original candidate source | fe58834ec626b4dc2d8febe8743fbe40d88372c4 |
| Unqualified 04/06 candidate source | 9b2a6aa5b48fad102118b2b2eb582c2cbf9bb50b |

Original job: rog 1a29bdc5268-d253-79c4.
Diagnostic job: rog 1a29bec3191-d253-7ac0.
Diagnostic root: /home/qian-qi/HeptaRuntimeTasks/ndu-b67-original-sandbox-probe-v1.

The diagnostic imported exact original AST segments for EngineeringError, _resource_limiter, _bubblewrap_mount_arguments and _bubblewrap_command. It used the complete original probe, not a replacement model of sandbox success. It preserved actual bounded stdout/stderr and finite allowlisted environment observations.

## What was observed

Popen returned a child normally: spawn_exception is null. The actual child exit status is 1, with waitid si_code=1 and si_status=1. There was no timeout or output overflow. The terminal leader was observed before cleanup. The observed subprocess wall time was 0.02073342795483768 s. stdout is empty. stderr is exactly:

    bwrap: Creating new namespace failed: Resource temporarily unavailable

The original resource callback requested AS 536870912, NPROC 128, CPU 20/21, FSIZE 2097152 and NOFILE 256. The parent inherited NPROC 447411/447411; the exact callback clamps and installs the child NPROC 128/128 before exec. These are different facts: the parent getrlimit snapshot is not a direct readback of the child limit. Successful exec after the exact callback is evidence that the callback did not raise.

The adapter existed and was executed. /usr/bin/bwrap was a regular executable, 80,424 B, mode 0755, owner/group 0, SHA-256 523da3e7399044be5163aee6f57a77a6bef7454376e28f0a0627920bae1b76b6. It was not setuid. File capabilities and the post-exec LSM label were not read. Python was the pinned /usr/bin/python3.14, version 3.14.4.

Both finite before/after observations recorded real UID 1000, 181 visible processes and 1,922 visible threads with that real UID; the /proc scan read 688 entries, with no status-read failure and no truncation. These observations are not atomic, and they are not direct reads of a kernel ucount. The scan did not partition each process by user namespace.

The job leaf cgroup recorded pids.current=4, pids.max=134223 and pids.events max=0 both before and after. Its memory.max was 536870912 and cpu.max was 100000 100000. Its recorded user namespace link was user:[4026531837]. Parent CapEff, CapPrm and CapAmb were zero; the parent LSM label was unconfined, NoNewPrivs=0 and Seccomp=0. The observed sysctls were unprivileged_userns_clone=1, apparmor_restrict_unprivileged_userns=1 and max_user_namespaces=447411.

## Best-supported mechanism, with its limits

The actual failure is at adapter namespace setup, before the target admission probe. It is not an absent executable, a Popen exception, the intended second-call preexec injection, a target oracle rejection, a timeout, or an output-limit failure.

The most direct explanation is a mismatch between the scope of the configured process budget and the Linux accounting domain. RLIMIT_NPROC is a process attribute, but Linux accounts extant tasks/threads against the real user's limit. Lowering it below existing usage can succeed; later creation can then fail with EAGAIN. The runtime parent can therefore create the bwrap process while its own limit is high, then the child can successfully lower its inherited limit to 128, execute bwrap, and fail when bwrap tries to create its namespace child. A job containing four tasks does not imply headroom under a UID-accounted limit of 128. [R1]

Modern upstream kernel code adds an important nuance: NPROC accounting uses user-namespace ucounts and checks their ancestor chain. Creating a new user namespace does not simply reset all relevant parent accounting. The original --unshare-all flag therefore cannot be assumed to convert this into a per-job process quota. [R4-R7]

The observed same-real-UID count of 1,922 is strong pressure evidence for this mechanism. It is not an exact measurement of the target kernel ucount: namespace ownership/mapping and execution credentials matter. Do not report the arithmetic 1922 > 128 as unique causal proof.

In the inspected upstream bwrap source, the reported message is emitted after raw_clone fails; under the C error spelling the recorded suffix corresponds to EAGAIN. The source has different branches for EPERM and ENOSPC. The installed executable is byte-pinned but was not bound to that upstream source revision, so this is source corroboration of the observed message, not a syscall trace or an installed-source proof. [R3]

EAGAIN also has other documented creation causes, including system task/PID limits, cgroup PID limits and certain scheduling configurations. Those were not all measured. The leaf cgroup readings strongly disfavor exhaustion of the observed leaf quota; they do not prove that every ancestor constraint was available or that all relevant event semantics match the current documentation. [R2, R8]

The observed AppArmor restriction is a separate unresolved admission condition. A parent labelled unconfined does not establish the executable's post-exec confinement. The recorded EAGAIN does not identify a normal permission-denied failure, but resolving a capacity cause would still not prove that later user-namespace permission or probe checks will succeed.

Confidence statement: the shared-UID NPROC accounting mismatch is the leading, evidence-supported hypothesis. The exact observed failure class is adapter namespace admission unavailable with a resource-unavailable message. Unique cause and a working strong sandbox are not proven.

## Correct failure classification

Retain a distinction between public failure compatibility and diagnostic stage. A legacy public network_isolation_unavailable may remain fail-closed while a separate bounded receipt carries the following fields; the suggested subcategories below are a contract, not claims that the current product already implements them.

| Stage | Observable outcome | Receipt category | Qualification effect |
|---|---|---|---|
| Input/platform admission | Required platform, adapter or fixed interpreter absent | adapter_unavailable | Reject before candidate entry |
| Popen/preexec | Actual OS or SubprocessError before a successful adapter exec | adapter_start_failed | Reject; preserve bounded exception type/errno when available |
| Namespace setup | Adapter exits nonzero and records setup failure | adapter_namespace_setup_failed | Reject; this diagnostic additionally records resource_unavailable_message |
| Probe execution | Fixed target probe actually runs and fails a required assertion | admission_probe_failed | Reject; require evidence target stage was reached |
| Supervision | Actual timeout, output bound, ownership or cleanup failure | admission_supervision_failed | Reject; keep cause separate from real exit 124/125/127 |
| Admission success | Real fixed probe exits 0 with all required isolation checks | admitted | Only this permits later candidate checks |

For this diagnostic the receipt is namespace setup failure, actual returncode 1, Popen exception null, timeout false, overflow false. There is no direct numeric syscall errno field in the bwrap output: record the original message and its interpretation separately rather than fabricating an observed errno.

Current _run_bounded returns only an integer and discards spool contents, and _admit_bubblewrap collapses its nonzero outcome to one public code. A later implementation should preserve a capped admission-only result: actual exit, supervision status, bounded stdout/stderr and tool/source pins. It must not infer admission success from stderr text or inspect arbitrary candidate output for trusted adapter classifications. Keep every unrecognized failure fail-closed.

The original regression requires an admitted real baseline before its second-call limiter failure. Its required assertion remains sandbox_process_start_failed at that intended stage. A resource admission failure cannot be accepted instead. The existing failed gate is correct.

## Bounded, read-only capacity preflight contract

This preflight can improve diagnostics and avoid a predictably inadmissible launch. It is not a replacement for the actual strong admission probe, and it must never grant an admission certificate.

1. Calculate the prospective NPROC soft/hard values with the same pure clamp rule as the original callback, without calling setrlimit. Record requested limit, inherited limit and resulting accounting scope separately.
2. Record only finite allowlisted identifiers/counters. Do not read command lines, environments, credentials, arbitrary logs or user files. Bound each file, total entries, total bytes and elapsed observation time.
3. If using UID pressure to reject admission, identify tasks in the relevant accounting domain: same real UID and verified same user namespace. Count individually verified TIDs, or conservatively count one verified leader per process; do not automatically attribute a leader's entire Threads value to identical thread credentials. Record cross-namespace tasks and unreadable/racing entries as unknown. The existing scan is useful diagnostic context but lacks that namespace partition. A sequential /proc scan is not an atomic count: even verified entries may have existed at different instants.
4. For a known non-exempt caller, an observed count reaching the prospective cap can support a conservative uid_capacity_not_admitted policy decision. It is not proof that the later syscall must fail. Retain the observation interval, domain evidence and incompleteness flags; do not call a sequential scan an exact kernel ucount. Unknown executable privilege transitions or unknown accounting scope must produce capacity_unverified, not a claim of sufficient headroom. Partial scans may report individual witnessed tasks, but cannot certify the complete concurrent population.
5. Record the owned job's pids.current/max/events and, when already readable and authorized, the relevant ancestor constraints with a fixed depth bound and mount-option context. Do not change controllers, memberships, pids.max or namespaces. An unreadable ancestor is unknown.
6. A below-limit snapshot is advisory only. It cannot certify that future fork/clone succeeds: races, hidden ancestors and other kernel constraints remain. Proceed only through the unchanged bounded real admission path; fail-closed on any actual error.

Do not automatically replace 128 with visible_thread_count + 128, remove NPROC enforcement, ignore admission errors, switch to a weaker sandbox or disable user namespaces. Those would change the meaning or protection of the original experiment.

## Separate correction: an actual per-job task cap

A per-job task budget needs a runtime-owned accounting boundary that corresponds to that job. An authorized runtime can provide a delegated cgroup pids subtree with verified membership, finite pids.max, readback and cleanup. The limit counts tasks/TIDs, including the admitted adapter/monitor overhead; the envelope must specify whether its number covers the entire job or only a separately controlled candidate subtree. Ancestor limits still apply. This is a design change requiring its own source review and real enforcement evidence. [R8]

The controller must receive a trusted runtime receipt tying a particular job and leader to that verified boundary. Candidate code must not control the receipt, migration or delegation. Candidate entry must occur only after correct placement is established; failure to establish it is an admission failure. Keep cleanup/status evidence and never infer successful enforcement from merely requesting a numeric limit.

RLIMIT_NPROC may remain a separate UID-level defense. It is not interchangeable with a per-job pids quota, and a cgroup change does not authorize weakening an existing UID policy. The source comment that groups all existing limits as per-process should explicitly distinguish where a limit is stored from what population is counted. No such runtime/policy change was made in this work.

## Remaining evidence that could refine causality

Only if ROOT needs a more exact diagnosis: a single bounded metadata-only read can pin kernel release, installed bwrap package/version provenance, the executable's security.capability xattr, relevant readable own-cgroup ancestors and mount options, global threads-max/pid_max, and the caller's scheduling policy. It should not rerun bwrap or alter limits. A syscall trace or counterfactual higher-limit run was not performed and is not proposed here.

If that metadata is unavailable, retain the current cause ranking and unknowns. There is no need to manufacture certainty or run the same failing probe repeatedly.

## Primary sources and scope

R1: Linux man-pages, getrlimit(2), https://man7.org/linux/man-pages/man2/getrlimit.2.html . Real-UID task accounting, inheritance and limit lowering; current documentation, not installed kernel qualification.
R2: Linux man-pages, fork(2), https://man7.org/linux/man-pages/man2/fork.2.html . Alternative EAGAIN classes.
R3: containers/bubblewrap upstream main, https://raw.githubusercontent.com/containers/bubblewrap/main/bubblewrap.c . Retrieved content 115701 B, Git blob identity 0fc778e3b70d138628812c8955c2ed33aadbb23d, SHA-256 4e9fddbb0e0813f7c0a16c8ed0d7e33f3c7d156a7abd54bdc658c1e0431310f3. This is not asserted to be the installed binary's exact source.
R4: torvalds/linux upstream master, kernel/fork.c, https://raw.githubusercontent.com/torvalds/linux/master/kernel/fork.c . Retrieved content 87600 B, Git blob bff74c011b1dec5c7b818ba2bbf8b3436c067199, SHA-256 d68d20a3a2cd9a0d6e001b63b13f37a09fb8744d46d4d453ce8ca0531c5112c1.
R5: torvalds/linux upstream master, kernel/ucount.c, https://raw.githubusercontent.com/torvalds/linux/master/kernel/ucount.c . Retrieved content 9658 B, Git blob 94b70502dc9ded4de4a946b73141119efc3a26fe, SHA-256 262a7296d795e0ca2bbdc19e983ad94c1fb88cf8f4ea6189f83a348674704603.
R6: torvalds/linux upstream master, kernel/user_namespace.c, https://raw.githubusercontent.com/torvalds/linux/master/kernel/user_namespace.c . Retrieved content 38210 B, Git blob 2a5ae7f338f969a3f37311e9dc9124de44d4f5ab, SHA-256 e5777e16f961f889f24b2a622f160b5f58e783a352aa6ad2b0b848d3ce2a89f6.
R7: torvalds/linux upstream master, kernel/cred.c, https://raw.githubusercontent.com/torvalds/linux/master/kernel/cred.c . Retrieved content 22268 B, Git blob 5e10e0bdd11e93fc039ebe4cf130d7243aa9c8b7, SHA-256 2584a6c3c09952d22d9a6f75d8c47ac17f6cfa3af18bd37f62e57843dc7ba177.
R8: Linux kernel cgroup v2 documentation, https://docs.kernel.org/admin-guide/cgroup-v2.html . Hierarchical pids controller and event semantics; version/mount-option qualifications remain.

All source links are explanatory upstream references. The normal Git evidence pins above bind the actual job, source, tools and observed outputs. This note adds no native qualification and leaves 04/06 and dependent 05 native gates open.
