# Preserve the neuron owner through canonical Ready

Base: PR #8204, `99e6f229866c6291dd63bb34fa30d5ffb23a5ea5`.
This is an owner transaction seam, not a production model deployment, independent
EVAL qualification, or a measured learning/RSI result.

## Concrete problem

The existing `AgentdNeuronOwner` executes `InferenceControlModelPort`, validates
its full model-feature receipt, writes the sparse journal, and then advances an
independent witness. Calling that operation inside a staged neural builder would
publish state before later candidate, context, evaluation and currentness checks
could fail. The numerical checkpoint introduced in #8204 is computation evidence;
it is not a feature receipt and cannot be imported as an owner's publication token.

The change separates the same owner's computation from publication and connects
publication to the ordinary `AgentdState::start_canonical_intelligence` Ready arm.
It preserves the original journal, witness and recovery protocol. It adds no ledger,
checkpoint-import endpoint, raw-drive bypass, wire-installed model, or evaluation
trust shortcut.

## Preparation and publication

`NeuronRuntime::prepare_with_inference_control` calls the actual existing adapter
once, validates the complete configured model identity and receipt, checks the
registered subject/objective and exact frontier, and executes the existing pure
sparse kernel. It returns a non-Clone, non-serializable `PreparedNeuronTickV1` with
private fields. A live owner-incarnation capability, full configuration, full input,
model output and predecessor bind the preparation. Reopening the same files creates
a different owner incarnation. Dropping a preparation changes no journal or witness.

`commit_prepared` consumes that token, repeats request/frontier/witness checks,
then uses the existing journal compare-and-append and witness CAS. It never accepts
a caller's computed checkpoint. The existing immediate `tick` delegates to the
same preparation/publication implementation. This retains one model invocation but
adds a pure kernel preview followed by deterministic recomputation at journal
publication. It is not a zero-cost change or a claim of identical timing fields.

The canonical handle requires the original persisted V2 runtime binding and keeps
the complete frozen canonical snapshot. Trusted host enrollment must still verify
selected artifacts and owner authority; matching digest strings alone do not grant
model use. The staged owned request checks the actual NDU digest, run ID, objective,
body generation and snapshot before inference. The numerical compatibility path
remains a separate path with its existing semantics.

Only canonical Ready receives a private publication capability bound to its full
typed envelope and snapshot. Prepared-run clones share one capability, so concurrent
clones cannot publish twice. The ordinary Ready arm invokes the same commit method
tested here, with live RunStart checks and the real file-backed snapshot verifier
inside the original owner's lock. Expired Ready is rejected before journal write.
Owner lock contention returns unavailable rather than blocking a Ready thread behind
a model worker that may still be running after a cognition timeout.

Publication and run/context admission have separate owners. A subsequent admission
failure retains the acknowledged neuron receipt in a typed `AdmissionAfterCommit`
error; it does not pretend to undo the journal. The code does not create an atomic
transaction across authority, policy, neuron and run ledgers. Authority may still
change after a successful currentness observation; existing final-use checks and
owner protocols remain necessary.

## Explicit lifecycle and recovery

| Boundary | Result and ownership |
|---|---|
| Preparation, drop, late error, abstention, slow path or timeout | No neuron journal/witness publication. |
| Wrong owner, original input, checkpoint, witness or current snapshot | Rejected before a new journal append. |
| Journal I/O is indeterminate | Original poisoned-journal/reopen protocol remains authoritative. |
| Journal committed, witness CAS failed | Typed error retains the exact anchor and a non-Clone pending ticket with the original owner/input/envelope/snapshot. |
| Explicit pending reconciliation | Only the original existing CAS can run; no model invocation and no additional journal frame. Current snapshot/owner is checked again. |
| Reconciliation fails again | Ticket and runtime pending state remain available; no success acknowledgement is fabricated. |
| Reconciliation succeeds | Ticket is consumed; a second use fails. It returns state evidence and cannot recreate Ready or admit/dispatch a run. |
| Pending rollover | Original owner rejects it. |
| Authorized rollover or successor recovery | Host-owned files go to the original owner under current snapshot checks; original segment/witness validation remains in force. |

