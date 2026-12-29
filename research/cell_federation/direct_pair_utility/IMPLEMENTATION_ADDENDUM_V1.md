# Direct-paired implementation addendum V1

This is an additive clarification to CONTRACT_PROPOSAL_V1.md (SHA-256 263dafe6d4b49efd5d3969f8aee481fc4bcb4a75d9702bc4115c378767e2a0dd). The original proposal remains unchanged. These rules resolve the two root-review issues before implementation: measurement cutoff and cross-mode identity ownership.

## 1. A measurement cannot include its own unfinished postlude

The first profile freezes an explicit measurement cutoff: both actual arm jobs have ended with retained process receipts, and the original independent Observer response has been received in full. Costs supplied to the existing marginal paired statistic are only the predeclared, actually completed per-arm measurement scopes before that cutoff.

The record separates three categories:

1. **Measured before cutoff:** actual model/input loading and each arm's declared owned execution interval, plus any separately metered required resource axes. The exact interval endpoints and the collector's scope are retained. Shared Observer cost is separately measured and retained; it is not silently divided among arms/tasks.
2. **Postlude after cutoff:** response persistence, direct verification/comparison, prefix seal/finish, final source/trust/current-owner reads, and receipt publication. These durations are measured as they actually occur and recorded in a separate immutable postlude record. They are never substituted into an already sealed statistical input or treated as zero. The cost of writing the last postlude record itself remains explicitly outside that record's measurement scope unless an independent enclosing collector later measures it.
3. **Other lifecycle costs:** candidate training/editing, earlier ingestion, long-term storage, remote/API/GPU/network expenses and common infrastructure. Preserve real receipts where available; otherwise Unknown/Partial. There is no assumed amortization.

Consequently, measured_scope_complete can describe only the named before-cutoff scope. end_to_end_cost_complete, full_lifecycle_net_utility_established and production_reward_authorized remain false in this first implementation. No emitted field will call the marginal statistic a full-cost net-profit result.

No guessed conservative bound is enabled initially. Adding one later requires a frozen justified bound and a separately checked charging contract; observing a favorable result is not a reason to select a bound. A time limit is not automatically a CPU/GPU/remote-price upper bound.

If the declared before-cutoff required scope itself is incomplete, no PairedUnit is emitted. If it is complete, the result can be a **scoped marginal diagnostic**, while the explicitly nonzero/unknown postlude and lifecycle costs remain separate. An eventual useful-work/reward gate must consume complete accounting and cannot treat this diagnostic as sufficient.

This avoids an infinite self-accounting loop: a receipt cannot truthfully assert the measured cost of operations that have not yet completed in order to create that receipt.

## 2. One existing prefix file, an explicit empty-namespace transfer

Merely referencing the same RiskLedger does not provide common source/call/outcome/cost deduplication. The successor will not create a second arbitrary prefix database and describe it as the same global namespace.

The first implementation supports **only an in-place transfer of a genuine empty V1 PrefixLedger**:

- The caller supplies the exact original PrefixLedger object/path and actual RiskLedger object, with all original source/profile pins verified.
- The original prefix schema, owner payload and state are validated by the original implementation.
- All four original namespace tables must represent zero trials, zero attempts and zero source claims; no hidden/orphan rows are allowed. The observed actual risk ledger must have no allocations at transfer admission.
- Under BEGIN IMMEDIATE on that same prefix database, revalidate the original exact schema/state and atomically install the successor owner/version/schema.
- Retain the original owner payload and explicit transfer identity in the same database. There is no successful path that copies claims to a second database or deletes original evidence.
- After transfer, every successor trial, attempt, call, task/source alias, outcome and cost-source token is unique in this same authoritative namespace, including failed/stopped states.
- A nonempty V1 database is refused. No automatic fresh database, reset, renaming, truncation or partial history import follows. Nonempty migration and recovery of complete historical cost provenance remain a separate, explicitly unimplemented task.

The actual V1 code in evaluator_prefix.py::_state queries every non-SQLite schema object and requires exact equality with its fixed _SCHEMA before reading/accepting state. A committed successor schema therefore makes an old V1 owner reject its next transaction, including an already opened Python object. The implementation and finite control must exercise that actual old entry point.

### 2.1 Race ordering

An old V1 writer already holding BEGIN IMMEDIATE commits before transfer can obtain the lock. Transfer then observes its nonempty history and refuses. If transfer commits first, the old writer's next _state observes the successor schema and refuses. The new owner never assumes that closing one Python object has stopped other processes.

A RiskLedger reservation racing the transfer is a risk reservation, not an execution permit. Risk and prefix databases do not form one atomic transaction. The before-transfer empty-risk check is an observed admission condition, not a claim that no later reservation can be appended. Source execution can happen only after a successor registration/claim in the transferred prefix file; an old V1 registration cannot pass its schema check after transfer. A racing reservation that does not register remains reserved without provider work.

