# Learning two views of a completed tool run

The existing [SDK adapter](../adapter/LIVE.md) has no permission to
read answers. The [single-answer harness](README.md) rejects multi-item
runs. Introduce a separate trusted host helper for the existing
single-agent, bounded function run where structure **and** displayed
terminal answer are approved separately. No listener, discovery,
remote service, replay of tool arguments or access to raw stream text.

Keep the original structural owner unchanged. Give it priority and
verify the complete stream inside its original finish method. Only
a fresh successful structural learning commit may feed the answer
observer. A failed, shadow-only or duplicate terminal must leave the
reply payload unread. Bind the source and event to the structural
owner's actual opaque identity and unit. The host must supply the
displayed text lazily under its own permissions. Require the same
completed plain text, agent, message identity and final output in
the verified final result. Support independent local score and write
permissions. Reject mismatches or expiration. Never surface content
in a receipt. Verify no model change or raw test canaries on disk from
the additional observation. No new cross-process or joint atomicity
claim. Surface partial completion. A persistent structural commit
and missing volatile update are intentionally distinguishable from
two commits. No replay to recover a missed answer from a past task.

Run synthetic fixtures for acceptance, denial, mismatch, expiry,
cancellation, loss of memory, duplicate after restart and withdrawal.
Invoke the actual offline SDK Runner with a local synthetic tool and
no credentials in the pinned CI environment. Separately count
potentially supported shapes across successful and unsuccessful public
episodes. Record why explicit ownership and opt-in cannot be inferred
from those historical shapes. No external tool actions.