The runtime's original same-input `tick` retry and the new explicit
`reconcile_pending_tick` use one pending implementation. Wrong input or anchor does
not call CAS, execute the model, or append journal bytes. Reconciliation can finish
an already-written frame after the original Ready deadline expires; it does not
authorize new work. A revoked or replaced snapshot/owner still fails currentness.

The embedding host must retain unresolved typed errors/tickets. This patch supplies
explicit host maintenance APIs; it does not install an automatic daemon recovery
loop or serialize capabilities across restart. Cold recovery still requires the
existing independent authenticated intent/anchor and runtime binding. Journal
rotation also does not silently invent a witness-retention or witness-rotation
policy.

## Resource-accounting boundary

The existing V1 `execution_micros` boundary is retained: model/kernel work and
journal publication up to the witness CAS, excluding witness CAS/reconciliation
latency and the time spent awaiting canonical Ready. No unversioned fields or new
meanings are inserted into the old receipt. A preparation's journal-byte and
write-amplification values are projected commit sizes, not completed I/O.

The integration fixture separately measures the real file-witness CAS and the
commit call's wall time and writes the observations to the preserved test output.
These measurements come from a deterministic protocol fixture on a shared native
host, not a model benchmark; the intervals have different boundaries and must not
be compared as additive performance estimates.

## Verification and evidence

`VALIDATION.json` records exact source hashes, commands, runtime/toolchain identity,
selected and skipped test counts, failures, repairs and formatting. The evidence
archive retains the original logs and each as-tested source revision. Test counts
are not added across retries to imply more independent experiments.

The bounded checks exercise the actual full crates and their existing adapter,
journal, witness, canonical provider dispatch and signed-evaluation consumer. New
coverage includes no-write preparation; owner/frontier isolation; exact pending
reconciliation; actual NDU handoff; currentness/deadline failures; later callback,
abstention/slow-path/timeout nonpublication; concurrent clone consumption; a blocked
model versus Ready; typed witness uncertainty; downstream run-coordinator rejection;
real successor rollover; and cold recovery of real files.

The final RunStart currentness closure and model outputs in these tests are explicit
fixtures. The positive path enters the actual `build_plan`, invocation validation,
RunStart preparation and the same publication helper called by the ordinary Ready
arm. This is not a complete signed ObjectiveStart/Fleet/daemon boot. Signed evaluation
fixtures verify the existing protocol consumer and are not independently estimated
causal effects or cohort provenance.

The original #8204 19-test evidence remains separate; it is not silently rerun or
recounted here. Unrelated full workspace tests, browser/HIA activation, model
training and hardware benchmarks are outside this patch.

## Remaining production prerequisites

The frozen source audit did not establish an externally registered production
`NeuronInferenceControlPort`. A real selected worker, model artifact and final-use
authorization still need host enrollment. The other research encoder emits 1024D
FP32; the current neuron feature interface accepts at most 512 Q24 features and
bounded equally sized drive/prediction outputs. This patch does not relabel or
truncate those representations, fabricate calibration, or fill both output vectors
with the same scalar to force a zero prediction error.

The current signed evaluation bundle boundary also remains unchanged. Sealed
qualification/subject/cohort migration is a separate task. An owner-preserving
prepare/commit seam alone does not demonstrate recursive improvement.

## Artifact layout

- `SOURCE_MANIFEST.json` binds the exact base, as-tested and final formatted production/test sources.
- `VALIDATION.json` records the bounded commands and all failed and successful iterations.
- `sources/patch-v1.json.gz` through `patch-v5.json.gz` retain the complete original as-tested source payloads, including failed versions; each decoded payload has an independent SHA256.
- `evidence.tar.gz` contains original plans, commands, stdout/stderr, final JUnit, executed wrappers and the unrelated Clippy auto-fixes that were restored. It contains no Cargo cache or build output tree.
- `EVIDENCE_MANIFEST.json` records each archive member before compression. `MANIFEST.json` binds every published evidence file except itself.

Each compressed blob remains below the repository's 512,000-byte policy threshold.
Archive member names are relative and regular-file-only. When inspecting an archive,
verify its hash and member list before extracting into a new empty directory.
