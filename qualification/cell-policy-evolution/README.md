# Evaluated learning-rule policy versions

This research extension adds an explicit policy-version transition to the same
original Python owner used by `cell-joint-adoption`. It changes no original
source file, native owner or production route. The executable fixture changes
one SGD configuration through actual original producers. It does not establish
a novel learning algorithm, algorithmic improvement across tasks, or RSI.

## Why the current population blocks algorithm evolution

At original source `b98332e42a15986c576b7adbdaf6bd53a10c4d65`, `CellSpec` is an
immutable dataclass. A plastic cell pins its `update_rule`, `evaluation_profile`,
objective, trainable scope, observation interval and resource envelope.
`PopulationPolicy.transition` requires the candidate's training-lineage rule
and evaluation profile to equal those pinned values. Its constructor also
refuses a newly supplied plan that differs from the retained plan.

For a fixed plan $P$ with rule identifier $r$, a candidate with rule $r'$ must
satisfy $r'=r$ before adoption. Thus $r'\ne r$ is rejected regardless of measured
quality. Even changing the original semantic producer's learning rate or number
of steps changes its rule digest. Keeping the old digest while changing the
method would misdescribe the lineage; that is not a legitimate evolution path.

The distinction is between parameter adaptation,
$\theta_{t+1}=U_{r_k}(\theta_t,D_t)$, and a separately evaluated change to the
learning rule $r_{k+1}$. The current owner supports the first under a frozen rule.
The extension provides a bounded, explicit authorization boundary for the second.
Providing that boundary does not demonstrate that a better rule has been found.

## Immutable envelope and allowed delta

`PolicyCellOwner` subclasses `JointCellOwner` and uses its original SQLite
connection. Initial installation binds one evaluator identity, qualification
profile and a maximum of 1–16 policy migrations. Reopening cannot replace that
envelope. The only editable `PopulationPlan` fields are `update_rule` identifiers
for one to three already plastic logical cells.

The existing objective, evaluation profile, family, kernel, trainable mask,
logical identities, seven responsibilities, plasticity cap, minimum observation
count, per-cell budgets, remaining charged work and `OwnerLimits` stay fixed.
Changing an evaluation rule, lowering an observation threshold or expanding a
budget is refused before a policy decision can accept the migration. The new
policy tables have their own fixed version cap; each migration acknowledgment
is bounded to 1 MiB. This is additional bounded metadata, not permission to reset
or expand original work or retained-row allowances.

Each changed rule has an explicit implementation/configuration commitment. New
learner identifiers should commit the complete executable method and its
configuration; legacy source-pinned identifiers retain their original meaning.
This prototype binds the declared mapping into the evaluated request. Trusted
host callbacks remain responsible for checking that a producer actually used
the declared implementation. A digest does not authenticate arbitrary Python
code or replace independently controlled evaluator credentials.

## Transactional contract

The evaluated predecessor includes the exact policy epoch, full population
plan, owner limits, active model identities and logical epochs, and every
registered group snapshot. A migration compares that predecessor inside
`BEGIN IMMEDIATE`. Any original unresolved intent anywhere in the population,
or any pending group consumer, prevents policy cutover.

One transaction appends the immutable successor plan, changes the active plan,
increments every registered group epoch, binds its definition to the new plan,
performs the explicitly qualified auxiliary-state transition, and stores the
acknowledgment. Existing model parameters, local states, model histories,
budgets and consumed observations are not reset by the policy transition.
Unchanged model identities therefore do not imply an unchanged cohort snapshot.

The auxiliary callback must be transaction-neutral and may only handle its
declared auxiliary state. It must make an explicit decision even when no such
state is registered. Its contract digest is part of policy qualification. Any
callback failure rolls back the plan, group commitments, history and auxiliary
writes together. A streamed hash of all original, joint and policy owner rows
also refuses a callback that changes resource or journal rows outside its
declared auxiliary domain. Callback code and closure contents are trusted, as in the
existing joint-owner contract; external side effects are outside this API.

Other open `PolicyCellOwner` instances detect the policy epoch change at their
next transaction and require reopening before new work. Original committed
receipts remain observable. Exact operation replay returns the stored policy
ACK without calling the evaluator or state callback again. Changed arguments
under the same operation ID are refused. Returning to an earlier admitted plan
requires a new evaluated migration and a new monotone epoch; historical plan
records and consumed observations remain unchanged.

