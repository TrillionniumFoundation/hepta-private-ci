# Two original Phase A owners before historical HELD

Status: **proposal, not an actual runtime qualification**. The scientific study
remains DRAFT. No GPU, checkpoint, cloud allocation or provider call was made by
this work. The existing scientific candidates, DEV selection, HELD arms and
budgets do not change.

## The missing gate and the smallest integration

The current inner `PACKS.json` may say COMPLETED before the entry's final budget
check returns exit 1. `Study.admit_parents` correctly authenticates whole packs,
original RESULT, all DEV records and deterministic selections, but those are
not an outer terminal receipt. A provider status of succeeded is also not a
whole-fetch receipt: current `Engine._refresh` retains terminal success even
when its subsequent artifact-cache operation fails.

Add `parent_admission.py` to the scientific source closure. Immediately upon
entering `Study.admit_parents`, call `admit` on the exact canonical admission
string embedded in the private B configuration. Its SHA is itself bound by the
controller's immutable B config/code and the formal job payload. This is not a
new ninth whole input. Keep all existing inner pack and selection checks. Just
before setting `global_dev_gate`, call `match_contents` on the two original
content records and the rebuilt global DEV barrier. Persist the exact admission
and original owner bytes in B OBSERVATIONS. Only then may `phase_b` prepare the
model and cache HELD. `study_integration.patch` shows the local insertion points;
it has not been applied to the root's files.

The same admission bytes and global barrier are used for B/full and B/noprice.
The two B code/config hashes still differ by parent and input mapping. No A
output changes the frozen scientific protocol: the admission is a post-A
execution commitment under that unchanged protocol. The controller must check
the actual final code length against the existing 262144-byte limit.

The expected runtime mapping is explicit:
`external_runtime_qualification.owner_runtime_contract.supervisor_source_sha256`
must equal the existing
`external_runtime_qualification.owned_supervisor_source_sha256`; the inserted
gate refuses a mismatch. The former also binds the exact formal profile,
runner and adapter source identities. Do not confuse the scientific numerical
profile SHA with the official provider Profile fingerprint.

## Authority and exact controller sequence

The existing authorized controller and its private original job ledger are the
trust root. A new boolean called `provider_verified` would add no authority.
`parent_admission.py` deliberately returns
`provider_authentication_established_here=false`. Its success means that the
controller's exact commitment is internally consistent with the actual B
inputs. A caller able to replace the controller, its authenticated response
bytes and the submitted B code can forge the entire local record. This design
does not claim resistance to that threat. It is also not a hostile-Python
sandbox; both scientific source and supervisor are curated and immutable.

For each original A job the controller must:

1. Retain the original submit key, profile, code SHA and returned job identity.
   Submit once through the qualified complete-input API. An unknown original
   attempt is reconciled through that original identity, never replaced.
2. Obtain a **fresh original** official `status` response with state succeeded,
   integer exit code 0, execution stopped and group not alive. Require one
   submit attempt, the original code and all five job-identity fields. Preserve
   the complete response bytes. A retained response is not relabeled fresh.
3. Authenticate the artifact manifest against the size/SHA in that response.
   Fetch every declared artifact plus stdout and stderr through the original
   official `fetch`, retain each complete fetch JSON, then independently read
   and hash the complete locally saved file. Status alone does not do this.
4. Read and bind the real supervisor launch/final receipts. Require complete
   wait4 usage, exit 0, reaping and certain cleanup. A child-generated success
   flag, incomplete wait result or unknown CPU is not eligible.
5. Open all three whole packs using the existing `owned_io.Pack`, verify every
   CRC/member, match PACKS and RESULT and rebuild both original DEV seals and
   the global selection barrier using the existing selection code. Preserve
   both originals and all rejected/failed evidence.
6. Only after **both** A chains pass, emit the canonical admission, hash it, and
   construct the B code/config. This ordering is enforced by the controller,
   not by wall-clock fields supplied by the scientific child. The source and
   actual controller readback still require qualification before execution.

An already authorized GPU allocation may be retained under the same complete
owned lease between jobs. Each preceding job must nevertheless be terminal,
cleaned and fully fetched. The final allocation release is a separate original
official action/receipt/cost; this admission has no release field and establishes
no release fact. No foreign assignment or unknown job is adopted or cancelled.

No new signing key is needed for this trusted-controller deployment. If an
untrusted party must later transport admissions, a signature from an external
controller key unavailable to the worker could authenticate that transport;
an in-worker self-signature would not supply provider authority.

## Official schema provenance (Runtime PR244 source)