This provides an exclusive mode switch for the one authorized local prefix database. It does not prevent an administrator from creating an unrelated second database or restoring both authorities from an old backup. Host configuration must authorize the exact RiskLedger/prefix path+identity pair and retention anchors. Cross-database, cross-host and rollback-resistant global consensus are not claimed.

### 2.2 Two-database crash cases

- Risk reservation commits, prefix registration does not: allocation remains spent/reserved. Recovery can register that same frozen trial against the same committed allocation; it cannot allocate fresh alpha for a retry.
- Risk commit status uncertain: stop before prefix execution admission; query the original RiskLedger. No inferred successful reservation.
- Prefix registration/Prepare commits, ClaimExecution has not committed: no provider work occurred through this entry point. The exact same prepared attempt may obtain its first claim when the actual authoritative state proves it is still unclaimed.
- ClaimExecution commits or has an uncertain acknowledgement: no fresh invocation on recovery. Existing/Pending is returned until the original is recoverable.
- Original response/finish persistence is uncertain: retain the same claim and original bytes where present; never replace it with a new execution.
- New/empty replacement prefix with an already allocated RiskLedger: transfer admission rejects. Replacing/restoring both files is outside the assumed non-rollback owner contract and is not hidden behind a success flag.

The public entry point should be execute_once(..., trusted_provider), which performs the fresh transition and provider invocation internally. It should not export a reusable FreshPermit as a public JSON permission. Exact repeated calls only read the original. Trusted-host callback behavior remains an assumption; arbitrary external side effects do not become exactly-once.

## 3. Concrete current-source API found in the repository

The immutable f452403f2d9df70990d6709ce1ca08dfaab90eee source has:

- codex-rs/hepta-memory/src/shared_experience.rs::CognitiveStore::read_shared_experience;
- CognitiveStore::revalidate_shared_experience;
- SharedExperiencePurposeV1::Replay;
- opaque owner-produced SharedExperienceUseV1;
- authenticated FederationConsumerAccess.

read_shared_experience checks the actual policy head, exact consumer/workspace, Replay parameter_scope/artifact_consumer, expiry, actual latest verified Memory revision/content and lifecycle in a store transaction. revalidate_shared_experience rereads through that owner and requires equality with the original receipt. revalidate_time_window alone checks elapsed validity and does not discover revocation.

The direct host must retain the actual owner-produced receipt and invoke the actual owner at each relevant source use boundary and before current readback. This is a concrete in-process source API, not a general untrusted JSON authorization reader. It does not enroll a remote peer or authorize a model update, and it is not a lease across asynchronous work.

For the first host binding, source revalidation is mandatory before arm input attachment and before final current publication. A revoke after an earlier read can invalidate a later use; it cannot retroactively erase already observed output. Multi-source observations collected in separate transactions must not be described as one atomic global authorization snapshot. The readback states which owner/resource was checked and when.

The existing AgentdEvaluationSessionV1 uses already ActivatedLearningTrustV1 supplied by the host, not a signer list from request JSON. The new verifier must preserve that distinction. Existing trust activation/verification APIs are consumed unchanged; no cryptographic implementation or root ceremony is modified.

The source owner and trust owner are distinct capabilities. A source Memory read is not Observer independence, a signed Observer response is not source permission, and a lifecycle Completed state is not task success.

## 4. Initial concrete task/rubric profile

The finite local implementation begins with bounded resettable task inputs and independently retained expected output or an independent deterministic acceptance verdict. The executor receives the task input and artifact only; expected-output material is held by the Observer, not appended to the candidate's input.

The initial score is binary observed acceptance in [0,1], with exact integer counts/fractions for aggregation. No floating estimate is rounded into a claimed exact propensity or alpha. Runtime/source/profile bytes and the actual acceptance implementation are pinned.

A known physical failure is scored under the explicitly frozen task-by-deadline rule only when the independent Observer actually confirms the corresponding observation. Missing/indeterminate completion or absent Observer remains nonnumeric. The local fixture's task oracle and identities are test-domain evidence, not a claim of a deployed independent real-user assessor.

## 5. Additional implementation/control obligations

The proposed finite roster remains bounded, but its freeze must explicitly include:

- same-file empty V1 transfer;
- a nonempty V1 refusal with no alternative database created;
- an already opened actual V1 owner refusing writes after successor transfer;
- real old-writer/transfer contention with all committed outcomes retained;
- same namespace duplicate source/call/cost refusal in terminal as well as active states;
- RiskLedger-only orphan reservation recovery without a second provider invocation;
- measurable postlude retention and all end-to-end/lifecycle/reward flags false.

These may be named subcases within D08–D12 rather than an unreported extra campaign. The final source freeze must state the exact number of test functions, parametrized subcases and child processes. No control is being executed by this addendum.

## 6. Scope of the clarification

The original proposal, controls and historical evidence are unchanged. This addendum narrows the first implementation: no nonempty migration, no second result owner, no hypothetical cost closure, no generic JSON current-authority loader. Source implementation may proceed reversibly; execution still follows complete source/fixture/command freeze and independent review.
