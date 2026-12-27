# Decentralized Cell learning audit and experiments

Start with [AUDIT.zh-CN.md](AUDIT.zh-CN.md) for the architecture, current repository status, mathematical conditions, measured results and remaining integration work. The audited main advanced during execution; [SOURCE_SNAPSHOT.json](SOURCE_SNAPSHOT.json) preserves both the original and final observations.

## Implemented and measured

- [Known affine statistics transport](../../tools/cell_learning/README.md): exact moments, one canonical prior, explicit Q24 rounding semantics and fixed-seed reproduction. [VALIDATION.json](VALIDATION.json) records the original tests, two independently found API defects, their fixes and retained negative controls.
- [Fresh compact HCSN comparison](compact_recheck/README.md): actual small checkpoints and unmodified frozen evaluation. Compact passes the numerical tasks and has faster field evaluation in this run; analytic has faster complete state steps. The failed smoke-grid cases are retained.
- [Native-head provenance review](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120): exact declared-source component aggregation and duplicate-observation handling, with native execution tests. [CHAIN_VALIDATION.json](CHAIN_VALIDATION.json) indexes the archived source and publication checks; [chain_publication_receipt.json](chain_publication_receipt.json) binds the verified remote head.

The contribution is a research implementation and reproducible audit. Independent user provenance, live owner adoption, complete useful-work settlement, new general representations and end-to-end replacement of backpropagation require the separate evidence described in the report.