All locations below are in `TrillionniumFoundation/hepta-runtime` at
`a12c1cfda93278ddc17638e55e3d022f3d59f655`. `SOURCE_MAP.json` records complete
file SHA/byte identities and exact function locations. This source passed its
previous offline controls; installation, GPU operation and actual whole-input
provider smoke remain separate qualifications. It does not replace the older
runtime frozen for the unrelated four-job Renewal study.

| Admission field | Producer and binding in existing source |
| --- | --- |
| job_id, payload_sha256, endpoint, kernel_id, session_id | `hepta_colab.py::identity` (325) / `check_identity` (329); copied from the original job ledger and compared against the original remote status/manifest, not selected by the child |
| state, code_sha256, submit_attempts, artifacts, cloud_receipt | `public_job` (334); the original status result is printed directly by this CLI, without a router-style `{ok,result}` envelope |
| cloud_receipt.exit_code, cloud_execution_stopped, cloud_process_group_alive | `remote_runner.py::_hepta_main` (terminal status near 337); `Engine._refresh` (511) rejects terminal-without-stop and success-without-integer-zero |
| cloud_observation=fresh, refresh_error=null | `Engine._refresh` (563); cached/retained and unavailable are different observations |
| artifact_manifest_size / artifact_manifest_sha256 | runner terminal status (339), independently checked against complete remote `artifacts.json` by `_refresh` |
| artifact manifest entries keys | runner (304 onward): `stdout`, `stderr`, plus each exact declaration. Each entry is `{remote_path,sha256,size}`; manifest has five identity fields, `entries`, `errors` |
| full fetch | `Engine.fetch` (666): `{job_id,artifact,path,sha256,size,verified:true}`; optional `source=retained_verified_artifact`. `_verified_bytes` (643) verifies full bytes. The controller additionally hashes the saved local original |
| whole input identity | `whole_inputs.py::prepare` (85) snapshots complete source files; `stage` (113) requires the original claim/payload/profile/one attempt before complete upload and readback |
| INPUT_RECEIPT | runner `_hepta_install_inputs` (49): schema `hepta-whole-inputs-v1`, five job-identity fields, `phase=before_user_child`, `complete=true`, `files` as original `{name,bytes,sha256}` list, `inputs_sha256`, `user_code_started=false`, and CPU/wall |
| inputs in official status | `public_job` (334) returns the original input list and its canonical SHA; admission compares both to the original INPUT_RECEIPT |

`hepta_colab.py::canonical` (54) uses `ensure_ascii=False`, sorted keys and compact
separators. The input digest in this proposal uses the same sorted compact
encoding with explicit `ensure_ascii=False` in `input_digest`. Both encodings
are also byte-identical on the
**actual admitted domain**: `whole_inputs.py::validate` (32) permits only
ASCII `[A-Za-z0-9][A-Za-z0-9_.-]{0,95}` names, lowercase hex digests and integer
byte counts, with exactly those three fields, sorted by name. No path, Unicode
metadata or floating value enters this input list. This is a source-derived
equivalence, not a claim about general arbitrary JSON encodings.

The remote manifest can be retained by the trusted adapter when `_refresh`
reads it. Alternatively, its original bytes can be reconstructed from the exact
identity/entries/errors using the runner's `atomic_json` serialization
(`ensure_ascii=False`, sorted keys, compact separators, no LF). This is accepted
only if the reconstructed byte length and SHA equal the authenticated original
terminal commitment. Label that method accurately; it is not an additional
provider fetch. Never merely hash a newly normalized JSON and call it the
original manifest.

## Exact artifact and input mapping

Freeze the seven A declarations below; stdout/stderr are two implicit entries.
All nine require original complete fetch and independent local whole hashes:

```
science/WEIGHTS.zip
science/CAUSAL.zip
science/OBSERVATIONS.zip
science/PACKS.json
owner/OWNED_LAUNCH.json
owner/OWNED_FINAL.json
INPUT_RECEIPT.json
stdout
stderr
```

The B input mapping can use the original model source, own checkpoint, scientific
source bundle, both original A OBSERVATIONS packs and own A WEIGHTS pack; keep
the already planned complete-object slots. The admission and both tiny original
PACKS receipts are inline private config/code, not separate input slots. Whole
objects remain within the existing per-object32MiB, aggregate128MiB and max8
contracts. B need not receive the other parent's WEIGHTS or either CAUSAL pack:
the controller already fetched/verified them and their whole commitments remain
in the admission. Actual own full-state candidates still load from the original
own WEIGHTS and are compared to their DEV-sealed descriptors.

Each `parents[arm].content` is exactly:

