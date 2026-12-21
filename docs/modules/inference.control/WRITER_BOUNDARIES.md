# Writer admission, response, observation and capacity boundaries

This guide describes the current source interfaces. Exact candidate execution,
selected-host qualification and deployment acceptance require their own receipts.
Canonical module/source registries remain authoritative for ownership.

## Current ownership

The actor-based call chain is NativeControlPort -> NativeJournalWriterHandle ->
one DurableInferenceControl owner. No provider await enters that writer, no
second journal is introduced, and no recovered effect is automatically
dispatched. The existing output-protection and signed-recovery paths remain in
force.

The `hepta-infer-worker` executable requires an explicit
`--profile native-app-server` and uses the Direct compatibility APIs `run` or
`run_intelligence`. It does not
construct a sealed four-authority execution plan or use the journal actor's
queue limits. Its parser rejects the historical `--execution-trust-store`,
`--execution-authority-bundle`, `--output-protector-config` and `--writer-*`
arguments before opening owner state or reading stdin. An old signed invocation
therefore fails; it is not silently interpreted as Direct.

The separate `hepta-infer-authorized-worker` executable is the signed Authorized
CLI entry. It accepts the execution trust store, signed authority bundle,
optional output-protector configuration and writer-limit arguments before
passing the remaining arguments to the shared native-app-server parser. It
verifies the plan after bounded stdin reading, checks the exact request, Agent,
model and worker generation, and uses the journal actor with the Authorized
APIs below. Its errors do not select Direct compatibility. The shared parser's
rejection tests describe the Direct argument boundary; they do not show that
this separate executable rejects its own Authorized options.

Direct still requires the independently configured FinalUse authorizer, fresh
Agentd health and ingress checks, exact context/run binding where applicable,
and a durable dispatch record before the physical turn/start. These controls do
not supply the separate four-authority model/resource/quota/data policy.
Callers requiring that policy use `run_authorized`,
`run_authorized_with_output_protector` or `run_intelligence_authorized` with a
verified plan and the serialized `NativeControlPort`. That route retains fresh
plan checks, owner/cancellation correlation, protected-output expiry and signed
recovery. Direct and Authorized are explicit APIs; an authorization error does
not select the compatibility route. Neither interface description is a
selected-host or provider execution receipt.

## Admission and response are different outcomes

`Overloaded` and `Closed` from admission mean the command was not delivered to
the actor. Neither proves anything about an earlier attempt with the same ID.
After successful admission, `AcceptedDeadlineExceeded` means only the caller's
response wait expired. `AcceptedReplyLost` means the accepted command's response
channel closed without a usable response. Both leave the durable outcome
unknown to that caller: neither cancels the command nor authorizes an effect
retry, reservation release, or journal deletion.

A dropped waiting future also does not remove an admitted command. The writer
continues applying it and records a lost successful reply if the durable method
succeeds but the reply cannot be delivered. `successful_replies_lost` counts
successful method results, including idempotent successes; it is not a count of
new commits or provider effects. Durable `record`/signed reconciliation remains
the source of truth. Unknown after dispatch retains its slot.

Response and shutdown budgets are configurable independently. Neither is a
filesystem syscall cancellation mechanism. A blocked writer retains its actual
lifecycle lock until it exits. A shutdown timeout never certifies cleanup.

## Two admission quotas, one FIFO ordering

Ordinary commands and completion/lifecycle commands have separate bounded
quotas. Started, cancel, pre-effect stop/abort/rejection, authorized settlement,
and verified recovery/retirement use the completion quota. Both quotas feed one
FIFO, preserving ordering between earlier dispatch, cancellation and terminal
transitions. There is no strict-priority bypass and no unbounded pending sender
list. One additional slot is exclusively reserved for the shutdown barrier.

A full ordinary quota cannot consume completion capacity. A full completion
quota is still an explicit rejection, not guaranteed settlement. Shutdown seals
all handle clones and follows every accepted command, even when both quotas
are full. Operators must size completion capacity for the declared concurrent
lifecycle burst. The reserve is not a claim of bounded filesystem latency.

## Read consistency and metrics

`record` and `metrics` retain serialized owner semantics. `published_metrics`
returns one immutable Arc containing the last explicitly completed metrics
barrier, or None before the first refresh. Reading it does not enqueue a command
or scan the journal. It may be stale: its monotonic age is available through
`age_millis`, and its optional wall-clock publication time is metadata only.
The expiration counts retain the caller time of the explicit metrics barrier.
It cannot be used for admission, current authorization, or deciding to replay.
Only the owner publishes; callers cannot hold a watch-channel borrow across
await or mutate the snapshot.

`published_record(request_id)` provides a separate bounded observation cache for
display and monitoring. The unique writer publishes an immutable Arc only after
a durable record operation succeeds, or after a serialized `record` read. A
missing entry, cache eviction, process restart, or old `age_millis` value means
the caller must use the serialized owner path when current truth is required.
The cache never grants execution, admission, retry, release, reconciliation or
authorization authority. It is not persisted, cannot mutate the journal, and
does not become a second state owner. Its capacity, entry count, publish count
and eviction count are observable; replacement and eviction remain bounded.

Queue observations include separate ordinary/completion enqueue-to-dequeue and
writer-apply windows, active-command age, high-water mark, rejection counts,
and lost successful replies. Each percentile is nearest rank over the most
recent 256 observations of that stage/class. `observed` is the lifetime sample
count; `samples` is the bounded window size. Sorting occurs outside admission.
Writer-apply time includes the whole command and is not falsely labelled fsync,
provider latency, or commit-to-external-publication latency.

