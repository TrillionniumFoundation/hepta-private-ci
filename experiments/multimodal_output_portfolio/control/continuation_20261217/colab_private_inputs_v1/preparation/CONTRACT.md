# Colab private inputs and child-process limits — independent v1

Status: PREPARED, NOT DEPLOYED, NOT EXECUTED. This package adds an actual normal-interface capability. Preparation did not allocate a runtime, upload inputs, execute the helper/SDK/application, import or compile the proposed modules, run a model, or update a ref. ROOT alone controls deployment and science execution.

## Original interface and version boundary

The preimage is the normally read ROG v13 base/adoption router and current Colab adapter, runner, scoped-account launcher, profiles and external dispatcher. Full reversible changes are in EXACT_SOURCE_DELTAS.json. The new helper is colab_private_protocol.py. This is a new release; the original COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED interface did not already support these inputs.

The original rejection remains for Colab private requests without the explicit --colab-private-inputs-v1 option. The new path requires explicit provider=colab, accelerator=cpu, timeout=60 and a complete private manifest. Kaggle input handling and signed completed-target adoption remain distinct. Authorization, account identity, task-owned allocation, fixed-session binding, request/account locks, busy states and unknown-effect retention are preserved. No account rotation, unbound-runtime reuse or grant reinterpretation is added.

Both base.plan and the actually selected adoption.plan receive the new option. Fields remain absent for ordinary legacy intents. A null private_inputs field may appear in adapter responses, and the changed runner naturally has a new hash. Whole-response or request-hash identity across releases is not claimed.

## Local declaration and durable identity

The existing manifest schema hepta-private-input-manifest-v1 retains its exact fields: schema, owning_task, is_private, license_name, total_bytes, files. Each row has name/path/bytes/sha256. New caps are 16 files, 4 MiB per file, 8 MiB total and 128 KiB for the full declaration. Names are unique and flat. Inputs and manifest must be absolute, regular, single-linked, invoking-UID-owned and private. Symlinks, changed stat tuples, duplicate JSON keys, invalid identity or sizes are rejected.

Planning verifies every declared byte before allocation and builds deterministic ZIP_STORED bytes. Original manifest SHA, every file SHA/length, archive SHA/length, helper source hash and the process profile become frozen intent data. No private payload is inserted into code, CLI arguments, logs or the old control-message API.

Normal adapter submit adds --private-input-manifest and --private-input-context, supplied together. The context is a private local JSON metadata file, created by the router, with the full expected contract plus task ID, intent hash and authenticated account hash. Adapter snapshotting rereads the inputs and requires whole-contract equality. The account launcher also requires the normal task-derived hc- provision key; its original journal, account, bound-session and profile checks then still run.

The ledger adds one optional column under a serialized migration. Private contract data participates in the payload hash and idempotency conflict check. The private local archive is create-only. A failed local transaction may leave an unreferenced UUID archive, but cannot execute it, overwrite another archive or authorize a retry. The original submit_attempts<=1 and unresolved-session-busy constraints remain.

## Authenticated transfer and remote validation

After the one durable run claim, a preparation-only official SDK call creates a separate exclusive sibling namespace remote_dir.private-inputs-v1 and an exact job/session/code/intent/account/archive claim. It does not create the old runner's scientific root. The old runner retains its exclusive root claim and duplicate-dispatch no-rerun behavior.

New upload_private_archive is an explicit whole-payload API on the same authenticated Contents client and bound session. It checks the claim, refuses an existing destination, uploads one bounded archive and downloads the complete archive to check length and SHA. Existing write_bytes remains unchanged at 65,536 bytes; private data never travels as chunks through it. Credential selection, fixed endpoint/kernel/session checks and normal authenticated transport remain unchanged.

The application runner is dispatched only after upload readback and cancellation checks. Disconnecting the preparation SDK client never releases or replaces the kernel. Any uncertain stage/upload/disconnect/execute outcome retains the original unresolved job. There is no automatic reupload, unclaim, new-runtime fallback or account switch.