```
bindings: original ALL_DEV_SEAL.bindings
completion_pin: bytes/SHA of original standalone PACKS.json
packs: {WEIGHTS.zip, CAUSAL.zip, OBSERVATIONS.zip: original whole bytes/SHA}
result_pin: original OBSERVATIONS/RESULT.json bytes/SHA
all_dev_seal_sha256: existing selection.digest(original seal)
selected_candidate_map_sha256: digest of each fixed label's selected DEV id,
                              exact candidate SHA and original metric SHA
```

These fields are independently rebuilt from B's authenticated inputs, then
compared exactly to the admission. The original inner verification of all56
records and 23 selections is retained, not replaced by a claimed selected map.

## Minimal GPU worker supervisor

`gpu_supervisor.py` uses only the standard library and Linux ownership APIs.
It creates a durable launch before one fork/exec of the exact entry/config under
the exact Python binary with explicit `-B -u`. The private bootstrap should also
use `-B`; the worker does not depend on an inherited bytecode environment flag.
It never calls setsid/setpgid, never changes the GPU
address-space limit, and inherits the official file-size limit. The provider's
user process remains the original process-group leader; all scientific work
stays in that group. The entry's soft3000CPU/3000wall remains unchanged; worker
RLIMIT_CPU is3000/3300 and supervisor hard wall is3300 within the formal3600 job.

The supervisor requires one thread, default SIGCHLD, no existing children,
Linux subreaper and pidfd support. One reaper owns wait4. An unexpected adopted
descendant is killed/reaped and makes the job fail, even if its CPU is known.
Missing reaping or uncertain cleanup returns UNKNOWN_CLEANUP with full-science
CPU `null`, retains the known waited prefix, and exits nonzero. The official
outer runner must then clean its own group before reporting a terminal state.
It is never safe to start B from the supervisor receipt alone.

Costs have distinct scopes: `scientific_cpu_seconds` is the complete actually
waited worker usage (including descendants it actually waited); adopted orphan
usage is separately recorded and added, but makes success ineligible.
`scientific_wall_seconds` is from before fork through complete reaping.
Supervisor cumulative self CPU and wall through its report prefix are separate;
final report/exit tail is explicitly unmeasured. Formal input staging,
allocation/setup, complete fetch and final lease release are separate original
receipts/costs. Do not sum inclusive entry/leaf costs again, and do not call the
worker's complete cost the entire provider/allocation cost.

After OWNED_FINAL is written, a late fsync/deadline or process exit failure still
invalidates the run through the mandatory original official terminal gate.
Likewise, an inner COMPLETE PACKS followed by entry exit1 remains ineligible.

## Qualification state

The first local attempt retained its exact source/log: one manufactured admission
control passed; all three process controls refused before fork because this
executor has no `/proc/self/task/<pid>/children` view. No worker was launched.
The required Linux precondition was not weakened. The final supervisor source
also bounds the diagnostic error ledger and waited-child census. The unchanged
final source was subsequently qualified once on Linux in run46405187801,
job141801602345, commit a6e3498eae70bc924fd6e6f81d64d6e46967adf0.
All four controls passed in0.220seconds, including six real short worker
observations. The complete17078-byte log has SHA256
cd820ba022a651ec224d747c4e5d235eef80fc9dab85cbc6373c420be3075258.
Complete child results are in LINUX_CONTROL_VERIFICATION.json. This is still
not a GPU/provider smoke. The original local refusal, capability observation
and pure-control revisions remain losslessly preserved in the Git history.

The exact integration patch was then applied by the root study owner to the
actual Study source (27801 bytes, SHA256
55aac046b370a4b2731aaf300a1cd4effa1938d688490408311ecac35e73758c).
The separate two-control integration suite calls its real `Study.phase_b()` and
`admit_parents()` methods with manufactured original-response bodies. Missing
canonical admission, a wrong committed SHA, and an original formal exit1 each
refuse before any parent Pack, model preparation or HELD cache access. The
exit1 case retains successful inner-owner claims to verify that the outer
failure takes precedence. PA.admit and the production gate are not replaced.

Both controls passed once in0.085seconds. Their complete2161-byte log has SHA256
7fe835f9b7a406e1f1abded59ce12e5f431449bee666f1e88106bf874bee9f2a.
STUDY_GATE_VERIFICATION.json retains every source pin and measured prefix;
the0.501290528CPU timed interval includes NumPy/source import and is not the
entire process CPU (the separately recorded cumulative prefix is0.593423506).
No Torch, parent pack, provider or model was used, and the original four Linux
controls were not rerun. These controls establish failure ordering in the
actual study integration, not provider authority or GPU qualification.
