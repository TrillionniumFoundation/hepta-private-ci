# Prospective evaluation ledger

This opt-in Python 3.11+ research tool has no application or network hooks.
Use one private SQLite file per predeclared study, one custodian and a reliable
external clock. Freeze all slots, including the parent, best expert, simple
merge and low-cost control, all planned clusters, time windows, the cost model,
retention requirements and stop conditions before observation.

The evaluator counts a win only on a matched cluster that clears every control.
The sign gate uses exact integer arithmetic. Its interpretation requires
independent prospective clusters and the registered design. Each candidate
has to satisfy the additional cost, coverage and retention requirements.
A missing or late result remains part of the registered denominator.
Automated deployment and actual payments are outside this tool.

An operator must verify provenance, consent, independent evaluation, clock
and receipt authenticity outside the ledger. Retain the plan and registration
digest separately. Running the following operations writes the private ledger
for registration and closing. A closed book can be replayed locally.

```sh
python3 -B trial.py LEDGER register PLAN
python3 -B trial.py LEDGER close PIN BOOK
python3 -B trial.py LEDGER replay PIN
```

Use synthetic test data for development. Never reuse exposed evaluation
aggregates as prospective cases. Digest comparisons only verify the exact
inputs supplied to the tool.