## Host selection, not arbitrary capacity inflation

`NativeWriterLimits` configures the actor API. The Authorized worker, recovery
and maintenance CLIs expose the corresponding settings below; the Direct worker
CLI does not:

- `--writer-ordinary-capacity` (default 256) and `--writer-terminal-capacity` (64);
- `--writer-record-observation-capacity` (default 1024);
- `--writer-reply-timeout-ms` and `--writer-shutdown-timeout-ms` (30000 each).

All capacities must be positive; queue total and the observation capacity are
independently bounded at 65536. Deadlines must be positive and at most one hour.
Defaults are engineering choices, not selected host qualification. Changing
them does not change authority or effect budgets.

`scripts/hepta_inference_capacity.py PROFILE.json` evaluates an explicit host
profile with command and distinct-request rates, assumed writer service bound,
ordinary and terminal bursts, record-observation capacity and retention horizon,
queue/reply/shutdown budgets, and maximum utilization. It checks headroom, the
conditional full-FIFO drain budget, and the minimum observation working set
`ceil(peak_distinct_requests_per_second * record_observation_retention_seconds)`.
It never changes runtime settings or sets production qualification. Declared
service, rate, and retention assumptions must separately be tested against real
disk faults, maintenance, scheduling and provider/vault workloads.

## Tests and evidence scope

`control_actor_boundary_tests.rs` drives the actual journal actor, including
accepted timeout followed by commit, lost terminal reply and restart, exact-ID
idempotence/payload drift, full ordinary quota with completion and shutdown,
and immutable observations under a deliberately paused real writer. The pause
is test-only fault injection into that same owner, not another executor. The
record-observation test verifies bounded eviction and confirms that repeated
display reads neither queue commands nor mutate the owner.

`actor_mailbox_boundary_tests.rs` checks quota isolation, FIFO fairness,
concurrent producers and shutdown. Its ignored `mixed_fifo_contention_curve`
reports queue/apply percentiles under a named synthetic service delay. That
curve is not a disk-fault, real-provider or target-host performance receipt.
Vault boundary tests exercise UID, socket/config identity and permissions; they
do not prove an independent encryption service or signed deletion confirmation.

The canonical implementation-map verifier binds current source bytes for both
`inference.control` and `inference.worker`. Scoped verification still checks
global registry ownership; invocation without a module scope retains the full
all-module verification. Maps identify source and test paths. They do not
self-assert execution success.

The additional signed post-effect fixture runs the unchanged production plan
verifier and authorized actor settlement, drops the actual reply receiver,
checks digest-only output protection, and reopens the journal. It does not
simulate a provider call and is not a real-provider acceptance receipt.

The maintained `.github/workflows/hepta-inference-maintenance.yml` entry is
reusable and manually dispatchable. When invoked and selected for native
execution, it runs the complete core/worker-host/types packages, strict
default-feature lints and formatting checks. Pull-request context supplies
source-head and deterministic base-merge lanes; a manual invocation supplies a
source-head lane. Scale measurements remain an explicit manual option.

The current blocking aggregate uses the affected-owner/reverse-consumer planner
in `scripts/hepta_ci_dependencies.py` through four native shards. Neither that
aggregate nor the postmerge aggregate calls the maintenance workflow. Thus the
maintenance file's presence does not establish that its package gate or two
lanes ran. The historical proposal's separate automatic read-only workflow,
generated mini-Cargo project and duplicate CURRENT_STATE_SOURCE projection are
retired in favor of the current CI records, canonical maps and this available
package gate. This preserves their source history without claiming equivalent
automatic fan-out or successful execution.

`real_writer_mixed_query_terminal_contention_curve` adds 128 real-journal
terminal operations per capacity setting under saturated ordinary queries.
It reports actual owner queue/apply windows, including storage work, without
calling those windows isolated fsync or provider latency. It is a runner-local
pilot, not selected-host pressure/failure acceptance. Shutdown uses one shared
deadline across acknowledgement and thread joining; timeout still cannot stop
a blocked filesystem syscall or certify released ownership.

## Time and protected-output boundaries

Signed execution admission and dispatch use the writer's current clock after
dequeue. An earlier successful verification cannot keep an expired capability
alive while it waits in the mailbox. Recovery and retirement separately check
their own issuance/expiry windows at the durable Core mutation boundary. Their
window can be current after the original execution lease has expired.

A terminal observation may still record facts after the dispatch lease expires.
Output payload/reference retention and delivery follow the output authority's
own lifetime. Expired output authority does not justify discarding terminal
facts, releasing an unknown reservation, or returning plaintext. Vault failure
text is not journal content: stable bounded error categories replace free text
that could contain output. The direct legacy Core reconciliation/retirement
entry points enforce the same final-use evidence-window rule.

## Native checkpoint file boundary

Compaction currently accepts native-only journals. A journal containing capture
or turn-material records is rejected before any archive/checkpoint write.
Pending records retain their reserved append headroom. Reopen verifies the
content-addressed history and native record commitments.

Checkpoint and existing archive reads open one descriptor, verify regular-file
type and byte limits, and read at most the limit plus one byte. On Unix they
also use no-follow/nonblocking open, require one link, and reject group/other
permissions. These checks prevent a symlink swap from separating the metadata
check from the actual read and prevent a FIFO open from blocking the owner.
The Core helper does not assert a UID-owner check or a Windows no-follow
guarantee. The host private-document loader has its own platform-specific
ownership/configuration requirements.
