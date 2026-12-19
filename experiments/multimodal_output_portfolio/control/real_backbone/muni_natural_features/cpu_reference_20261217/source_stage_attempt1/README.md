# Original source-stage launch remains unobserved

The create-only nineteen-file source preparation requested normal HeptaRuntime job `1a285340b86-774e-2b4a` on `rog`, using stable key `ndu-natural-source19-stage-20261217-v1`. Its exact request digest is `8fa5e158ef517b0180ee9b765b045829ac8d112f41c7d17f52537e48588ad7b0`. This request performs no model import, forward or scientific run.

The original launch returned `launch_unknown`. The normal status/read helpers reported that the original remote job directory is currently absent. A separate normal file-info read found no new stage receipt; the historical config still exists with its original SHA. The normal host health check succeeded. These current absence observations do not establish what happened historically.

Repeating the exact original process-start request only reconciled the same retained job (`reused=true`); it did not produce a new execution identity. Two calls to the supported retirement operation with the original digest also returned `retirement_unknown` and `future_original_launch_fenced=null`. The original request must not be replayed. A future launch fence is not yet established.

All raw observations are retained here. `payload.json` is the exact original stdin; `request_descriptor.json` references its Git identity and preserves every other request field. No original runtime journal, permission or request digest was edited. Natural admission and the frozen 36-plan model run have not been launched. The possible oversized remote-helper argument is under source investigation and is not a demonstrated cause yet.
