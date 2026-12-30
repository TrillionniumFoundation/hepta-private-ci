# Isolated Windows job termination contract experiment

This candidate does not modify the Rust product, its public admission refusal,
its cancellation code, or the running four-package qualification. It adds only
this standalone Microsoft SDK diagnostic and its source-bound CI entry. No
production code consumes the experimental result.

## Questions and exact checks

The two affirmative cases use an unnamed private job, one owned root, one real
descendant created by that root, and one initially suspended owned executable.
The nested case puts the workload in a child job while the suspended executable
belongs directly to the parent job. Before the time limit, the program verifies
each original native process handle and its actual membership. It also proves
that an additional suspended association succeeds before closing the job.

Only the private job's fresh kill-on-close configuration is eligible. The
candidate reads the original limits and sets a one-tick user-time limit with the
documented terminate-at-end action; it never resets that limit. It resumes the
suspended executable and observes within one absolute 5,000 ms deadline.
Acceptance requires the job signal, the three original process handles all
signaled, their documented quota exit status, a persistent job signal, and the
refusal plus native termination of a subsequent suspended association. Neither
an accounting count nor a termination API's success is a terminal oracle.

The negative cases retain every original handle: an actual unarmed 5,000 ms
native wait expires without changing limits, and an existing user-time limit
is refused without replacement. These outcomes remain refusals. Their later
owned-fixture cleanup is separately reported and cannot change the operation's
result. Cleanup has a fixed budget established when each fixture is created.

All processes are copies of this exact compiled diagnostic; no external target,
service, credential, process search, permission change, or sandbox bypass is
involved. The program uses original process handles, native creation-time
bindings for the one descendant, and private fixture directories. It never
targets another task's process or job.

## Limits of this experiment

The extra process consumes one process slot and CPU accounting. This is not a
transparent replacement for the existing cancellation contract. It does not
establish compatibility with arbitrary ancestor jobs, active-process quotas,
CPU-rate controls, preserved descendants, protected processes, low-resource
conditions, or abnormal supervisor termination. A failure or timeout is not a
production admission result. The negative tests retain ordinary owned handles;
they do not demonstrate that the complete Rust token/ACL/desktop owners have
been connected to a production retention registry.

The C++ probe is built with the existing fixed-source MSVC setup helper and
`/W4 /WX`. Compilation, native PE architecture, the full observations, and exact
source bytes are recorded. This is a standalone platform contract experiment,
not a Cargo, Clippy, nextest, original four-collector, or whole-package PASS.

## Primary documentation checked

- [End-of-job time action](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_end_of_job_time_information): the terminate action signals the job and rejects additional assignments until the limit is reset.
- [Job limit information](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information): CPU time is accounted periodically; setting a user-time limit adds the current accounted time, and preserve-time and set-time flags are mutually exclusive.
- [SetInformationJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-setinformationjobobject): read current limits before changing a subset.
- [Nested jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs): descendant-job resource accounting is aggregated; job termination includes child jobs.
- [AssignProcessToJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject): exhausted user-time limits reject and terminate the proposed process; hierarchy restrictions are independent possible failures.
- [ResumeThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-resumethread): the return value is the previous suspend count.
- [TerminateJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-terminatejobobject): a termination request is not substituted for the observed terminal conditions above.

The original four production gaps, prior LEAK evidence, and prior native
failures remain unchanged. Real results from both Windows architectures are
required before considering even this mechanism for a production source delta.