Before Popen, the remote runner checks the full archive identity, exact ZIP namespace, regular unencrypted STORED entries, bounded expansion, original manifest hash, full inventory and every input file. Extraction exclusively creates root/inputs. The application reads this directory through HEPTA_PRIVATE_INPUT_ROOT. After the original child group is confirmed stopped, every input and the directory namespace are rechecked unchanged.

The two reserved artifacts are hepta-input-attestation.json and hepta-process-resources.json. Successful adapter reconciliation checks their exact manifest-bound bytes and semantics before recording success. Router final collection independently checks them against the frozen intent/job/session/code and records their hashes. Failed or unknown prefixes retain missing evidence as missing.

These checks are not an immutable mount or a sandbox against malicious same-UID/root code. Authenticated private transport does not claim secrecy from the cloud provider or network isolation of arbitrary submitted code. The carrier neither makes a public dataset nor writes private payloads to a public release or log.

## Resource contract and numerical limits

The new closed profile private-cpu-process-60-v1 applies to the scientific child: CPU soft/hard 45/46 seconds, AS at most 1 GiB, per-file FSIZE at most 4 MiB, NOFILE at most 64, CORE zero, affinity to one allowed CPU, nice at least 15. Stricter inherited limits remain. The trusted child prelude sets and saves actual limits, Python identity, PID and fixed job/code identity before running application source. Setting a required limit unsuccessfully prevents source execution.

The existing remote parent polls a 60-second child wall budget after Popen and retains its process-group TERM/KILL/stop-observation logic. Poll latency, up to six seconds of stop handling and later hashing/publication are outside an exact whole-task 60-second guarantee. Private preparation and transport are separate control phases. The normal router's adapter wait for this new profile is 480 seconds; the legacy timeout+120 path is unchanged. Contents keeps its original 10/30-second connect/read settings and bounded response size. An expired local wait is uncertainty, not proof that cloud execution stopped.

No cgroup, aggregate 1 GiB memory bound, hard CPU quota, process-count sandbox, aggregate disk quota or parent/kernel resource limit is claimed. AS/CPU limits do not combine all descendants into one budget. Authenticated kernel, adapter, upload buffers, hashing and extraction are outside the child's AS/CPU limits. The 1 GiB AS ceiling may prevent Torch import; feasibility remains unknown.

Actual cloud Python/Torch/CPU/BLAS/FP32 behavior is a separate observation. The frozen eight-root desktop diagnostic retains its own source/input/profile. This package does not convert its original cgroup requirement into a cloud-compatible claim. A future cloud diagnostic needs an explicit new numerical/resource profile and source identity reviewed separately.

## Release closure and review scope

The proposed router release is v14-colab-private-inputs-process-v1; its fixed bootstrap includes the exact new helper in the required manifest. New Colab job release private-inputs-process-v1 has its own runner hash. The management control closure retains its existing management, authentication and retirement sources while updating shared dependencies. The dispatcher only adds the two once-only submit options. resource_profiles.py remains byte-identical.

release-map.proposed.json preserves every historical job release and original runner mapping. New control and base-job binding hashes use the original identity format. INSTALL_COPY_PLAN.json lists 49 concrete target files and original fixed sources for unchanged files. It is data, not an installer; unchanged referenced source files were not all newly read in this preparation and must be hash-checked at installation.

No proposed launcher, release map or source is installed. Current entries, historical directories, account configuration, credentials and refs remain untouched. Before eventual deployment, ROOT must compare entrypoint/config preimages and stage the complete new private release; this is the existing immutable-release/ownership contract, not a new user-authorization obstacle.

Static verification covers reversible text changes, preserved protection blocks, identities, caps and the request-to-receipt call chain. No AST/compiler/functional SDK execution was used. A future separately authorized normal-interface validation is still required; this prepared package does not assert allocation, upload, source execution or science success.
