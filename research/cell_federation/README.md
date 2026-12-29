# Decentralized Cell learning audit and experiments

Latest continuation: [2026-12-28 audit and remaining gates](continuation_20261228/README.zh-CN.md), with fresh complete repository inventories, actual canonical owner/native Circuit evidence, preserved failures and the HIA/Cell-birth results.

Start with [AUDIT.zh-CN.md](AUDIT.zh-CN.md) for the architecture, current repository status, mathematical conditions, measured results and remaining integration work. The audited main advanced during execution; [SOURCE_SNAPSHOT.json](SOURCE_SNAPSHOT.json) preserves both the original and final observations.

## Implemented and measured

- [Known affine statistics transport](../../tools/cell_learning/README.md): exact moments, one canonical prior, explicit Q24 rounding semantics and fixed-seed reproduction. [VALIDATION.json](VALIDATION.json) records the original tests, two independently found API defects, their fixes and retained negative controls.
- [HIA bounded signed Q24 affine row](../../tools/cell_learning/hia/README.md): actual Core/VM/native execution, original 62 and additional 3 cases, complete immutable records, lossless ledgers and preserved refinement limitation. [Integration manifest](hia_transport/INTEGRATION_MANIFEST.json) binds the published payload.
- [Fresh compact HCSN comparison](compact_recheck/README.md): actual small checkpoints and unmodified frozen evaluation. Compact passes the numerical tasks and has faster field evaluation in this run; analytic has faster complete state steps. The failed smoke-grid cases are retained.
- [Finite conditional expert-selection guarantee](circuit_selection_theory/README.md): full assumptions and proofs, six counterexamples, all synthetic component losses, and independent reconstruction of every trial.
- [Partial-feedback teacher selection](partial_feedback_selection/README.md): complete finite IPW proof, conditional-support requirements, clipping bias and an indistinguishable-world counterexample; theory and independent text review only.
- [Fixed-mode delayed circuit stability](circuit_stability/THEORY.md): exact rational gain checker, fair-schedule convergence and bounded disturbance analysis, with seven tests and independent review.
- [Moving-map circuit tracking](circuit_tracking/README.md): complete bounded-drift proof, 232 exact transitions, 240 state rows, all three failed-assumption counterexamples, a separate replay implementation and independent proof review.
- [Exact affine-edit admission](circuit_admission/README.md): full-contract, gain, robust-domain and drift-budget checks; 22 finite author groups, all retained, plus independent vertex replay of 23 recorded verdicts.
- [Later pinned main increment](main_increment_f28e1197/hepta_main_c185339_to_f28e1197_review.md): ten new commits through f28e1197, including archived full bounded phase execution and retained control-task failures.
- [Direct-stem publication readback](main_increment_5e69c9d7/FINAL_MAIN_READBACK.md): direct-assigned event-stem program and three scale qualification records are now published. Functional gates are distinct from semantic quality, NDU and production admission.
- [Latest pinned main and local lifecycle](main_increment_0ee2e903/README.md): ten further commits, 0.1B same-profile continuation, bounded native two-state transition and exact current-source identities; retained runs were reviewed without rerunning the models.
- [Native-head provenance review](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120): exact declared-source component aggregation and duplicate-observation handling, with native execution tests. [CHAIN_VALIDATION.json](CHAIN_VALIDATION.json) indexes the archived source and publication checks; [chain_publication_receipt.json](chain_publication_receipt.json) binds the initial V14 remote head.
- [Chain V15 repair and publication](chain_v15/README.md): preserved old CI failures, exact public-log reader, strict 23-test collector, 14 independent source checks, required preflight and verified normal push; new-head CI remains separately recorded.

The contribution is a research implementation and reproducible audit. Independent user provenance, live owner adoption, complete useful-work settlement, new general representations and end-to-end replacement of backpropagation require the separate evidence described in the report.

## Publication and recovery

[Publication history](publication_history/EXECUTION_RECOVERY.json) retains the verified first delivery heads, original Mac push/PR receipts and the temporary execution-environment loss. Published source and results survived. New recovery experiments have their own identities; lost uncommitted draft material is not presented as recovered execution evidence. The later V14 remote readback exposed three actual failures. V15 fixes those source issues with retained local validation. Its exact-head remote snapshot contains 48 queued runs and one skipped run; full CI success has not been observed.
