# Paired-control first-IO-error amendment V4

Prospective static-review correction before any rank-one execution.
If raw candidate create/write/sync fails, the benchmark first attempts an
ordinary stderr HEPTA_MEMORY_RANK_ONE_CANDIDATE_IO_ERROR_V1 frame with the
original error, prefix, path, returned byte count, digest and elapsed time.
Only then does it attempt the journal's candidate_persistence_error record.

Thus a second failure in the journal cannot replace the first error in the
attempted independent stderr record. Both stderr and disk can fail; this is
best-effort error retention, not a guarantee that failed storage can record its
own failure. Existing partial bytes and owned command output remain original.
The collector retains either candidate-IO or journal-unknown frames and refuses
complete qualification. No retries, new model calls, changed successful-case
oracle or altered measured timing boundary are introduced.
