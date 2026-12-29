# Plasticity runtime admission candidate (222d)

This is an independent source candidate on the exact 3bb prepared tree over base commit 9f1ae4287ce04762858634d5551618aa94c6cfb4. It does not contain or replace provider-budget-v4/v5.

## Files to review

- `plasticity-runtime-admission-from-3bb.patch`: four-file source patch, +209/-11.
- `source/codex-rs/hepta-agentd/src/`: the exact candidate files.
- `baseline/`: exact original selected files and repository AGENTS.
- `research/AUDIT.md`: complete Chinese source audit, concrete call graph, remaining seams and scope.
- `validation/INPUT_IDENTITY.json`: prepared baseline identity and original dirty status.
- `validation/PLAN.json`: pre-edit scope and verification plan.
- `validation/SOURCE_IDENTITY.json`: exact source and patch SHA256/Git blob identities.
- `validation/STATIC_CHECK.json`: actual static commands, exits, source comparison and baseline preservation.
- `validation/ROOT_SOURCE_REVIEW.json`: root's independent static review message and limits.

## Change

The production method `AgentdState::plasticity_admission_ready` uses the existing complete runtime predicate `automation_admission_ready`, including critical stores, revocation, required ports, global admission and fleet/lifecycle fences. The latter method does not require an automation store.

The existing positive lifetime fixture now opens the real durable CognitiveStore and runs the normal prerequisite/AppServer readiness sequence before using either proposal owner. The original signed payloads and no-update/restart assertions remain unchanged.

The new regression fault-injects only one false field at a time into the actual private runtime state after real fixture startup. It sends both proposal kinds through AgentdState, the named producer, its bounded channel and the real long-lived owner. Rejection must be `Unavailable` and all five ledger/proposal/anchor files must remain byte-identical after each request and shutdown. The test guard cancels/aborts on panic and bounds asynchronous response/join waits.

This is one complete readiness check after dequeue. It does not make the whole proposal transaction atomic with concurrent revocation or admission closure, and does not claim cancellation of an already admitted synchronous commit.

This is an owner readiness repair, not an ordinary learning trigger, quality result, adopted model or cold-next-use result. The existing test credentials/data remain explicitly synthetic qualification fixtures. No production provider, outcome, score or receipt was added.

## Verification status

Static identity and applicability only: baseline `git apply --check --whitespace=error-all`, isolated apply plus byte-for-byte source comparison, reverse applicability, and unchanged baseline input/status all passed. No Rust compiler, tests, formatter, Clippy, mutation or scientific execution ran.

Root independently read the full 11,239-byte patch and relevant state refresh/readiness, dequeue and cold-restart paths. Root reported no blocking source finding in this scope; this is not a Rust result.

The audit stage was explicitly restricted to local source with no Rust tools. Repository AGENTS normally requires `just fmt`, scoped `just test` and applicable lint gates; these remain pending for the standard gate owner. Source review and diff checks are not substituted for those receipts.

At minimum the standard gate must actually run:

```text
plasticity_runtime::lifetime_tests::agentd_lifetime_owner_submits_restarts_and_reconciles_idempotently
plasticity_runtime::lifetime_tests::admission_tests::plasticity_owner_rejects_each_closed_prerequisite_without_durable_writes
```

These names identify required future regression executions. They are not pass records.

## Applying and reproducing static checks

Use a separate checkout of the exact baseline and prepare the exact 3bb candidate first. Verify the file SHA256 values from INPUT_IDENTITY.json before applying. From that checkout:

```bash
git apply --check --whitespace=error-all /ABSOLUTE/PATH/plasticity-runtime-admission-from-3bb.patch
git apply --whitespace=error-all /ABSOLUTE/PATH/plasticity-runtime-admission-from-3bb.patch
git apply --check --reverse --whitespace=error-all /ABSOLUTE/PATH/plasticity-runtime-admission-from-3bb.patch
```

Compare the resulting four source files with SOURCE_IDENTITY.json. Preserve the prepared read-only audit input. If combining with v4/v5 or other candidates, freeze the combined source and rerun the relevant standard gate against that exact subject; this patch has not been tested on that union.

The candidate does not change clock units or public signatures. Caller-supplied plasticity `now` crossing queue waits remains an explicit contract question in the audit, not a silently “fixed” seconds/milliseconds assumption.

