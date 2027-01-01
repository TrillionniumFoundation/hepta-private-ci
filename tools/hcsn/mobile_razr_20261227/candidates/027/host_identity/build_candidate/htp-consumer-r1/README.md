# Explicit HTP316 Notes evidence route

This is a new, read-only consumer for the 027 App-owned HTP316 path. It does not
replace the original 026 GPU consumer, start a task, run a model, dispatch an
input, or authorize cleanup. It requires an explicit successor controller and
the corresponding installed artifact identities.

The original consumer snapshots remain byte-for-byte unchanged. Shared fixed
stem/head parsing, exact numeric candidate fields, typed Notes children,
literal title/body checks, independent effect readback and saved/reopened goal
checks are retained. `SOURCE-REUSE.json` identifies the copied functions.
`FULL-WORKFLOW-REUSE-REVIEW-r2.json` records that the complete original Notes
validator differs only in five explicit backend/route identity substitutions.

## Entry points

Load these three modules together from the reviewed, pinned source bytes:

* `htp316_receipt_contract.py` defines the exact HTP profile, fixed F64 state and
  FP32 parameter identities, runtime binding, and installed-artifact anchors.
* `htp316_native_journal.py` validates the exact JNI journal and Java holder
  diagnostics. This layer returns content consistency only, never business
  completion.
* `ordinary_htp316_note_workflow.py` joins that journal to the original Notes
  workflow, candidate/round objects, real dispatch receipts, owned state chain,
  independent effect captures, saved note and reopened text.

The future controller must explicitly set
`controller_evidence_route = "hepta.htp316.controller-evidence-route.v1"`, select
`hepta-leased-stem-htp-fp32-f64-state316-notally`, `compute=npu`, the original
Notally target in user 10, and general mode. An old 026 state without this route
is rejected; no existing state or lease is modified by this package.

`htp316_route.py` pins the three module byte counts and SHA-256 identities. Its
`load_modules` compiles only those already-verified bytes with isolated local
imports; it does not execute a timestamp-valid `.pyc`, reuse a foreign module
cache entry, or alter `sys.modules`. `configure_route` additionally loads the
exact model payloads and requires the independent deployment dictionary before
returning the configured modules. `route-qualification-a3` records 2/2 actual
HOST checks of import isolation and changed-source rejection, with complete
stdout/stderr. These are distinct from the 20 receipt/contract checks.

Construct the model specification with this contract's `load_model(stem, head)`
using the exact original payloads. Configure the workflow once:

```python
installed = contract.Deployment(
    independently_observed_apk_sha256,
    built_and_installed_jni_sha256,
    packaged_artifact_manifest_sha256,
    independently_observed_app_uid,
    independently_observed_main_process_name,
)
workflow.configure(original_notally_api, model_spec,
                   original_journal_identity_verifier, installed)
```

The deployment values must come from the original controller's installation
and artifact checks. Copying them from a task receipt would remove the
independent identity anchor. The original Notes API and journal verifier remain
required; the consumer does not synthesize substitutes.

`bind_paths`, `paths_for`, `allowed_path` and `parse_record` provide bounded
read-only collection support. `validate(data, state, identity, owner, terminal,
control)` is the complete success validator. `validate_cleanup` checks the same
normal successful task's native cleanup but explicitly does not claim business
completion or display-cleanup authority.

## Native and owner binding

The successful path must contain one actual affine open, one `begin_event` and
eleven ordered dense receipts for every owned numeric forward, then the control
worker's retire receipt and the original owner's successful close. Every call
has the same task, worker generation, runtime-binding hash, App UID/PID/TID,
opaque session, original deadline, model and head. The sequence is contiguous;
receipts cannot be replayed, omitted, inserted, reordered or borrowed from a
different backend.

Each dense receipt must contain its fresh raw QNN result: profile 3232, the
fixed one-node/four-tensor graph shape, expected output dimensions, finite and
accepted output, successful execute/profile return codes, positive BASIC 3004
events and complete profile. The affine readiness receipt is accounted for
separately and does not count as business inference. Hardware counts come from
the journal itself, then are compared with Java diagnostics and owner counts.

