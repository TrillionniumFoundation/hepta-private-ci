# Scoped routing fixture actual

Exactly one original H request ran as 1a2cd86cdd9-13a23-56b2, reused=false. All 12 fixtures passed; exit 0, full/durable/synced streams, both EOF. Six staged sources (71487 B) were fully read before and after, with exact same text/SHA/version; the five actually used fixture files also match the script's saved before/after pins. The real-file checker was staged but not executed in this result. Production account entry, global map, normal plans, original scientific job and upload were untouched.

The tests use explicit IO doubles; they do not read the normal ledger or call SDK/provider. They qualify canonical scope/delegation/closure and plan-refusal logic only. Source checkpoint: 119c0fe3e2a3ff4841dcead9f4726ab98205fd5a. Runtime closure: cd95476e6b9e7949ca9521773a53a30c5fd6c28f. No old 11-fixture rerun occurred.

The collector initially attempted to store an absent job.job_id field; this H API returns job.id. The complete original successful launch receipt had already been retained. The collector recovered that same id and read it, with no second process_start. This was a collection bookkeeping error, not a candidate/H execution failure. Both exact original launch/terminal receipts are retained privately; public files are labelled projections.
