# Opt-in Agentd parameter-generator native gate

This slice adds a fixed private numerical consumer to the existing
Parameter proposal branch. It is a numerical agreement gate; the production Rust generator remains authoritative. It does not install a live profile producer, sign a
Generator/Observer/Evaluator attestation, create an owner receipt, or apply model
parameters. The default bootstrap and channel still carry `None`.

## Admission and execution boundary

`prepare_native_generator_v1` first calls the production V3 verifier, resolves
the current ArtifactRegistry, DurableLedger and dynamic owner evidence through
`resolve_agentd_plasticity_admission_v1`, compares the entire resolved admission,
and verifies the existing Generator, admission Observer and coverage Observer
signatures and role separation. Its binding commits to the complete existing
admission payload: objective, artifact and registry/qualification heads, owner
set, coverage, window, generations, dataset, rule, modulator/broadcast,
eligibility and generator digests.

The plan uses the same production validation and checked Q32 arithmetic. It
orders scales and signals, includes zero deltas and calls associated with
trust-rejected scales, and bounds total calls. Empty signal/scale cases remain
validated Rust dispositions and create no fictitious lease.

Only deployment composition can install `PrivateNativeGeneratorV1`. Its admin
configuration pins the interpreter, the exact private consumer source, operator
configuration, Q32 image, ABI and private spool. The consumer's existing exact
configuration binds installation inventory, slot, generation and retained build.
Requests carry decimal i64 arguments and a profile binding; there is no executable
path or arbitrary execution callback in the proposal input.

The deployment administrator must keep the pinned interpreter/script/configuration
paths immutable while this gate runs. This version checks bytes and then launches
the admitted paths; it does not claim descriptor-based execution against a
concurrent same-UID replacement of deployment files.

After a verified native observation, Agentd checks cancellation, response
liveness and admission readiness, reads the host clock again, then calls the
original `propose_agentd_plasticity_v1`. That original path re-resolves owner and
frontier evidence and retains the complete Rust generated-set/coverage checks,
Generator/Observer/independent Evaluator requirements and anchored proposal WAL.
Native agreement alone grants no proposal, selection, adoption or model-write
authority.

## Persistence and cancellation

A private host-enrolled file holds one fixed-size, checksummed pending fence.
Intent is synced before process launch. Bad, partial or pending cold records
reject reopening. A complete operation is accepted only after exact ordered
arguments/values and matching generation/artifact/ABI/lease release are checked;
the result and terminal record are synced before the fence becomes ready.

The fixed process and fence are owned inside a blocking task. Dropping its async
waiter cannot fabricate a completion or launch a replacement. An uncertain
spawn, worker result, timeout, I/O failure, malformed response or mismatch keeps
the fence unresolved. There is deliberately no reset, force-release or automatic
retry API. A deployment must reopen the same enrolled fence; replacing that
file to bypass an unresolved operation is outside the contract.

Confirmed historical observations may be re-read and compared without another
consumer process. This is historical numerical evidence, not confirmation of a
new invocation or the current service generation. Current proposal owners and
evidence are still checked before and after the gate.

The watchdog observes the direct consumer process. An unknown native descendant
is not claimed terminated merely because that direct process was killed. The
pending fence and consumer journal remain for explicit reconciliation.
An error from process observation, output metadata, kill or wait can also leave
the direct child alive: `Child` destruction is not a termination acknowledgement.
Such an error remains unresolved and is not automatically retried. This version
does not claim a process-lifetime bound on those abnormal I/O paths.

## Clock and cost scope

Opt-in evidence uses an administrator-selected Unix seconds or Unix milliseconds
domain from the actual host clock. Caller-supplied historical `now` is not used
for opt-in preflight or final proposal admission. Owners must enroll in that
same clock domain; unsupported logical-clock deployments remain unavailable.

`maximum_wall` covers queueing/configuration checks through observed consumer
process exit and its pre-validation check. It is not a hard end-to-end limit on
all filesystem operations or final journal writes. The consumer separately
checks its configured interval through confirmed lease release. A stalled I/O
operation is not converted into successful bounded execution.