The single-writer assumption requires all writers to use this extension. The
base class or a direct SQL connection is not prevented by Python access control
from ignoring the contract. This is not an installed native authority boundary.

## HIA state at policy cutover

HIA state binds the full accepted cohort, generation and native kernel identity.
A new policy epoch changes the accepted cohort even if weights stay unchanged.
The test uses the existing HIA adapter to explicitly zero the trace, preserve its
monotone cursor, and retain linked old/new state receipts in the policy commit.

A future preserving migration may carry eligibility only when all defining
semantics are identical: ordered features, score interpretation, probability
convention and quantization, decay, projection, model/optimizer coordinates and
native source/Core/artifact identities. It must append an explicit provenance
record. A changed meaning requires reset or an independently justified state
mapping. Silent relabeling of an old eligibility vector is not allowed.

## API and separation of decisions

```python
owner = PolicyCellOwner(database, policy_qualify=host_policy_evaluator,
                        envelope=fixed_evaluator_envelope)
source = owner.policy_snapshot()
bound = migration_proposal(source, successor_plan, rule_contract,
                           state_transition_digest)
receipt = owner.migrate_policy(operation_id, source, successor_plan,
    rule_contract, evaluation_digest,
    transition_state=state_transition,
    transition_state_digest=state_transition_digest)
```

The callback receives `PolicyQualification(source_snapshot_digest,
migration_digest, evaluation_digest, evaluator_digest)`. Its exact request must
be approved. The state callback signature is
`state_transition(connection, predecessor, accepted, operation_id)`.
`policy_receipt` is observational readback.

Policy migration does not adopt its evaluated candidate model. The original
joint model-qualification path still checks the actual candidate's parent,
allowed parameter delta, newly active rule, unchanged evaluation profile and
unused original observations. A separate model decision is necessary. LEARN
cannot accept its own rule merely because it produced a candidate.

## What a scientific rule comparison still requires

Freeze evaluator code, task-family split, initialization seeds, data exposure,
candidate search procedure and compute accounting before outer confirmation.
Tune/select only on development families. Compare candidate and incumbent rules
on paired unseen task/seed draws, reporting both compute-adjusted and
example-adjusted outcomes. Retain negative tasks, delayed transfer and retention
tests. Fresh confirmation tasks or a declared sequential error budget are
necessary across repeated revision rounds; a reused confirmation set must not
become selection feedback. Synthetic seeds are not independent real-world task
families.

Production work also needs bounded durable trial reservations and a search-cost
ledger, independently controlled evaluator credentials, admitted learner
artifacts, and native enforcement of the same policy version. The prototype
preserves original runtime limits but does not claim that host-side evaluator
or search computation is charged by those limits. Architecture/topology changes,
new objectives, evaluator changes and broader authority require separate
contracts; this rule-only migration cannot authorize them.

## Finite qualification

The fixture reconstructs eight original committed MEM inputs and executes the
original 64-step SGD producer twice, at learning rates 0.2 and 0.3. It evaluates
the already inspected six-cue panel. That is a mechanical configuration-change
example with equal examples and steps, not fresh scientific confirmation.
The new candidate is first rejected under the old rule, then becomes admissible
only after policy qualification and a separate full-cohort model qualification.
An actual original component consumes the resulting accepted model.

The suite additionally checks evaluator refusal, frozen controls, stale writers,
stale cohorts, partial auxiliary rollback, original pending work, known-consumer
abort, monotone policy rollback, preserved consumed observations, fixed migration
capacity, actual HIA reset, changed contract binding, exact ACK replay, and three
own-process exits after staged group changes, before commit and after commit.

Formal execution requires committed package/dependency bytes and verifies all
51 original source files before and after the suite:

```sh
PYTHONPATH=/path/to/b983/scripts:/path/to/repo/qualification/cell-policy-evolution \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  qualification/cell-policy-evolution/run_qualification.py --output /path/to/new/run
```

The runner retains every SQLite journal, actual model artifact, comparison,
process result and native state receipt with exact hashes. Linux x86-64 is
required for the reused HIA artifact. Original source and the native compiler
are not rebuilt or changed by this package.
