# Atomic Cell cohort adoption and durable successor consumption

This package extends the actual `CellOwner` and `PopulationPolicy` at
`b98332e42a15986c576b7adbdaf6bd53a10c4d65`. All existing state, intent, budget,
history, checkpoint and consumed-observation rows stay in their original SQLite
database. No original source file, Rust owner or default runtime is changed.
The extension is a bounded Python research implementation with trusted host
callbacks. It grants no native execution or independently authenticated adoption
authority, and does not establish learning quality or RSI.

## What changes

`CellOwner.adopt` normally commits one logical cell at a time. Calling it twice
cannot provide all-or-nothing MEM/PRED adoption. `JointCellOwner.adopt_joint`
instead runs the existing population lineage/observation checks and the existing
state/history/checkpoint operations for all changed members inside **one original
owner connection's `BEGIN IMMEDIATE` transaction**. The state-write sequence is
adapted from the existing owner; no nested-commit interception is used.

A group has one anchor partition per logical cell and a frozen graph digest.
Its snapshot binds all member identities, owner generations, logical epochs,
the population plan, and a monotone group epoch. Unchanged dependencies are
included in the candidate commitment. Groups cannot overlap a logical cell,
even through another run. Individual lifecycle transitions on any run belonging
to a registered logical cell must use the joint method.

The original `Qualification` host port now checks the joint request:

```
source_identity    = SHA256(exact predecessor cohort snapshot)
candidate_identity = SHA256(source digest + all target member identities
                            + optional state-transition contract digest)
evaluation_digest  = SHA256(the host's joint evaluation record)
```

Two separately accepted cell candidates are insufficient. The callback must
accept this complete pair/cohort. The callback remains trusted; declaring an
evaluation digest is not proof of independent credentials or causal benefit.

## Transaction and recovery invariants

1. A successful transition atomically updates original identities, logical and
   owner epochs, fast-state resets, consumed observations, history, checkpoints,
   group commitment, and its acknowledgment. Failure leaves the predecessor.
2. Exact operation replay returns the original acknowledgment without a second
   transition. Changed arguments under one operation ID are refused.
3. Rollback is another monotone group epoch and requires previously admitted
   member identities. It preserves consumed observations; A → B → A cannot
   reuse the old epoch or fund another adoption with already consumed rows.
4. Any unresolved original operation in any run of a dependency blocks cutover.
   A pending consumer also blocks adoption and rollback.
5. A consumer freezes actual component identities, partitions, generations,
   operation IDs and payloads before calling inherited `CellOwner.step`. Model
   files are loaded through the original checksum/bundle validation functions.
6. A pending consumer leases its whole group. Normal calls through this owner
   cannot interleave unrelated step reservations for those logical cells.
   Lease checks occur inside the original step transaction, including when an
   explicit host abort races a worker about to reserve its next step.
7. Explicit resume reuses completed original receipts. An original pending
   intent remains unknown and requires original host readback; it is never
   automatically reinvoked. A known partial consumer can be explicitly aborted,
   retaining bounded references/hashes to completed original receipts and refusing
   later resumption. Full originals remain in the existing intent journal; abort
   does not duplicate potentially large outputs into another acknowledgment.
8. A transaction-neutral finalizer can persist additional state in the same
   transaction as the consumer acknowledgment. This is the integration point for
   HIA eligibility state. The finalizer must not commit, roll back, or cause
   external effects. Its host-supplied implementation digest is bound to the
   request; the callback and its closure remain trusted.
9. An optional `transition_state` hook resets/migrates auxiliary HIA state inside
   the **model cutover transaction itself**. Its contract digest participates in
   the proposed candidate identity and qualification. The contract should include
   implementation identity, reset policy, old binding and expected trace digest;
   a stale state plan refuses the whole cutover. Original model changes, auxiliary
   state reset and the joint acknowledgment commit together. ACK replay skips
   the hook. This field commits the host's declared contract; it does not inspect
   or authenticate arbitrary Python closure contents.

These invariants assume the single writer uses `JointCellOwner`. Directly opening
the database through the old class or writing SQL outside this contract is not
prevented by Python access control. Observational receipt lookup cannot authorize
new work. Native witnessed journal recovery is a separate implementation and is
not qualified by this suite.

