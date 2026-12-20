# Evaluation risk ledger: recorded result and reproduction

The three source/protocol files retain the exact reviewed pre-execution bytes.
The freeze's `first_execution_not_started` field is a historical freeze fact;
`RESULT_V1.jsonl` records the completed first run without replacing that freeze.

## Recorded execution

- Original RESULT SHA-256: `a3b9c6673d8e9ebb745b37f8159c90b71f9ebe4acec3215bbb57640e0863d70c`.
- Freeze SHA-256: `7cb9714bde60ab1771d985da2ec960e5165675727f75fe460a9295c551c7e777`.
- PASS: 19 actual child processes: 17 ledger children and 2 log-collection controls.
- One child committed then exited 71 before replying; the other 18 exited zero.
- 20 rejection checks preserved the budget. Main family: 12 rounds, spent 3/65,
  remaining infinite-schedule budget 1/260, for alpha=1/20.
- Wall time 1.127534572999 s; parent CPU 0.090255571000 s;
  child user CPU 4.106162 s and system CPU 1.361198 s.
- Python 3.12.16, SQLite 3.55.0; all source hashes remained unchanged.
- No labels, model/native computation or production integration occurred.

## Two corrections before the first freeze

The initial family fraction parser allowed 80 digits, while a legal allocation
can derive 81-digit denominators. Audit now sums exact pairs already checked by
`_ticket`, without reapplying the input-width limit. A separate DB with
alpha=1/(10^80-1) verifies the growth and exact two-round sum.
The initial child collector could skip exited siblings after another reply failed.
It now retains raw output/process facts before JSON parsing and drains every
uncollected process. Two fixed invalid-JSON children both exit before parsing;
the observed parse failure retained both stdout/stderr pairs and receipts.
These are pre-freeze corrections, not hidden retries of a failed experiment.
All three STATIC_PRE_REVIEW records and the independent R3 review are archived.

## Statistical and ownership scope

Round t spends alpha/[t(t+1)], split evenly across its fixed named claims.
The conditional per-claim error guarantee is an external prerequisite; union
bound gives alpha*T/(T+1) through T allocations and at most alpha overall.
Shared-source correlation alone does not invalidate that bound. Every assertion,
including source/candidate comparisons, must be fixed and calibrated by its owner.
IDs do not establish fresh independent data, permission or a valid ACCEPT decision.
UNKNOWN/HOLD/FAILED do not refund. One file does not prevent global budget reset
through another DB. Capacity and wide-fraction DBs are separate test fixtures.
Process-exit recovery is not power-loss durability or distributed replication.

## Replay in a new directory

Extract `Hepta_Evaluation_Risk_Ledger_Evidence_20261219.tar.xz`; verify all payload
sizes/SHA against FILE_MANIFEST.json. Use Linux/POSIX Python 3 with standard library.
The archive includes all DB/WAL/SHM snapshots and the 19 child plans/logs/receipts.

```bash
archive_root=/absolute/extracted/eval_risk_ledger_v1
python3 -B "$archive_root/candidate/research/seven_cell_audit_20261219/eval_risk_ledger/check.py" \
  --freeze "$archive_root/evidence/SOURCE_FREEZE_V1.json" --output /absolute/new-risk-replay
```

The output must not exist and must be outside the source directory. Preserve failures.
Parent/child CPU caps are 60/10 seconds, address-space cap 512 MiB per process;
normal child waits are 20 s and SQLite waits 10 s. Timing and distinct-process round
ordering can differ. No candidate import, execution or test was added for packaging.
