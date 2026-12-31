# Persistent fixed-mixture belief organ

`OrganOwner` composes two to eight actual `BeliefOwner` cell leases. Its fixed
F32 prior, member models and runtimes are bound at genesis. Every observation
updates all child posteriors and the global model mixture inside one SQLite
transaction. The public interfaces are `create`, `forecast_organ`, `observe`
and `snapshot_organ`; the inherited Cell interfaces preserve pinned leases
when an active model is adopted or rolled back.

The complete retained prefix is checked against both the child events and the
fixed-mixture recurrence. A historical retry must name the same observation
and return the original validated result. Out-of-band child advancement,
closure, revocation, inconsistent scope and rewritten historical records are
rejected. Full-prefix verification costs O(mT) per read or commit and keeps
O(mT) journal records. This prototype uses one local database.

Run the focused tests from the repository root:

```bash
python -B -m unittest tools.hcsn.belief_organ_20261231.test_owner -v
```

The qualification includes independent rational hidden-path enumeration,
second-child failure, whole-process exit after child writes, a cold process,
competing writers, active model adoption with old leases pinned, and historical
record corruption. Independent review found and repaired four initial receipt
binding defects; both failing and repaired probe results are retained under
`research/hcsn_rsi_continuation_20261231/belief_organ`.

See [the derivation](MATHEMATICS_ZH.md) for the model-mixture likelihood bound
and its decision-theoretic scope. The fixed prior and child parameters are
authored weights; changing posterior model mass is inference state. No task
quality gain, multimodal ability or autonomous weight adoption follows from
the functional qualification alone.