## API

```python
owner = JointCellOwner(database, qualify=host_joint_qualifier, population=plan)
source = owner.register_group(group_id, partitions, graph_digest)
bound = proposal(source, {"mem": mem_candidate, "pred": pred_candidate})
receipt = owner.adopt_joint(group_id, operation_id, source,
                           replacements, evaluation_digest)
accepted = receipt["accepted_snapshot"]
result = owner.consume(group_id, consumer_id, accepted, steps,
                       finalizer=finalize, finalizer_digest=implementation_sha)
```

Each step is `(Partition, actual Component, request_id, payload)` and must name a
pure component. The finalizer signature is
`finalize(connection, accepted_snapshot, request_digest, step_receipts)` and its
return value must be bounded JSON. Other public methods are `snapshot`,
`rollback_joint`, `transition_receipt`, `resume_consumer`, `consumer_receipt`,
and `abort_consumer`. Source installation uses the original scripts directory
on `PYTHONPATH`; `source_pin.py` checks all 51 source file hashes and the inventory
against the previously retained execution manifest before the extension loads.

For atomic auxiliary state cutover, pass the same `transition_state_digest` to
`proposal` and `adopt_joint`/`rollback_joint`; also pass
`transition_state(connection, predecessor_snapshot, accepted_snapshot, operation_id)`.
Its bounded JSON result is retained as `transition_state_receipt`. It must never
commit, roll back, or perform external effects. No-hook calls preserve the
original proposal format. Native HIA hook tests require Linux x86-64 and reuse
the hash-verified earlier HIA ELF; they do not rebuild the compiler or attest RX
mapping bytes. The qualification runner pins the imported HIA adapter source too.

## Qualification design and evidence limits

The mechanical fixture reuses the original retained MEM/PRED parent and candidate
checkpoints, verifies their exact archive hashes, and records 24 fresh owner
observations of the same old input values. It evaluates the composed actual
readout on the already inspected six-cue panel. It does not retrain, does not
claim those old candidates were produced in this new run, and cannot turn that
panel into a new holdout. The original producer dataset is a parameter lineage;
the owner count/epoch checks do not independently authenticate all training data.

The suite covers real simultaneous CAS contenders; invalid second-member
rollback; multi-run group membership; monotone rollback and used observations;
process exit after one member, before commit and after commit; candidate models
loaded and used in another process; interruption between inference steps;
interruption with an original result unknown; exact trusted host readback;
finalizer transaction rollback; an abort racing the next live reservation;
refusal to acquire a lease over an existing ordinary pending call; actual HIA
reset at model cutover; whole-cutover rollback after a reset-hook failure;
changed contract binding, stale trace refusal, and ACK replay without another hook.
Fault workers exit their own processes at declared boundaries. This is a finite
fault matrix, not proof for all hardware failures or external effects.

Run the retained qualification only after committing the source:

```sh
PYTHONPATH=/absolute/pinned-owner/scripts:/absolute/repo/qualification/cell-joint-adoption \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  qualification/cell-joint-adoption/run_qualification.py --output /absolute/new-run
```

`run_qualification.py` refuses uncommitted package sources, checks that source
bytes remain unchanged, preserves per-case databases and process/readback
records, and emits a log, summary and complete artifact hashes. Results are
reported from those actual receipts; the presence of this README is not a pass.

## Additive bounded-abort correction

After source commit `70844f06c91b2f6e370c6f0269e6e70fb74e18a0`, review identified
that abort duplicated every completed output into its bounded acknowledgment.
An admitted multi-step request could finish its individual operations, exceed
the aggregate consumer receipt limit, and also exceed the original abort limit.
The correction retains original-receipt references and hashes in a version-2
abort acknowledgment. Historical version-1 acknowledgments are not rewritten.
A focused check executes 64 real MEM calls with 128 inputs each, confirms that
their original receipts exceed 262 KiB in total, and verifies a bounded abort
whose references exactly match those retained originals. This is an additional
mechanical recovery case; it does not change any learning confirmation protocol.
