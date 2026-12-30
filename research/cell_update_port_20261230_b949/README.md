# Concrete CellHead update port — continuation 2026-12-30

Status: implementation checkpoint; native tests and owner integration have not yet executed for these bytes. This branch is not main or a production deployment.

Base: 56d6dd015981a7cd8b6dc2c55d5ddce32e25646d. Current main was separately inspected at 82165fa95b6b703256419d9e8ec070bcde0c8c90; its newer generic/writable wrapper is not silently copied into this research base.

The concrete single-generation port validates request bindings and action-row parameter masks, invokes the existing ridge solver, retains the actual payload by its digest, records preparation-through-encoding elapsed time and solver invocations for all attempts, and preserves a prior candidate on failure. That interval ends before final receipt/cache assignment: it is not whole-call wall time or a hard preemptive deadline. Exact candidate retries replay their original receipt and report zero new solver invocations separately; replay is not a second training benefit. Memory accounting is an explicitly conservative incremental storage bound, not a measured heap/RSS peak. Input encoding, admitted dataset storage, allocator metadata and external permission remain separate host responsibilities.

Six native test groups are authored. They cover the numerical candidate and payload decode, changed-row masks and binding failures, exact retry and changed-request conflict, NoUpdate and preflight costs, invalid prior/parameter mappings, and distinct full request bindings despite identical numerical payloads. The last group varies frontier, credit, parameter mapping, dataset and trainable mask independently.

The Agentd adapter now accepts a retained update through `PreparedCellHeadPublicationV1::prepare_update`. It requires the same dataset, exact payload and full update binding in lineage, then uses the existing durable artifact publication path. Its integration test checks missing lineage and wrong-dataset rejection, actual owner publication, owner restart, cold read from committed files, real prediction and source withdrawal. Source permissions and owner keys are synthetic fixtures, not real users. Neither the six native groups nor the owner integration is claimed as passed until actual execution records are added.

The source work was recovered from tool-recorded edits after the temporary execution environment disappeared. This checkpoint provides durable source before continuing remote verification. It does not reconstruct an old execution record.
