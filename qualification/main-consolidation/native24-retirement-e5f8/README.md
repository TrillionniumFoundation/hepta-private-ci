# Historical workflow source

Retain the exact historical cancellation workflow under qualification with its source commit and original event/group boundaries. Do not restore it to active CI. The current original native24 research workflow was read in full and pinned: it uses the same branch/group, cancel-in-progress false and different path triggers, so this review does not substitute an inert cancellation record for native24 execution or claim to cancel a current run.

The complete 24-line add-file donor diff and 483-byte source were read. This is a one-time branch-specific concurrency cancellation trigger: push only on research/native24-owner-adapter-20261210-local and only for its own workflow path, same pft-native24-agentd-${github.ref} group, cancel-in-progress true, contents read, and its only job has if false. It adds no Rust runtime or validation assertion.

No historical cancellation, CI dispatch, native test or queued-run state is inferred or performed. The genuine source commit remains the source-history parent of a future normal merge.

The `.source` file retains the exact original mode and blob. `SOURCE_RETENTION.json` binds the real source head, ordered parents, all actual bases, current disposition and supporting states. No source branch, protected HIA ref, CI run or external repository was changed by this review.
