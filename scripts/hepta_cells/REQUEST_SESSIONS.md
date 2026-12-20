# Requests retain one population version

`PopulationSessions` is a consumer of `CellOwner`, not a version tag added to
an experiment report. A request opens every partition in its population in one
`BEGIN IMMEDIATE` transaction. Subsequent `step` calls load the retained artifact
and invoke the owner with that exact component and partition.

## State and transition contract

Let `V` be the sorted vector of `(cell_id, identity_digest, logical_epoch)`
retained in `population_current`, together with the population plan digest.
Opening request `r` retains `V_r`, its original bounded input and retrieval views,
and creates all of its partitions. Its run ID is derived from `(plan, r)`.

The artifact loader receives `(partition, binding)`. Each binding contains the
complete identity, identity digest, bundle or null, logical epoch and partition.
The owner compares the returned component's actual identity and bundle with this
binding. A missing retained artifact is an error; the loader must not silently
choose the latest artifact. Every operation also verifies its fixed binding.

An existing request ID accepts only the same original input and retrieval views.
`resume(r)` reads the retained combination. It does not reopen the request against
the current population. `adopt`, `rollback`, `reset` and `restore` reject request
partitions, including calls made by a second owner connection. Ordinary `step`
operations may advance the retained component's state within its original epoch.

Two useful properties follow under the existing trusted artifact-loader and
SQLite owner assumptions:

1. **Whole-version admission.** A concurrent adoption cannot commit between the
   first and last partition of `open`. Both operations require the same SQLite
   write lock. If initialization or a capacity check fails, the transaction
   rolls back the session row and every partition. A successful request therefore
   contains one complete population snapshot, with no partially admitted mixture.
2. **Version stability.** After admission, legal lifecycle calls cannot change a
   request partition's identity or epoch. Resume validates the retained vector,
   and each invocation validates its loaded artifact. Induction over owner calls
   gives the same version vector for every successful operation of that request,
   even when unrelated requests adopt or roll back models. This property does
   not freeze hidden state or assert that the model is accurate.

## Timed kernels in a population

`PopulationTimedComponent` adapts the existing event-time encoding and GRU or
diagonal kernel to the seven-lineage registry. It separates two kinds of identity:

| Binding | Retained values | Lifetime |
| --- | --- | --- |
| Model | Complete bundle, value dimension, mask/elapsed encoding and maximum gap | One admitted logical-cell version |
| Execution | Episode, clock owner/domain/boot and starting microsecond | One run or request partition |

Two runs can therefore share a model while starting at different times or on
different clock boots. The observed values, missing-value mask and actual elapsed
seconds still reach the existing kernel. Changing the elapsed gap is not replaced
by advancing an event counter. This remains an event-updated model.

For a new request the host loader supplies a `PopulationTimedComponent` with that
request's declared `TimeContract` and `start_us`. Admission retains its exact
`execution_binding` in the session alongside the model vector. The complete
record and all partitions commit together. When loading a retained request, use
the supplied binding:

```python
run = binding["execution_binding"]
component = PopulationTimedComponent(
    retained_kernel, retained_bundle, partition.run_id,
    TimeContract(**run["contract"]), run["start_us"],
)
```

The binding is absent only during the initial load of a new request. Reopening
an existing request supplies its original binding even after the host restarts,
the current clock changes, or a new model is adopted. Returning a component with
another clock/origin fails before the request creates another operation intent.
The owner also checks that its retained state carries the same execution binding.

A local adoption may change the permitted model parameters while preserving the
time encoding and that partition's execution binding. Adoption resets the hidden
state and clock to the run's declared origin under the existing lifecycle rules.
A continuing stream that needs a different origin opens a new run; this adapter
does not migrate live hidden state. Existing request partitions keep their
original version. The earlier `TimedTemporalComponent` v1 and its saved experiment
identities are unchanged and are not silently reinterpreted as this new type.

## Atomic model rollback

`owner.rollback_group(members, adoption_digest, expected_population_digest)`
accepts exactly the source components of one retained group adoption. It first
checks the complete current population. Replacing each adopted member with its
source identity and decrementing that member's epoch must reconstruct the
original qualification's source population digest. A later member **or nonmember**
epoch change therefore prevents rollback of an obsolete combination.

All member resets and the rollback receipt commit in one transaction. The result
uses the original model identities with new monotonically increasing epochs and
fresh component states. Spent work, consumed observations, old request sessions
and external effects are retained. The transition does not refund computation or
undo a tool invocation. An exact retry reads its original receipt without moving
the present population again, including after a process restart.

## Bounded request port

An embedding host can use `PopulationRequestPort(owner, load_component)`. The
numeric reference CLI resolves parent/candidate artifacts by retained identity:

```sh
PYTHONPATH=scripts python3 -B -m hepta_cells.population_request \
  --numeric-reference-root /absolute/path/to/initialized/population
```

The directory must already contain a valid numeric reference owner and its
retained model artifacts. This profile is a finite numeric reference consumer;
Agentd admission and a general semantic artifact registry are separate work.

Each input line is a JSON object with `schema: "hepta.population-request.v1"`,
`operation` and `request_id`. Exactly the following additional fields are used:

| Operation | Additional fields | Behavior |
| --- | --- | --- |
| `open` | `input`, `retrieval_views` (null or a cell-keyed object) | Atomically retain the complete current combination |
| `resume` | None | Return the retained snapshot and input envelope |
| `step` | `cell_id`, `step_id`, `payload` | Execute or replay the original owner operation |
| `reconcile` | `cell_id`, `step_id` | Read back the original pending operation through its retained component |

Replies contain `{ok: true, result: ...}` or `{ok: false, error: ...}`. A successful
result includes the request and session identities; open/resume include the
snapshot and typed original input envelope. Step/reconcile return the actual
owner receipt. Input lines are bounded to 262144 bytes; output is bounded to
4194304 bytes. Duplicate JSON fields and unknown operation fields are rejected.

The port does not accept adoption commands. The trusted host continues to own
candidate evaluation, artifact availability and tool capabilities. Tool readback
observes the original operation; an unknown result or cost stays pending rather
than being replaced by a new invocation.

## Behavioral verification and limits

`test_population_session` uses persisted MEM/GRU artifacts and real concurrent
SQLite owners. `test_group_rollback` covers capacity failure, the second member's
initialization failure and actual process exit during the transaction.
`test_population_request` sends the CLI real JSON requests through four distinct
Python processes, resumes temporal state and verifies that replaying the ACT
receipt does not add a tool-ledger operation. The tests also invoke parent and
candidate GRUs after population adoption and rollback and compare actual outputs.

`test_population_timed` checks GRU and diagonal kernels on missing observations
and unequal event gaps, with two distinct origins and clock boots. Its cold child
process replays the original observation and finishes both an old request and a
new request after model adoption, using their separately retained clocks/models.

Sessions consume the existing bounded partition/history capacity and are not
automatically evicted. The implementation supplies no unbounded service lifetime
or cross-database transaction. Each request receives the population plan's
existing per-partition budget; this is not an account-wide compute quota. A
production host still needs admission, retention/archival policy and source
availability appropriate to its workload. The in-process artifact loader must be
trusted and keep the declared component semantics fixed.
