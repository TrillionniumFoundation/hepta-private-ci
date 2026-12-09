# Selected CellReadout artifacts at the existing authorized worker

The existing reconstruction worker could execute exact canonical model bytes
under the original FinalUse owner, but it did not connect that numerical path
to the artifact owner's current registry, independent selection or dataset
withdrawals. In particular, installing a withdrawal frontier does **not** change
the compatibility registry's CURRENT receipt. Checking only that receipt would
leave a withdrawn model usable.

This draft adds a typed selected-artifact reader and a private check immediately
before the original model invocation. It is stacked on #8220, exact head
`c54a7787103a01af897c686005d5b313951b710d`. It does not modify that upstream ref.

## Existing owners, connected explicitly

`cell_reconstruction_artifact_manifest_v1` interprets the original canonical
`CellReadoutArtifactV1` bytes as the existing diagonal reconstruction objective:
`drive = x`, `prediction = round(diag(w) x)` in Q24, with ties away from zero.
The V2 declaration binds the exact payload, generation, feature schema,
complete Cell definition, reconstruction manifest, normalizer and runtime/device
identity. Its new registration descriptor has a separate domain; it is not
passed off as an inference receipt's runtime tuple.

A genesis payload does not establish data independence. The host explicitly
declares provenance mode and outside datasets. Known datasets from the payload
and all declared ancestors are added and cannot be removed by a child profile.
A derived model must identify one exact original parent and supply the bounded,
connected, strictly descending generation closure. Every declaration's full V2
manifest digest is pinned in the real registry projection's `support_digest`.

This verifies the **complete registered and signed V2 declaration closure**.
It does not reload every ancestor's canonical payload, replay training, or turn
signatures into evidence that the declared training/data history is true.

`RegisteredCellReconstructionWorkerV1::load_selected` uses the original
`LearningArtifactOwnerService`, independent selector and `load_selected_candidate`.
The selected bytes are decoded and the typed declaration is rederived inside a
read-only `with_current` closure. The caller cannot provide a second arbitrary
set of model bytes alongside a current record. The private numerical worker is
constructed from those same selected bytes.

Every authorized execution then follows three checks:

1. Before claiming FinalUse, recheck actual owner trust, CURRENT, independent
   selection, each registered declaration and its actual withdrawal eligibility.
2. Inside C1's private invocation, after the original FinalUse fence and durable
   dispatch intent, repeat those checks immediately before `model.execute`.
3. After the original terminal acknowledgement, repeat currentness checks before
   returning the result as currently usable. A late refusal carries the actual
   historical execution and closes the reader; it never rolls back the ACK.

The inner check reads the actual clock. Artifact and selector windows use whole
Unix seconds; FinalUse and plan deadlines retain milliseconds. No caller time
is reused across a claim or persistence wait. Tests cross to `expires_at + 1`
seconds, respecting the original inclusive-second artifact rule.

`with_current` is never used as permission to perform external effects. The
FinalUse fence does not become a distributed lock on the artifact registry.
A shared owner borrow excludes mutation through that same Rust instance;
cross-process frontier delivery remains the existing host owner's duty.
Every check/worker failure closes this reader and requires explicit reloading.
Changing selector trust also requires reloading.

The original public C1 byte-loader API remains compatible. This new wrapper is
an additional production library caller; it is not installed as an ordinary
Agentd default. No registry, signer, receipt issuer, raw checkpoint writer,
Neuron Ready token or adoption authority is introduced. All outputs remain
`DENY_ALL`.

## Actual native validation

The real worker-host crate compiled on the existing HeptaRuntime Rog Linux CPU
host, with Rust/Cargo 1.96.0 and nextest 0.9.152. One successful frozen selection
ran **12/12 tests: 6 new and 6 affected C1 tests; 133 tests filtered; zero retries**.

```text
just test -p codex-hepta-infer-worker-host --lib -E 'test(neuron_microbatch::readout)' --test-threads 2 --success-output immediate --retries 0
```

| New check | Actual result |
|---|---|
| Publish, independently select, load, execute, then reopen durable owner/model/worker files | Warm and cold fresh-plan computations agree; original-plan replay invokes no model |
| Real owner signs and selector selects an incorrect typed objective/schema/normalizer/definition/dataset declaration; missing ancestor closure | Typed loader refuses before numerical invocation |
| Direct or inherited dataset withdrawal, while CURRENT receipt and witness remain identical | Both refuse; reader closes; no model call or worker intent |
| Incorrect selection signature binding or real-time selector expiry | Refuses before model invocation |
| Original FinalUse claim deliberately waits past artifact expiry | Actual clock advances from expiry 1796768411 to 1796768412; model calls remain zero; durable intent sequence 1 remains |
| Observer finish waits past artifact expiry after actual arithmetic | Late refusal preserves the real result and terminal metric sequence 2; reader stays closed |

