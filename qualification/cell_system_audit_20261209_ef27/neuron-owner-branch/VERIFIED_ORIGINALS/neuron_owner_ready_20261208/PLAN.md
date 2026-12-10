# Opaque neuron preparation and canonical Ready publication

Frozen source: PR #8204, commit `99e6f229866c6291dd63bb34fa30d5ffb23a5ea5`.
The complete local `codex-rs` tree matches `3a7ddd930683959f987dd8b55283dd88c4917a08`.
The local reconstruction ancestry is not the upstream ancestry and will not be published.
Source hashes are recorded in BASE_SOURCE_MANIFEST.json before implementation.

## Observed defect and existing guarantees

AgentdNeuronOwner owns both NeuronRuntime and NeuronInferenceControlPort. Its only
tick method executes the exact InferenceControlModelPort adapter and immediately
commits SparseJournal followed by the independent witness CAS. That composition
has no nonpublishing preparation phase. Invoking it from a staged neural builder
would write durable state before later candidate/context/evaluation outcomes or
the canonical final-currentness fence were known.

The numerical PreparedNeuralState from #8204 is not a model-feature receipt. Its
SparseTick cannot reconstruct a trustworthy NeuronTickInput, selected model tuple,
or witness. Importing that checkpoint into the journal is excluded.

Existing runtime checks include subject/objective ownership, exact predecessor,
sequence/clock/body, capacity, witness preflight, complete model identity and output
binding, then journal sync and witness CAS. Journal uncertainty poisons the handle;
witness-after-commit uncertainty retains PendingWitness and requires reconciliation.
All of these behaviors remain material acceptance conditions.

## Intended implementation stages

1. Add an opaque, non-Clone PreparedNeuronTickV1 in the existing neuron runtime.
   Preparation runs the actual inference-control adapter and the pure kernel,
   retaining the complete request, model output, frozen runtime configuration,
   expected anchor and preview privately. It does not advance journal, sequence or
   witness. A private owner-incarnation capability prevents cross-runtime use,
   including across reopen of otherwise equal files/configuration.
2. Commit consumes that token, rechecks owner/configuration/request/frontier/scope
   and witness, then uses the existing journal commit and witness CAS. No public
   token constructor, raw-checkpoint import, parallel ledger or alternate witness
   protocol is added. A witness-after-commit error remains explicit; original tick
   reconciliation stays available and does not rerun inference for that pending
   input. Existing tick delegates to the same preparation/commit path, preserving
   model-call count and numerical state. The additional pure preview/recomputation
   and separated execution-time accounting will be reported rather than claimed
   cost-free or byte-identical in timing fields.
3. Add a host-owned canonical neuron handle around the existing AgentdNeuronOwner.
   It retains the complete frozen canonical snapshot and requires the existing V2
   runtime binding record. Enrollment of selected artifacts/current owner remains
   the composing host's responsibility. A new optional neural-stage mode passes a
   NeuronTickInput through this handle; the runner supplies the actual predecessor
   and validates objective, snapshot and body generation before model execution.
4. The staged worker retains the opaque prepared token through the remaining
   canonical stages. Only Ready can create a run/envelope/snapshot-bound one-use
   publication capability. Clones of a prepared run share that capability and
   cannot commit it twice. The actual ordinary Ready arm invokes publication after
   existing policy/admission checks, with live canonical and RunStart checks at the
   owner-lock boundary. The model adapter and exact witness remain authoritative.
   All later admission errors remain explicit; this does not create a distributed
   atomic transaction across independent authority, neuron and run ledgers.

The preloaded V1 and #8204 numerical staged paths remain explicit compatibility
paths. No sealed-evaluation or typed-evaluation-subject code is changed.

## Frozen behavioral checks

Runtime checks will cover preparation without durable writes, one actual model
call and matching numerical commit, foreign owner rejection, stale competing
preparation rejection, request/frontier failure before inference, model receipt
rejection without writes, witness preflight failure and witness-after-commit
reconciliation without a second model invocation. Existing affected runtime,
inference-control and journal regression families will be included because tick
delegates to the new shared implementation.

Canonical checks will cover a real owner preparation from actual NDU followed by
Ready publication, bound-envelope/snapshot substitution and duplicate use,
later callback rejection/abstention/timeout without publication, live authority
or RunStart rejection before journal write, and witness uncertainty preserved as
an error. At least one positive test will reopen the actual existing bound journal
and witness files and verify the committed checkpoint. Fixtures are explicit
protocol/model-contract fixtures; no external trained model or daemon deployment
will be claimed. Values and model-call counters are predetermined; no seed search
or tuning based on outcomes is planned.

Execution will use the repository's actual just test entry on isolated HeptaRuntime
Rog source/cache paths, Rust 1.96.0, two build jobs and an owned TMPDIR. The neuron
filter will select affected runtime/inference-control/journal families; the Agentd
filter will select only the new bridge tests. The existing #8204 19-test evidence
is retained and will not be counted or rerun as new coverage. Exact commands and
filter counts will be frozen before execution, after test compilation scope is
known. Required just fix and just fmt follow necessary tests; no behavior rerun
will be made merely for formatting. Failed attempts and exact source hashes are
retained separately.

## Remaining integration boundary

Static search of this frozen codex tree found the public port contract, its real
receipt-verifying adapter, and test/internal receipt-port implementations. It did
not establish an externally registered production NeuronInferenceControlPort.
The real 1024D software-encoder research path is a different interface and exceeds
the current neuron feature limit of 512; a valid projection/model/profile and
deployment enrollment cannot be inferred from matching numeric vectors. That
separate adapter work is being audited independently. This patch will establish
the owner-preserving transaction seam and Ready caller, not declare production
activation, calibrated model efficacy, learning improvement or RSI completion.
