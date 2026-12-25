# objective.compiler final-candidate qualification trigger

This marker records the historical user-authored branch-event mechanism after
source and implementation-map authoring. Restoring or formatting the marker is
not itself evidence that a workflow event was delivered. The read-only workflow
candidate routes to the existing `integration/rust-reviewed102-full-ci-22661`
branch or to an explicitly supplied immutable manual input; it does not recreate
the retired development branch. An actual run must record the event, ref, exact
candidate commit and tree. Source-authoring and map-migration work must finish
and be committed before the original clean-source qualification procedure.

The marker is not a pass receipt and grants no implementation, acceptance,
activation, promotion or release authority. Only the immutable workflow inputs,
observed command results, log/artifact digests, evidence projection and external
acceptance records determine those states. Missing, queued, cancelled,
incomplete or failed execution remains unverified. The held whole-tree
source-export/target-host pipeline is not activated by this marker.