The runtime binding commits the actual APK/JNI/artifact identities, task/owner,
runtime generation/configuration, virtual display lease and original work
deadline. The native journal stores its exact hash. Java thread IDs and native
TIDs remain separate fields.

Candidate forwards are joined to the validated trace by actual round/candidate
IDs and original deadlines. Receipt forwards are joined by the actual attempt
and dispatch-receipt hash, then bounded by the independently captured effect
time. Native call times must fit each independently recorded owner window;
their array order alone is insufficient. All native calls must finish within
the original event deadlines. Cleanup does not renew those deadlines.

The v1 producer does **not** serialize an explicit bank epoch, graph handle or
Java call-bracket timestamps. The report therefore names its lifecycle identity
`derived_session_bank_scope_sha256` and sets
`explicit_bank_epoch_observed=false`, `graph_handle_observed=false`, and
`java_call_brackets_serialized=false`. This derived scope combines the actual
single-open session, original runtime/task/worker, native owner and exact open
receipt. It does not fabricate unavailable fields. Hardware precision is not
observed or claimed, and nested profile durations are not summed.

Normal successful cleanup requires bank/control/runtime/environment cleanup,
retirement, closed phase, original owner close, matching exact receipt hashes,
zero retained handle and successful Java cleanup publication. Partial open,
failed/unknown close, close retry and reconciliation paths are rejected by this
success route. Such evidence can remain useful for a separate failure or
reconciliation review; it cannot be relabeled as task success here.

## Producer fixes required

Source review exposed three real gaps in the frozen 027 proposal producer:

1. Numeric events omitted `owner_round_id`, `owner_candidate_id`, and
   `feature_snapshot_elapsed_ms`, already required by the exact consumer.
2. The leased macro unconditionally labeled its backend as Adreno.
3. `LeasedStemOwnedTrace.capture` existed but was never called by the policy.

The independently reviewed successor is
`../trace-compatible-r4/java/source/org/trillionnium/hepta/local/GeneralAppHcsnNoteProposal.java`,
40,506 bytes, SHA-256
`113d0462d7e63299eb06148884c394437e7912095db4a58eeb7012d306422286`.
It adds the actual object IDs/time, selects the backend from the existing
`usesHtpDense()` branch, and captures the actual owner on its original worker.
The original effect-event bytes and selection/state/deadline logic are
unchanged. Adoption requires the Android owner's explicit successor source
manifest and actual Android compilation; this consumer never relaxes its
fields to accept the broken producer.

## Qualification and limits

`qualification-a2/RESULT.json` records 20/20 targeted HOST checks, exit 0, with
source hashes and complete outer stdout/stderr/execution record. A small
hand-authored protocol specimen is labeled `HOST_FIXTURE_ONLY`; it exercises
the native receipt checker and never passes the full Notes business validator.
Negative cases cover shell UID, foreign runtime, missing HTP execution,
replayed call sequence, numeric type mismatch, foreign owner TID, CPU fallback,
unknown cleanup, native time outside the independent owner window, and
self-reported artifact substitution. Cleanup-only checks additionally reject
foreign owner, target and runtime identities against the original controller
journal; they do not rely only on a matching generation and display. The exact field sets are checked against
the fixed C/Java producers.

No Android compilation, QNN execution, actual phone inference or saved/reopened
business run was performed by this qualification. The consumer checks supplied
evidence consistency and depends on the original controller's real collection
and identity checks. A JSON report by itself cannot attest a physical device.
No actual business success, new trained foundation model or measured phone
benefit is claimed.

At most 202 model forwards produce 2,427 native call records. This route's
bounded total is 2,686 files, with 65,536 bytes per native/model record and the
original 4 MiB bound for task records. The old GPU collector's 256-file limit
must not be silently reused or globally widened; the future explicit HTP route
must install this separate bounded collector.
