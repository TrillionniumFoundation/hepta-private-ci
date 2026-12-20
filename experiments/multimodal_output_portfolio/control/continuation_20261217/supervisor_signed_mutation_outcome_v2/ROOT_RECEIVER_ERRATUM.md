# Original-log receiver correction

The first metadata-only receiver invocation (`b3016e`, exit 1) reconstructed both original logs correctly but expected the literal `TIMEOUT`. The retained Nextest log uses `TRY 1 TMT` and `(test timed out)`. The receiver now checks those actual markers and their count. No source, native job, request, log, timeout, or test result was changed or rerun by this receiver correction. The feature run retains both original first-attempt timeouts; the separately requested serial recheck retains its own original job and normal result.
