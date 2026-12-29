# Evaluator prefix V1 retained evidence

This package binds the frozen local evaluator-prefix implementation to one actual finite execution and independent source/result review. It grants no statistical, source, release, adoption or reward authority.

## Source and execution identity

The tested source was base `5e760964cfe23c5102cf8085363af618bf7a0daf` plus the exact five-file uncommitted overlay in `evidence/source-freeze-v1/SOURCE_FREEZE.json`. The original `tested_source_commit` stays null. Later ordinary commits bind the same bytes:

| Commit | Source stage | Added lines |
| --- | --- | ---: |
| `d19229a1e501f4263bb1d581a68fc2efef7169d5` | Bounded codec/profile | 289 |
| `39bdfc6cff018f4b20f895a837ad05eeb6e3430f` | Local SQLite owner and scope | 487 |
| `58f48b365cba97174ab86c0f1b804d96a7fc2216` | Finite fixture and controls | 688 |

The actual authorized command ran once on macOS arm64 with Python 3.14.3 and SQLite 3.53.4. It reported **16 passed, 0 skipped, 2.324 seconds**, exit 0. Original command/environment, source snapshots, stdout/stderr, subprocess PIDs, database files and exact commit-boundary exits are retained. No old tests, model or native provider was rerun. Required `just fmt` returned 0, reported no files needed formatting, and changed none of the twelve frozen sources. No test ran after formatting.

## Archive contents

`prefix-evidence-v1.tar.gz` contains 496 members. `ARCHIVE_INDEX.json` lists every payload member's exact original path, byte count and SHA-256; `MANIFEST.json` binds the archive itself. All 232 original control files are included unchanged.

- `evidence/`: freeze and prior metadata clarification, exact runner, 16 actual controls across 22 case directories, raw SQLite files, source snapshots, format records, both readback collector attempts, and all process receipts.
- `design/`: preregistered prefix design, finite controls, original readset and isolated-checkout preparation.
- `independent-review/`: complete static source review and original byte-binding records; reviewer ran no controls.
- `root-review/`: independent actual-result readback and its exact script; reviewer reread files/databases without rerunning controls.
- `publication/`: three ordinary source commit receipts and their exact source mapping.

## Retained failures and limits

The original stderr includes **33 ResourceWarning entries** from test/fixture SQLite context managers without explicit close. They were not filtered or rewritten; frozen source was not changed to make the log cleaner. The production owner and provider have explicit connection closure.

P02's real distinct-process race returned 0/3; P03's exact retry race returned 0/0 while retaining one provider call and one prefix unit. Before-commit exit 73, after-commit exit 74 and provider-committed exit 75 remain recorded. Lost commit responses recover the same record. A stale finisher is refused after terminal failure.

P07 deliberately removes the original provider database: its count is unknown/null, not zero. P12 deliberately corrupts the retained history and remains a rejected fixture. The first read-only collector failed because it assumed P07's file existed; that failure and original script remain alongside the corrected read-only collector. All originals were hash-checked before and after readback and packaging.

P14 **accepts a deliberately post-hoc fixture through local syntax** while keeping prospective/source/release authority false. This shows that local persistence does not establish hidden-before-exposure provenance. P16 retains a historical crossing after twelve fixed synthetic observations and an unresolved thirteenth attempt closed as failed; it is not a completed prospective trial.

The fixture's quality and costs are synthetic. No new native provider, external consumer or model ran. This package verifies bounded local non-rollback owner behavior under its declared storage assumptions; cross-owner consensus, current source/retention grants, truthful independent data, complete costs and actual useful work remain separate obligations.
