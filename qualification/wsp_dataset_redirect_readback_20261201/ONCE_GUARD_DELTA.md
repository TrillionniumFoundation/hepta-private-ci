# DRAFT-only process guard

The initial DRAFT was never executed. The revised manager wraps the unchanged `DatasetManager.observe` with a process-local `observe_started` guard before loading or writing state. This complements the durable fixed sidecar, which already rejects a new process after any started attempt. No transport, source credential, original journal or data gate is relaxed. Same-object repetition is now explicitly rejected without rewriting the sidecar projection.