The production process receipt records elapsed wall time and explicitly marks
child CPU unavailable. Qualification drivers separately record build/test wall
time, waited-child user/system CPU, retries, known observations and rejected
post-release attempts. These are engineering measurements, not a complete
training-cost objective, throughput result, capability experiment or RSI claim.

## Actual recorded outcome

The actual final `just test -p codex-hepta-agentd --lib --test-threads 2 --retries 0`
run passed **279 of 279** ordinary library tests. The separate explicitly selected
ignored service test passed **1 of 1**. It executed the real Rust transport against
the fixed private consumer and observed **4 new native calls**, followed by **4
historical observations** without a second consumer process. One subsequent
invocation using the released lease was rejected. Historical observations and the
rejected request are not counted as native calls.

The exact request was absent from the service journal before execution and had
one `complete` operation afterwards. The qualifier reports no unknown invocation.
The terminal job `ai395:1a2b729ad78-d253-3d196` exited 0, without automatic retry,
timeout or truncated output. See [BUILD_RESULT.json](reports/BUILD_RESULT.json),
[TESTS.xml](reports/TESTS.xml), [SERVICE_RESULT.json](reports/SERVICE_RESULT.json),
[SERVICE_JUNIT.xml](reports/SERVICE_JUNIT.xml) and the
[terminal receipt](transport_receipts/build-v4-terminal.json).

The owner tests use actual temporary store implementations and test signing keys
through the existing production resolver/verifier. They reject a changed
Generator signature, changed frontier, withdrawn/missing owner and expired
evidence before constructing a plan. They do not enroll production authorities
or invoke HIA. The service test has a numerical test profile without production
owner admission, signatures or adoption authority. These are separate test layers;
they do not establish a deployed live owner-to-adoption chain.

### Source and executable identity

| Identity | Value |
| --- | --- |
| Actual checkout before the ten-file patch | `42a5717d4c79f04160998724c8efb3b3eb366475` |
| Rust | `1.96.0` |
| Actual test ELF SHA256 | `8a42bd3aa45298a55b82ac7a7559a926429203537e09bc636cb3ce3974ecc136` |
| Actual test ELF bytes | `978032592` |
| HIA image SHA256 | `89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099` |
| Private consumer SHA256 | `0d482f405465bc42b7091f5b0f3b7ece8819dd43d86c3ddc4518162817d8c10b` |
| Operator configuration SHA256 | `98cb9e59bddb335b375b5ee22d5ecb8a12ad8e617f142835fd78cb9a051cc351` |
| Frozen service protocol SHA256 | `22bebb24983ceaa018eb7934c5bb0084d653f08981a185acb192eafee7a9d974` |
| Complete raw archive SHA256 | `aa1ed21187484a3e4b8ef49bfd237c5de2f0924dfc31ddf9d1ac6bcf8b94e35b` |

The test itself identified `/proc/self/exe`; the driver independently hashed the
same file during qualification. The approximately 978 MB debug ELF was not
embedded in Git or independently retained before the later combined build reused
its Cargo cache path. The original execution/hash receipts remain. The exact
merged commit subsequently passed 288 default library tests; the later ELF
inventory and failed full-copy attempt are recorded separately in
[combined_fd2ebca/README.md](combined_fd2ebca/README.md). These receipts do not
claim reproducible builds or preservation of missing binary bytes. The final ten
source file hashes equal both the original actual build manifest and the
service report's source pins.

### Preserved failures

| Stage | Actual result | Resolution |
| --- | --- | --- |
| Initial shared checkout | Exit 128, missing historical promisor object | Independent owned checkout; original setup failure retained |
| Build v1 | `just fix` failed before tests because sparse checkout lacked existing `docs/modules/MODULES.json` | Materialized the exact repository input |
| Build v2 | Actual duplicate-file-description negative control failed against the original fence, exit 100 | Independent file-description reopening and lock |
| Build v2 collection | Wrong JUnit path produced `FileNotFoundError` | Recovered original JUnit intact; v2 remains a failed record |
| Build v3 | 278/279 passed; valid decimal-string observation was rejected | Corrected typed JSON comparison |
| Build v4 | Scoped `just fix`, `just fmt`, 279/279 ordinary tests and 1/1 real-service test passed | Final source and complete receipts retained |