Cold reopening is new file-backed instances in the **same test OS process**.
There are three new small diagonal readouts, plus four in the original C1 impact
selection: seven total. The source call graph, actual returned values, observer
counters and assertions support this count; it is not an independent hardware
invocation meter. There are zero encoder forwards, zero fit steps and zero new
independent scientific task samples.

The numerical kernel, generic artifact owner, signature verifier/claim store,
revocation fence, CURRENT reading and WAL fsync/reopening are real. Writer,
selector and FinalUse signing keys, declared lineage, calibration and host
resource/runtime observations are explicit mechanism fixtures. They establish
neither deployed authorization nor task accuracy.

## Tooling, identity and retained failures

The first test command failed before compilation because it redundantly supplied
`--no-fail-fast`, which the original `scripts/run-nextest.py` already adds.
PLAN v1 and its exit-2 log are retained. PLAN v2 removes only that argument;
the Rust/Cargo inputs and the 12-test/seven-readout budget did not change.
A local request-persistence attempt also exceeded the shell argument limit
before any remote dispatch; it is preserved separately.

The exact post-test sources went through the original repository tools:

```text
just fix -p codex-hepta-infer-worker-host --allow-no-vcs
just fmt --base c391735d6757806b0607a98c9a57e40b1cbc61f0
just fmt --base c391735d6757806b0607a98c9a57e40b1cbc61f0 --check
```

The initial plain `just fix` rejected this isolated partial Git scope fixture
with its VCS guard; it changed no source. The succeeding call uses Cargo's
formal `--allow-no-vcs` option on the independently archived owned snapshot.
Clippy made no source edits. Rustfmt changed five files mechanically, including
wrapping, import splitting/order and trailing punctuation; the complete diff is
retained. No behavior tests were rerun after fix/format. A scan of the 11,913
original input files found no modifications outside the ten-file change scope.
The local Git fixture is only a formatting/diff aid, **not** the real upstream
Git tree. Publication ancestry uses the actual C1 commit above.

The test ELF was newly compiled from the recorded C2 source directory, then
identified through nextest's binary listing and copied outside the shared cache
before that cache was released. SHA256:
`75790e8bbfee1910780fdd6c721380d32a446ab141355fa15b1d882204170566`.
Its dependency file uses relative paths; those resolve against the recorded
command working directory. The original false absolute-path substring field is
retained, not relabeled as `compiler-artifact fresh=false`. The actual JUnit
report was subsequently located at this source tree's `codex-rs/target/nextest`
path; the original first lookup at the shared target path is also preserved.

Adding the explicit learning-artifacts path dependency required the original
`just bazel-lock-update`. The repository-pinned Bazel 9.0.0 binary was downloaded
from its official release and checked against the official SHA256. The command
exited zero; MODULE.bazel.lock was byte-for-byte unchanged. Cargo.lock adds only
the direct edge to the already present workspace package, with no version drift.

Selected measured costs are separate scopes on a shared host, not benchmarks:

| Command/preparation | Wall seconds |
|---|---:|
| Official Bazel executable preparation | 429.013 |
| Original Bazel lock update | 31.882 |
| Rejected first test invocation | 0.155 |
| Successful just test, including compilation and nextest | 49.667 |
| Build-only metadata / binary identity listing | 0.124 / 1.570 |
| Rejected first just fix / successful just fix | 20.117 / 15.019 |
| just fmt / fmt check | 0.378 / 0.093 |

Compilation 24.76 s and nextest 24.585 s are nested inside the 49.667 s command;
do not add them again. Bazel preparation overlapped the native work, so summing
the table is not elapsed task time. None of this is training time.

## Evidence and remaining assembly

`SOURCE_MANIFEST.json` pins final and as-tested sources, upstream preimages and
both lock identities. `VALIDATION.json` contains the exact cases, original
commands, environment incidents, costs, JUnit and binary facts.
`ORIGINALS_MANIFEST.json` pins every member of `native-evidence.tar.xz`, including
complete original failures/successes, executed orchestration, frozen plans,
source snapshots, actual logs/JUnit and mechanical formatting diffs. Inspect
and hash-check regular archive members before extraction; scripts are evidence,
not instructions to rerun remote work.

The lossless archive intentionally exceeds the original 512,000-byte blob
limit. Its exact path is registered under the existing intentional-evidence
policy. The original checker only matches paths; archive SHA verification is a
separate manifest check. The checker and threshold are unchanged.

The domain remains one diagonal reconstruction head, width **5..64**. It does
not truncate the 1024D GoalError observation or treat a reconstruction residual
as prediction accuracy, OOD confidence, utility or independent verification.
Real model enrollment/calibration, independently deployed FinalUse issuer,
measured host observations, inference-control registration and ordinary daemon
composition are separate assembly work. No RSI efficacy is claimed.

Review commits separate the under-500-line production change, real-owner
fixtures, behavior regressions and qualification evidence. Those are review
units; only the combined as-tested source received this gate.
