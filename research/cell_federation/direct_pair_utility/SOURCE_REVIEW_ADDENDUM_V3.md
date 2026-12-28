# DirectPair V3 source-review addendum

This addendum and the unchanged VALIDATION_PROTOCOL_V2.md form the V3
pre-execution protocol. The original V1/V2 source freezes and both validation
protocols remain retained. No direct-pair build, control, or model has run.

## Pre-execution defect and bounded correction

Independent root review found that V2 read_ready_child_start passed the complete
newline-framed raw record to wire.decoded. The actual underlying
prefix_codec.decoded requires canonical(value) == raw, so a valid canonical
JSON body followed by the publication newline would have been rejected.

The V3 helper first requires the existing single final newline as the readiness
marker, then passes raw[:-1] to the unchanged strict canonical decoder. This
removes exactly one framing byte. It does not use strip or rstrip: any additional
space or newline stays in the body and the canonical decoder rejects it.
The 32 KiB total publication bound and all four field/identity checks remain.

The four existing pure child-start checks are unchanged: partial JSON pending,
full JSON without terminator pending, correctly framed canonical record
accepted, and complete wrong fields refused. This is a source correction before
their first execution, not a retry or replacement of a prior result.

## Unchanged execution scope

All sixteen Python test names, 33 isolated contexts, 25 Parent starts,
23 Candidate starts, 23 Observer attempts, 8 owner children, 33 setup commands
and 37 make-request commands remain as frozen in V2. The fixed real 100 ms
timeout scenario, other 2-second arm budgets, 30-second bridge bound,
10-second collector confirmation bound and 5-second SQLite wait are unchanged.

The three Python deadline boundaries, six wait4 marker checks, four child-start
checks and one pure Rust validator test retain the same inventory. No additional
arm, model, provider, Observer or training action is introduced.

Cargo dependencies, numerical thresholds, exact rational risk allocations,
global source/call/cost claims, failure retention, current owner requirements
and all false authority flags remain unchanged. Native wait4 receipts still use
the V2 schema and its inclusive observed-wall deadline rule.

Use the new source-freeze-v3 inventory and its actual successful same-overlay
build receipt for any later authorized execution. Keep tested_source_commit
null for pre-commit evidence. The original locked/offline build, scoped
all-targets just test, actual Bazel lock update, scoped fix and fmt rules remain;
no automatic fallback, test retry or post-style test run is introduced.