The duplicate-description regression preserves a live `File::try_clone` alias;
it is distinct from opening the same path twice. The final implementation opens
`/proc/self/fd/<fd>` to obtain an independent file description, checks
inode/device/owner/link/mode/length, then locks. The actual old-code failure is in
[ALIAS_NEGATIVE_OLD_CODE.xml](reports/ALIAS_NEGATIVE_OLD_CODE.xml).

The later failure followed Clippy's automatic owned-string comparison fix, which
changed JSON string-versus-number semantics. The final code compares
`row["value"].as_str()` with an explicitly created decimal string; the equal JSON
number is also a rejection case. The original failure is in
[BEFORE_TYPED_RESPONSE_FIX.xml](reports/BEFORE_TYPED_RESPONSE_FIX.xml). Unrelated
scoped-formatter changes were restored and recorded; only this slice's ten
source files are delivered.

Independent static review identified the descriptor-alias issue and confirmed
the final storage correction. It also identified the process-lifetime and
concurrent deployment-path limits documented above. That review is separate
from actual compilation, tests and service execution.

### Actual service and measured cost

[QUALIFICATION_PROTOCOL_V1.json](QUALIFICATION_PROTOCOL_V1.json) was frozen before
execution. Its four expected values were `524288`, `524288`, `1048576`, `1048576`.
The recorded lease `lease-931434854a894119b30303c82b4b2fa1` was released, and a single
later request was required to return `E_HIA_LEASE`. The consumer interval through
release was 1,517,420,457 ns; the whole qualifier took 16,252,532,576 ns, including
large test-executable identity checks. Build/test wall time and waited-child CPU
are recorded separately. These are bounded engineering observations, not
throughput, training-cost, capability or RSI measurements.

Remaining production work includes the live parameter-profile/credit producer,
actual enrolled Generator/Observer sources, independent evaluation, and owner
continuity through selection/adoption. This slice preserves those requirements;
its research profile cannot supply them. The default backend remains disabled.

## Review stages

The complete patch exceeds one small review slice. The dependency order is:

1. Existing-source preflight, exact ordered arithmetic plan and the owner tests.
2. Private filesystem/fence admission, including duplicate-descriptor and cold
   pending failure cases.
3. Fixed process/observation transport and actual private-service qualification.
4. The small optional Parameter-branch wiring and public deployment exports.

The existing Agentd Bazel macro and explicit qualification targets include `src/**/*.rs`; the new modules add no compile-time external-file reads. No Bazel execution is claimed here.

The production files are kept private and separated by responsibility. A
reviewer should assess these stages independently even when integration occurs
as one dependency-complete source tree. This patch does not change Cargo/Bazel
dependencies, the default backend, topology proposal behavior or existing HIA
source/ABI.

## Integration and archive verification

The three existing changed blobs were independently checked unchanged at parent
`33e40c648ea22e90d584d0bf8e2a415c976d2c2d`. [BASE_FILE_PINS.json](BASE_FILE_PINS.json)
records these merge preconditions; an integrator must check a newer parent.
Seven new source file names belong exclusively to this slice.
[NATIVE_GENERATOR_GATE.patch](NATIVE_GENERATOR_GATE.patch) is the complete diff;
[FINAL_SOURCE_MANIFEST.json](FINAL_SOURCE_MANIFEST.json) and
[SOURCE_TREE_ENTRIES.json](SOURCE_TREE_ENTRIES.json) identify the final source
bytes and immutable Git blobs. Review stages above are not a claim that each
subset compiles alone.

`EVIDENCE_ARCHIVE_V1.tar.gz` contains 95 ordinary files including its manifest.
The manifest hashes the other 94 files: all failures, old source snapshots,
actual build/qualification drivers, frozen protocol, journal and service spool.
`verify_package.py` checks archive and recorded-result consistency without running
Rust or calling a service. With `--repository`, it also checks the ten installed
source files against the actual build pins:

```sh
python3 tools/cells/agentd_native_generator_20261227/verify_package.py --repository .
```

Original remote evidence remains at
`ai395:/home/qq/hepta-native-generator-3aaa-20261227/`. Retrying this same frozen
service request violates the freshness protocol. A future qualification requires
its own independently frozen request and empty enrolled journal namespace;
unresolved operations require reconciliation rather than replacement keys.
