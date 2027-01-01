# Dataset receipt binding to the owner's ledger projection

Base: `4e7e4be101d6ef01421cb78c07312d1bc42262d5`.

The product writer freezes authenticated decision/outcome/credit records for one
objective. The downstream ledger verifier instead expected all active events,
including retrieval assignments and other objectives. Real owner receipts from
mixed ledgers were rejected. Receipts with the wrong sources or derived metadata
could pass after their own digest was recomputed.

The verifier now invokes the existing `freeze_dataset_from_ledger` projection and
compares the exact frontier, exact source set and complete expected receipt.
It preserves the self-verifier and head check. The writer, source ordering,
encoding, authoritative anchor and later active-source revalidation are unchanged.
This validates projection consistency; issuance/signature authorization remains
the responsibility of the existing owner and evaluation caller.

Six regressions use the real durable writer/witness and signed evidence fixtures.
They cover the ordinary positive case, retrieval before freeze, two objectives
after signed trust rotation, missing/extra sources, wrong cuts/watermark/counts,
and a truncated frontier paired with the latest head.

- Before, unchanged product source: 1 passed, 5 failed.
- After, ledger crate: 124 passed, 1 pre-existing ignored target-host history test.
- Evaluation compatibility, including rollback repair #7397: 122 passed, 0 skipped.
- Strict production-library Clippy: passed.
- Initial full test Clippy failed on 226 pre-existing test extraction diagnostics;
  the new regression file had none. That failure is preserved. A separate
  three-commit mechanical prerequisite #7399 fixes these and one Windows-only call.
- Final integrated ledger/eval tests: 246 passed, 1 original ignored; strict
  Clippy including both crates' tests passed with zero errors.
- `just fmt`, diff whitespace check and reverse patch check: passed.

Execution uses exact-main crate inputs, the same six-crate local projection and
Rust 1.96.0 as #7397. It is not a full-workspace or hosted CI qualification.
The unchanged ignored history test was not executed. Before/after logs, the patch
and byte identities are archived beside this report. Original protections remain
in force; no production activation, training efficacy or payment is claimed.
