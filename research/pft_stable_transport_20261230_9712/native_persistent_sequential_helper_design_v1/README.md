# Persistent sequential helper: design-only delivery

This package contains a source audit and a small proposed protocol. It includes no runnable helper, does not authorize a new run, and does not alter the fixed Hepta or Runtime sources.

The concrete gap is the result boundary: existing run_native_batch waits for EOF and returns after helper termination; current Runtime success requires postexit snapshots. A live per-query reply therefore needs a new schema and a deferred generation-level final acceptance.

Files:

- SEQUENTIAL_HELPER_AUDIT_V1_ZH.md — complete conclusions, source lines, limitations and next implementable step.
- PERSISTENT_SEQUENTIAL_PROTOCOL_V1.json — finite proposed one-helper/88-request contract, authorized=false.
- SOURCE_BINDING_V1.json — exact source identities and honest full/partial reading coverage.
- MANIFEST_V1.json — identities of this README and the three documents above.

The completed single88/batch88 experiment remains unchanged. Its final public projection is commit 2db26d8849500354ef1a5cd8de0de6eff4b9e446. This package performs zero new native calls, model calls, H requests or ref updates.
